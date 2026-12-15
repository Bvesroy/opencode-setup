# Mandatory Pre-Publish Security & Hygiene Checklist

Before running `git push` or `gh repo create`, verify every item below:

- [ ] **No API Keys or Tokens**: Scanned working tree, staged diff, and commit history with `python3 scripts/run.py secret_scan.py --project "$P" --history`.
- [ ] **No Private Keys or Certificates**: Confirmed zero `.pem`, `.key`, `.p12`, `.pfx`, `id_rsa`, or `id_ed25519` files are tracked.
- [ ] **No Environment Files**: Confirmed `.env`, `.env.local`, and `.env.production` are untracked and listed in `.gitignore` (while `.env.example` with safe dummy values is allowed).
- [ ] **No Accidental Databases or Dumps**: Confirmed zero `.sqlite`, `.sqlite3`, `.db`, or `.sql` dumps containing user data are staged.
- [ ] **Git History Checked**: Scanned recent commit diffs for accidentally committed credentials that were later deleted in the working tree. (If found, warn the user to rotate immediately.)
- [ ] **AI Watermarks Audited**: Scanned via `python3 scripts/run.py branding_scan.py --project "$P"` (and `--strip --write` when removing self-inserted agent promo banners) while preserving all third-party licenses and copyrights.
- [ ] **Visibility Confirmed**: Verified that private repositories remain private unless the user explicitly authorized public publication.
