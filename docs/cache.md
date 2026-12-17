# Speed up with the blame cache

This page is for maintainers of a repository with `[history]` and a long history, whose CI runs take long. At the end your workflow keeps the blame cache from run to run, so that each run only blames the commits since the last one.

With `[history]`, aisignoff works out each line's owner, the commit that landed it, with `git blame --first-parent`, over the whole history on every run ([How a line gets its levels](history.md)). On a long history that is most of a run's time. The cache keeps what `git blame` found at a commit of the default branch, and the next run starts from there.

| Repository | Commits | Lines | Without the cache | With it, one commit behind | With it, at the same commit |
|---|---|---|---|---|---|
| flask | 5,600 | 38k | 1.5 s | 0.6 s | 0.3 s |
| pytest | 18,000 | 188k | 9.4 s | 2.1 s | 1.1 s |
| Django | 35,000 | 1.15M | 5.7 min | 11 s | 3.9 s |

`aisignoff lint`, measured with aisignoff 0.28.9 on 4 cores, as a GitHub runner has. The output with and without the cache was the same in every run. A run that writes the cache for the first time took up to 4% longer than one without it.

## Keep it in CI

A CI run starts from a fresh checkout, so it has no cache unless the workflow keeps it. On GitHub Actions, restore it before the aisignoff steps, and save it after them only in the runs of the default branch:

```yaml
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0
      - uses: actions/cache/restore@v6
        with:
          path: .git/aisignoff
          key: aisignoff-${{ github.sha }}
          restore-keys: aisignoff-
      # ... install aisignoff and run it ...
      - if: ${{ !cancelled() && github.event_name == 'push' }}
        uses: actions/cache/save@v6
        with:
          path: .git/aisignoff
          key: aisignoff-${{ github.sha }}
```

`restore-keys` restores the newest cache of an earlier run. The run blames the commits since that cache's commit, and saves a cache under the new key for the next run. [Set up CI](ci.md#check-what-has-landed) has the whole workflow, and the [example workflows](ci.md#example-workflows) do the same.

**Only the default branch writes it.** A pull request's run reads the cache of the default branch but never saves one, so no pull request can change what a later run reads. The cache is trusted like the repository's own `.git` folder ([contract 7](contract.md#7-the-blame-cache)): keep the `if:` of the save step.

On another CI system, keep the folder `.git/aisignoff/` between runs of the default branch in the same way.

## What it holds

The cache is in the repository's git folder, `.git/aisignoff/`; a linked worktree uses the folder of the repository it belongs to. It holds one file per commit of the default branch, the newest three. For each line of each file, a file holds the commit `git blame` gives it, with the line's number and path there. Binary and empty files and symbolic links aren't in it: the commits that last changed them are found in one pass over the history.

These are facts about the history alone, never levels. A changed `SIGNOFF.toml`, a new attestation or a new review counts on the next run as it would without the cache.

## When a run uses it

A run uses the newest cached commit on the default branch's first-parent history. `git blame` stops there, and a line from before it keeps what blame found at that commit: blame passes a line that a commit didn't change on to the commit's parent, so later commits don't change where it ends up. A file the cache doesn't have, or a line it can't place, is blamed over the whole history.

A cache counts only for the aisignoff release, the git version and the blame options that wrote it: `ignore-whitespace` and the commits of the ignore-revs file. A run with any of them different, or with a cache file that fails its check, blames the whole history and writes a new cache. So the first run after an upgrade of aisignoff or git is slow once, and needs no step of yours. A cache from history that was rewritten, or from another branch, has no commit on this branch's history and is not used.

`check-pr` never uses the cache. A result never depends on it.

## Turn it off

Set `AISIGNOFF_NO_CACHE=1` (any value other than empty, `0`, `false` or `no`). The cache is never committed and needs no check. Deleting `.git/aisignoff/` only makes the next run slower.
