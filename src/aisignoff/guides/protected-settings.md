## Protected settings

- Leave `SIGNOFF.toml` to the person signing off. When the target or proposal uses history mode,
  a separate protection check covers the whole file, including comments, human attestations and
  corrections. A repository that requires this check needs a maintainer override to land changes.
- The gate file (`.github/aisignoff-gate.toml`), the applicable ignore-revs files and trusted host
  workflow inputs are also protected. A new ignore-revs entry names the commit that landed the
  reformatting, so it goes into a follow-up: a commit of this branch is refused. Static-to-static
  changes are outside the protection check.
- Review files are add-only for ordinary changes. An authorised branch re-review can replace stale
  entries through `attest --self`. A record that covers no lines can be removed under the review
  rules.
- Sync the topic with the current default branch before a binding check. The author can merge or
  rebase the target into the topic. Fetch the actual target tip and run the check in a clean checkout.
- In the separate-check workflow protected changes can accompany ordinary code. Candidate
  validation still checks the proposed rules, and review-folder moves and new reviews must
  preserve their evidence and freshness. A legacy binding-lint workflow still requires isolated
  maintenance and its trusted `--allow-protected-change` flag for protected changes.
