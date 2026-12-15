# Third-party notices

The installers, sanitizer and authored config in this repo are MIT (see LICENSE).
Vendored **skills** under `payload/agents-home/skills/` and `payload/config/skills/`
are third-party works reproduced verbatim so a fresh machine gets the identical
library offline. Their licenses remain with their respective authors; the lockfile
sources below identify upstream repositories. Remove any skill you do not want.

## Locked skill sources (`~/.agents/.skill-lock.json`)

- `Quality-Max/free-qa-skills` - 4 skill(s): agentic-app-risk-review, diff-risk-review, evidence-code-audit, test-quality-review
- `firecrawl/cli` - 9 skill(s): firecrawl, firecrawl-agent, firecrawl-crawl, firecrawl-download, firecrawl-interact, firecrawl-map, firecrawl-parse, firecrawl-scrape, firecrawl-search
- `firecrawl/skills` - 4 skill(s): firecrawl-build-interact, firecrawl-build-onboarding, firecrawl-build-scrape, firecrawl-build-search
- `vercel-labs/skills` - 1 skill(s): find-skills

## Marketplace clones present on the source machine

- `claude-agent-loop-skill` (`.marketplaces/claude-agent-loop-skill`)
- `trailofbits` (`Trail of Bits` skills/plugins marketplace clone)

Skills without a lockfile entry were installed from these and other public
marketplaces; their upstream terms apply.
