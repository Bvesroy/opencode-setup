---
description: Telegram bot work — load the telegram-bot-ui and telegram-bot-api skill packs at full power
---
Activate the Telegram skill packs and use them to their full potential for the request below.

Skills (user-level, always present):
- Primary: `__AGENTS_DIR__/skills/telegram-bot-ui/SKILL.md`
- Bot API pack (21 focused skills): `__AGENTS_DIR__/skills/telegram-bot-api-*/SKILL.md`

How to activate:
1. Read `telegram-bot-ui/SKILL.md` in full now.
2. Run its mandatory start sequence first (`python3 <skill>/scripts/tgui.py context --root <project>` from inside the skill directory), and obey whatever it reports (`NO_CONTEXT`, `CONTEXT_STALE`, saved findings, queued Studio requests).
3. Then load whichever `telegram-bot-api-*` skills the task touches (messages and formatting, media, keyboards, inline mode, payments and Stars, mini apps, emoji, moderation, topics, stories, security, schema, ...). Read those `SKILL.md` files fully. Never answer Telegram API questions from memory when a pack file covers it — cite the pack.
4. Follow the skill's own routing, checklists, catalogs and validators. Use its bundled `scripts/`, `data/`, `references/`, `recipes/` and `evals/` directly. Treat the skill as the authority over this template.

Standing permissions and behavior:
- No permission needed and no confirmation prompts for reading, grepping, or running anything inside `__AGENTS_DIR__/skills/` or the project's own skill/script folders — including `scripts/tgui.py` and the other bundled Python tools. Just run them.
- Only ask before genuinely irreversible or out-of-scope actions (deleting user data, deploying, spending money, sending real Telegram messages to real users via a live token).
- Autonomy: pick the best route, do the work end to end, verify it (run the skill's checks/validators where they exist), and report what you checked.
- Use full potential: catalogs, recipes, security rules, mini-app anatomy, Rich Messages, premium emoji, HTML widgets, Studio — not a generic summary.

Request: $ARGUMENTS

If the request above is empty, ask the user what Telegram bot work they want (new bot, audit, redesign, Mini App, payments, emoji, widgets, posting), then stop.
