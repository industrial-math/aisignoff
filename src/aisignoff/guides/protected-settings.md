## Protected settings

- Leave `SIGNOFF.toml` to the person signing off. Its protected settings include `exclude`,
  `[history]`, `[review] dir` and which paths are under override annotations.
- The gate file (`.github/aisignoff-gate.toml`) and the configured ignore-revs file's entries are
  protected. Ask the maintainer to handle changes to protected settings.
- Review files are add-only for ordinary changes. An authorised branch re-review can replace stale
  entries through `attest --self`. A record that covers no lines can be removed under the review
  rules.
- If the default branch renamed or deleted a file the change edits, or both branches changed the
  same protected file, the author must merge or rebase the default branch in first.
