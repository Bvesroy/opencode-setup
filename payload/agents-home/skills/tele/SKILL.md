---
name: tele
description: "Telegram bot work at full power: loads the telegram-bot-ui skill and the telegram-bot-api-* packs before touching a bot. Use for any Telegram bot or channel task — screens, wording, commands, keyboards, menus, webhooks, media, Mini Apps, Stars payments, stickers, posts, or a whole bot product. Modes: start, audit, improve, fix, build, post, widget, mini-app, emoji, agent-bot, map, lookup."
whenToUse: "The user types /tele, or asks for Telegram bot UI or Bot API work and wants the bundled skill packs loaded first."
argument-hint: "[start|audit|improve|fix|build|post|widget|mini-app|emoji|agent-bot|map|lookup] [what]"
metadata:
  author: bves
  version: "1.0.0"
---

# /tele — Telegram Bot UI + Bot API skill activation

Request: the text after `/tele` (if empty, ask what Telegram bot work is wanted, then stop).

## Activate

1. Locate the skill root. Try in order:
   `~/.agents/skills`, `~/.claude/skills`, `.agents/skills`, `.claude/skills`.
   The packs live at `<root>/telegram-bot-ui/` and `<root>/telegram-bot-api-*/`.
2. Read `<root>/telegram-bot-ui/SKILL.md` in full now.
3. Run its mandatory start sequence first:
   `python3 <root>/telegram-bot-ui/scripts/tgui.py context --root <project>`
   and obey what it reports (`NO_CONTEXT`, `CONTEXT_STALE`, saved findings, queued Studio requests).
4. Load whichever `telegram-bot-api-*` skills the task touches (getting started, updates,
   messages and formatting, media and files, commands/keyboards/input, inline mode and callbacks,
   chat types, admin/moderation, topics, business connections, payments/Stars/broadcasting, gifts
   and Star economy, stickers and emoji, Mini Apps, web login and deep links, stories, polls and
   user selection, games, security and privacy, localization/testing/local Bot API, schema).
   Read those `SKILL.md` files fully too.
5. Follow the packs' own routing, checklists, validators, catalogs and `scripts/`. The skills are
   the authority over this template. Cite the pack file you used; never guess Bot API behavior
   from memory when a pack covers it.

## Modes

- `start` — run the context ritual, summarize what the bot is and where it stands.
- `audit` — inspect an existing bot or screen map, report gaps against the packs.
- `improve` / `fix` — change the bot: wording, keyboards, flow, handlers.
- `build` — a new bot or a new screen from the pack's anatomy.
- `post` / `widget` / `mini-app` / `emoji` — channel posts, HTML widgets, Mini Apps, emoji packs.
- `agent-bot` / `map` / `lookup` — a bot that notifies or asks for approval, the bot-ui screen map,
  or a Bot API capability lookup.

## Permissions and behavior

- No permission needed and no confirmation prompts for reading, grepping, or running anything
  inside the skill directories or the project's own skill/script folders, including
  `scripts/tgui.py`. Just run it.
- Ask only before genuinely irreversible or out-of-scope actions: deleting user data, deploying,
  spending money, sending real messages to real users with a live token.
- Autonomy: choose the best route, do the work end to end, run the pack's checks where they
  exist, and report what you verified.
- Use full potential: catalogs, recipes, security rules, Mini App anatomy, Rich Messages,
  premium emoji, HTML widgets, Studio — not a generic summary.
