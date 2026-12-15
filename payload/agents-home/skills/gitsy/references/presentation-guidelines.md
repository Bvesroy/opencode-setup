# README Engineering & Human Documentation Style Guide

> Canonical reference: see [presentation.md](presentation.md) for the complete specification, section order, claims-evidence table, and repository front-door rules.

## 1. Writing Like a Thoughtful Engineer
- **Lead with concrete utility**: State what the software does, what platform it runs on, and why it exists in the first two sentences.
- **Show, don't hype**: Replace adjectives like "blazingly fast", "revolutionary", "seamless", or "next-generation" with specific architectural facts (e.g., "Zero runtime dependencies; parses 10k lines in 14ms using Python's standard library").
- **Voice & owner style**: Default to dry, direct developer prose (with tasteful dry wit in limitations or troubleshooting). However, **the owner's stated style outranks that default** — if the owner's writing uses sarcasm, deadpan humor, or emoji, carry that voice in the opening, repository description, and release notes while keeping facts, commands, paths, versions, checksums, and limitations 100% plain and literal.

## 2. Visual Presentation Rules
- Store repository visual assets under `docs/assets/` (screenshots under `docs/assets/screenshots/`).
- Always distinguish **Real Application Captures** (`docs/assets/screenshots/*.png` or `docs/assets/cli-demo.svg` captured from real execution) from **Conceptual Diagrams** (`docs/assets/architecture.svg`, explicitly labeled conceptual in both `alt` text and caption).
- Optimize SVGs and PNGs so they render cleanly in both GitHub Light Mode and Dark Mode (use dark-slate cards `#0f172a` with high-contrast `#f8fafc` typography and self-contained borders).
