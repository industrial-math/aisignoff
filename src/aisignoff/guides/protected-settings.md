## Protected settings

- Leave `SIGNOFF.toml` to the person signing off. Its protected settings include `exclude`,
  `[history]`, `[review] dir` and which paths are under override annotations.
- The gate file (`.github/aisignoff-gate.toml`) and the configured ignore-revs file's entries are
  protected. Ask the maintainer to handle changes to protected settings.
- Review files are add-only for ordinary changes. An authorised branch re-review can replace stale
  entries through `attest --self`. A record that covers no lines can be removed under the review
  rules.
- Sync the topic with the current default branch before a binding check. The author can merge or
  rebase the target into the topic. Fetch the actual target tip and run the check in a clean checkout.
- Land changes to scope, mode, attribution, the review folder or the gate as separate maintenance.
  This also applies when adding the first `SIGNOFF.toml` or changing annotation path scopes.
