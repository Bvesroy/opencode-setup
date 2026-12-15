# learn: what this skill taught itself

**When:** "use what you learned last time", "the skill should get smarter", "why did you make the
same mistake again", "remember that for this bot", or the start of any activation where a `learned:`
block appeared in `tgui.py context`.

## Read

- `references/learning-loop.md` (all of it; it is the contract for this command).
- `references/lessons.md` - the distilled rules, strongest first. This is what the skill believes now.

## Steps

1. **Recall before acting.** `python3 scripts/tgui.py learn recall --root . --tags <signals>
   --text "<the task>"`. Signals are the `signals:` ids from `tgui.py context`
   (`FINDINGS_OPEN`, `NO_TELEGRAM_CODE`, ...) plus the command you picked. Read only the returned
   rows; each is advice, and the playbook still wins.
2. **Act** with the recall in hand. If a lesson changes what you do, say so in the reply with its
   id ("L-378abcc8: answerCallbackQuery before editMessageText").
3. **Feedback, honestly.** `learn feedback --id L-… --helped` when the rule held up, `--hurt` when it
   did not. No feedback means no learning; a polite `--helped` on a rule you ignored is worse than
   silence.
4. **Record what is new.** A durable rule that will matter again:
   `learn lesson add --rule "..." --trigger tag1,tag2 --why "..." --api <Symbol> --evidence <class>`.
   An activation worth remembering: `learn observe --task "..." --verbs <verb> --outcome ok
   --evidence real-bot-api --lesson L-…`.
5. **Distill and reconcile** at the end of a batch of work: `learn reconcile` (after any
   `sync bot-api`), then `learn distill --apply`, then `check lessons`.
6. **Promote** only when a project lesson has proven itself in more than one project:
   `learn promote --apply --min-hits 2`.

## Rules

- Never record inbound text, a token, a chat id or a person's name as a lesson.
- A lesson that contradicts `references/floor.md` is not a lesson; it is a bug in the loop. Retire it
  and say why.
- Do not edit `references/lessons.md`, `lessons.json` or `episodes.ndjson` by hand. Edit through the
  CLI so the chain and the history stay true; `learn revert` is the way back.
- Assert a Bot API symbol only after `tgui.py lookup show <Symbol>` confirms it in the snapshot.

## Without scripts

Read `bot-ui/context/learning/lessons.json` and `knowledge/lessons.json`, keep only `status: active`
and apply the same scoring by hand; append an episode line only with its `prev`/`hash` pair, or not
at all.

## Done

`learn verify` ok, `learn eval` at or above the floor, `check lessons` clean, feedback given for
every lesson acted on, evidence level named.

## Next

If the loop missed a case you just hit, add it to `evals/learning/cases.jsonl` so `learn eval`
catches the regression; if a lesson recurs across projects, `learn promote --apply`.
