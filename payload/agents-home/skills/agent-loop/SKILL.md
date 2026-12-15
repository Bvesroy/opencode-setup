---
name: agent-loop
description: Run an iterative review-fix loop with an external reviewer agent (codex or opencode) on the working tree until the reviewer reports NO FINDINGS, with live progress streamed to the user while each review runs. The user picks the reviewer's model and reasoning effort from the list the CLI supports right now. Use whenever the user asks to "loop", "review loop", "review-fix loop", "agent loop", "codex loop", "opencode loop", "iterate with codex|opencode until clean", "keep fixing until codex|opencode finds nothing", or asks for a review followed by fixing and re-reviewing. Also use when the user wants a thorough external second-opinion review cycle on uncommitted changes, even if they don't name codex|opencode explicitly but mention iterating until a reviewer is satisfied.
---

# Agent review-fix loop

Alternate two phases until convergence: a read-only review of the working tree by an external reviewer agent (codex or opencode), then a fix round implemented by a Claude subagent. Each round's prompt tells the reviewer what changed and which limitations are accepted, so the findings list shrinks monotonically and the loop terminates at an explicit "NO FINDINGS".

The user is watching: never leave them in the dark during a review. Every reviewer run gets a live watcher that streams the reviewer's own narration and commands into the chat, plus stall detection. After every watcher event, tell the user in plain words what the reviewer is doing. When a round finishes, give a full report of what the reviewer found before you touch any code.

All agent-specific details (flags, read-only enforcement, output format, model catalogs) live in `scripts/loop.py`. You never call `codex`, `opencode` or `opencode2` directly.

## Prerequisites and reviewer choice

```bash
python3 <skill-dir>/scripts/loop.py agents
```

Prints the installed reviewers, one per line (`codex`, `opencode`), each with the binary path. Exit 1 and a message if none is installed: tell the user and stop.

`opencode` is one reviewer with a hidden binary selector: the script runs `opencode2` when it is on PATH, else `opencode` (the path in the `agents` output shows which). The flag set follows the CLI's major version, not the binary name, because a v2 install also ships `opencode` as the same v2 binary. The user never picks between the two.

Pick the reviewer once, at loop start, and keep it for every round:
- The user named one ("opencode loop", "iterate with codex") → use it. If it is not installed, say so and offer the installed ones.
- The user named none and exactly one is installed → use it, say which.
- The user named none and several are installed → AskUserQuestion once, listing the installed ones.

## Model and effort choice

Nothing about models or effort levels is hardcoded. Ask the CLI what it supports right now:

```bash
python3 <skill-dir>/scripts/loop.py models <agent>
```

Output, tab-separated:
- first line `default<TAB><model><TAB><effort>` — what the CLI's own config sets (`-` when unset; opencode has no effort default),
- then one line per model: `<model><TAB><effort>,<effort>,...` — the effort levels that model accepts, the model's own default effort marked with a trailing `*`; `-` when the model has no effort levels (then run it without `--effort`).

Pick the model and effort once, at loop start, and keep them for every round:
- The user named a model and/or effort ("codex loop with gpt-5.5 at xhigh", "opencode loop, max effort") → use them. `run` rejects a model or effort that is not in the list (both CLIs silently fall back to something else instead of failing, so do not bypass this check); on rejection, show the user the list and ask.
- Otherwise show the list to the user in the chat (compact: model, efforts; for opencode group by provider and collapse obvious duplicates such as `-fast` twins) and ask with AskUserQuestion, two questions in one call:
  1. **Model** — options: `default` (name it when the first line gives one; for opencode v2 only valid without an effort) plus the first models in list order, up to the 4-option limit; anything else via Other.
  2. **Effort** — options: the effort levels in the list, default marked; if a model has more than 4 levels, offer the default plus the strongest ones and say the rest can be typed. If the user picks a model whose levels differ from what was offered, ask the effort question once more with that model's levels.
- Report the chosen pair in the first progress note and in every round header.

What each reviewer runs as (for your explanations to the user, not for you to type):

| reviewer | mode | model / effort flags | read-only enforcement |
|---|---|---|---|
| codex | `codex exec --sandbox read-only --json` | `-m <model>`, `-c model_reasoning_effort="<effort>"`; catalog from `codex debug models` | sandbox |
| opencode v1 | `opencode run --agent loop-review --auto --format json`; the `loop-review` agent is injected through `OPENCODE_CONFIG_CONTENT` | `-m <provider/model>`, `--variant <effort>`; catalog from `opencode models --verbose` | agent permission `edit: deny` (covers edit/write/patch); `--auto` auto-approves the rest (bash, read) |
| opencode v2 (`opencode2`) | `opencode2 run --standalone --agent loop-review --auto --thinking --format json`; same injection, v2 `agents`/`permissions` schema. `--standalone` is required: the background service does not see the injected agent | `-m <provider/model#effort>`; catalog from `opencode2 api model.list`. An effort needs an explicit `--model` (`run` rejects effort-only) | agent permission rule `edit: deny`; `--auto` auto-approves the rest (shell, read) |

## Phase 0 — scope

Default scope is the uncommitted working tree: `git diff HEAD` plus untracked files from `git status --short` (new untracked source files are part of the scope — name them in the prompt so the reviewer reads them; it cannot see them in the diff). If the user names a different target (branch, path, PR), use that. Note which changes are yours vs pre-existing; pre-existing user work gets fixed only if the user opted into "fix everything".

## Phase 1 — launch a round

1. Write the round prompt to a file: `<scratchpad>/agent-loop/round-<N>.prompt.md` (a file avoids shell quoting of a multi-KB prompt).
2. Launch in the background (Bash `run_in_background: true`); a round takes 2–10 minutes:

```bash
python3 <skill-dir>/scripts/loop.py run <agent> <scratchpad>/agent-loop/round-<N>.log <scratchpad>/agent-loop/round-<N>.prompt.md [--model <M>] [--effort <E>]
```

`run` validates `--model` and `--effort` against `models <agent>` (exit 2 and a message naming the supported values otherwise), starts the reviewer with stdin from `/dev/null` (codex hangs forever on "Reading additional input from stdin..." otherwise), streams its JSONL output into the log, and appends an exit marker line. Arguments after `--` go to the reviewer CLI verbatim (rarely needed); anything else before `--` is rejected, so a stray `-m` cannot bypass validation.

Round-1 prompt structure (later rounds: see Phase 4):

```
# Review Request
## Problem
<one paragraph; tell it this is a read-only review, to run 'git diff HEAD',
and to read each untracked in-scope file in full>
## Context
<what the change does, key files, design facts to take as given>
## Question
Full review: correctness bugs, edge cases, races, API misuse, lifecycle leaks.
Provide severity-ranked findings with file:line, failure scenario, and fix
recommendation. If nothing actionable remains, state explicitly: NO FINDINGS.
```

## Phase 2 — live feedback while it runs

Immediately after launching, arm a Monitor on the log using the bundled watcher:

```
Monitor:
  command: python3 <skill-dir>/scripts/loop.py watch <scratchpad>/agent-loop/round-<N>.log "<agent> r<N>"
  description: <agent> round <N> progress
  timeout_ms: 900000
  persistent: false
```

The watcher polls the log every 10 s (override with `WATCH_INTERVAL=<s>` in the Monitor command if events get auto-throttled) and emits, each prefixed `[label +MmSSs]`:
- every line of each narration block (what the reviewer is checking, what it has confirmed so far; first 40 lines per block),
- `$ <command>` for each shell command (`bash -lc` wrapper stripped),
- `> <tool> <target>` for structured tools (`> read path`, `> grep pattern`, `> find`, `> ls`, `> webfetch url`),
- `! exit N: <first output line>` when a command fails; `! <tool> failed: ...` when a tool call fails,
- `! error: <message>` for agent-level errors (auth, usage limit, provider failure),
- `| <line>` for raw non-JSON output (CLI banners, stderr; useful when login is missing),
- `heartbeat: ...` after 60 s without other events (elapsed, command count, last command),
- `STUCK` (no agent output after 90 s) and `STALLED` (no growth for 6 min),
- `done: <commands>, <tokens>, exit <code>; verdict: <first line of the final answer>`.

It keys completion on the exit marker that `run` appends — never key a watchdog on `pgrep`, which matches later rounds and produces false stall alarms.

React to events — **after every watcher notification, post a short progress note for the user** (2–4 sentences, then end the turn and wait for the next event). Translate the raw lines, do not repeat them:
- Say what the reviewer is doing in plain words: which files or diffs it is reading, what it is grepping for and why (infer the hypothesis from the pattern — e.g. `rg "markPastDue"` = tracing callers of markPastDue), whether it is running tests or a build.
- Quote or paraphrase its narration: what it says it has confirmed, what it suspects, what it plans next.
- Give the elapsed time and where it is in the review: still reading the scope, cross-checking a suspected issue, verifying with tests, or writing the answer.
- Call out failed commands (`! exit N`) and say whether they matter (a missing tool or a read-only sandbox refusing a build is worth one sentence; a `grep` with no matches is not).
- Heartbeats with no new commands mean the model is thinking; say so and give the elapsed time.
- `! error` with a usage limit or auth message → the round cannot succeed; tell the user, do not relaunch blindly. Offer another installed reviewer.
- **STUCK** → the CLI produced nothing: usually login/auth or a provider outage. Kill the reviewer process tree (`pgrep -af "<binary>"` with the binary from the log's first line, e.g. `opencode2`; match the full command, then `kill`), relaunch the same round once, arm a fresh watcher. If it sticks again, tell the user to run the CLI by hand once.
- **STALLED** → check the log tail; if genuinely wedged, kill and relaunch once; if it stalls twice, tell the user instead of looping.
- A late event from a previous round's watcher is noise; say so briefly and move on.

While waiting, do not block: process the previous round's bookkeeping, or simply end the turn — the completion notification re-invokes you.

No Monitor tool available (e.g. running as a subagent)? Fall back to polling: after launching `run`, run the watcher itself as a second background Bash command — its stdout lands in that task's output file, and you check both files when notified or between steps. The stall rules stay the same.

## Phase 3 — read results, report, triage, fix

The log is large (the full JSONL transcript). Read only the final answer:

```bash
python3 <skill-dir>/scripts/loop.py answer <scratchpad>/agent-loop/round-<N>.log
```

If it prints `<no final answer found>`, it also prints the last 12 KB of the log; read that for the error.

**Round report** — write it for the user before triage or any fixing, in this shape:

```
### <agent> round <N> — <model> @ <effort>, <elapsed>, <commands> commands, <tokens> tokens
Verdict: <NO FINDINGS | K findings (n high, m medium, k low)>

What the reviewer checked: <2–4 sentences from its narration and commands: which files/diffs it read,
what it traced, what tests or artifacts it verified, and any caveats it stated
(e.g. could not run the build in the read-only sandbox)>

Findings:
1. [<severity>] <file:line> — <what the reviewer claims, in plain words>
   Failure scenario: <the concrete input/state → wrong behavior, in the reviewer's words when precise>
   Why it matters: <one sentence: impact and who hits it>
   Reviewer's fix: <its recommendation>
   Decision: Fix | Accept — <one-line reason>
2. ...

Reviewer confirmed OK: <anything it explicitly verified and cleared, e.g. "round-5 lock fix is correct and covered by test X">
```

Quote the reviewer verbatim where a paraphrase would lose precision (exact conditions, numbers, method names). Do not compress several findings into one line; the user wants to understand each one, not just count them. On NO FINDINGS, still report what the reviewer verified and any caveats.

Triage each finding into:
1. **Fix** — real, in scope.
2. **Accept** — by-design tradeoff or out of scope. Record it with a one-line justification; it goes into the next round's accepted-limitations list. Tell the user what you accepted and why — they may overrule.

Implement fixes with a subagent (default: `model: "opus"`, general-purpose) so the orchestrator context stays lean; if the Agent tool is unavailable, fix inline instead. The spec you write it is the quality lever — include: exact files, per-finding failure scenario and required behavior, the project's code style rules, mandatory verification commands (syntax check, build/pack, tests), a request for per-fix file:line references and behavior traces in its report, and "do NOT commit". Sanity-check the report against the findings before the next round; you own correctness, not the subagent.

## Phase 4 — next round

Re-run Phase 1 with a delta prompt so findings don't recur and the list converges:

```
# Re-Review Request (round <N>)
## What changed since round <N-1> (your findings -> fixes)
<numbered: finding -> how it was fixed>
## Accepted design limitations — do NOT report these
<cumulative list, grows monotonically across rounds>
## Question
Anything actionable left? ... If nothing actionable remains, state explicitly:
NO FINDINGS.
```

After the fix round and before launching the next one, add a short fix digest under the round report: per finding, what changed (file:line) and how it was verified; plus the accepted items with their reasons.

## Convergence and stopping

- Stop when the reviewer states **NO FINDINGS** (or reports only items already on the accepted list — add a reminder to the next prompt rather than fixing them).
- Findings often arrive as families (e.g. one unchecked-return finding usually means siblings nearby). Fix the whole family in one round — sweep for the same pattern across the file — or the loop drags on one member at a time.
- After 5 rounds without convergence, check in with the user: the remaining findings are usually judgment calls, not defects.
- After the final round, run your own fresh verification (build/lint/tests) before declaring done — the reviewer's checks don't replace yours.
- Close with a loop summary: a table of rounds (findings → fixed / accepted), the cumulative accepted-limitations list, and the verification you ran.
- Never commit; the user commits.
