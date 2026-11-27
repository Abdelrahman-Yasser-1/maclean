# Releasing

A release is one tag. GitHub Actions does the rest.

## 1. Prepare

1. Set `VERSION=` near the top of `maclean`.
2. Add a `## X.Y.Z - YYYY-MM-DD` section to `CHANGELOG.md`. Its text becomes the release notes.
3. Run `zsh tests/smoke.sh`.
4. Commit.

## 2. Tag

```sh
git tag v1.2.0
git push origin main --tags
```

## 3. What happens next

1. **`maclean` repo, `release` workflow.** It checks that the tag matches `VERSION` and that the changelog has a section for it, runs the tests, and publishes a GitHub release with the changelog section as notes.
2. **`homebrew-tap` repo, `update formulae` workflow.** It runs every day at 06:17 UTC. When it sees a new release, it updates `Formula/maclean.rb` (URL and sha256), installs and tests the formula, and commits it.

To publish to Homebrew right away instead of waiting for the daily run:

```sh
gh workflow run update.yml -R Abdelrahman-Yasser-1/homebrew-tap
```

People then get the new version with `brew upgrade maclean` or `maclean update`.

## If something fails

- **The release workflow fails on the version check.** Fix `VERSION` or the changelog, then move the tag:

  ```sh
  git tag -f v1.2.0 && git push -f origin v1.2.0
  ```

- **The tap workflow fails.** Its log shows whether the download, install, test or audit step broke. You can always update the formula by hand:

  ```sh
  ./packaging/homebrew/update-formula.sh 1.2.0
  cp packaging/homebrew/maclean.rb ../homebrew-tap/Formula/
  ```

  Then commit and push in `homebrew-tap`.

- **GitHub stops running the daily workflow.** It does this after 60 days without any activity in the tap repo. Re-enable it in the Actions tab, or just push to the tap.
