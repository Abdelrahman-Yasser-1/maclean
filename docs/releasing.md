# Releasing

## 1. Bump the version

1. Set `VERSION=` near the top of `maclean`.
2. Add a section to `CHANGELOG.md`.
3. Run `zsh tests/smoke.sh`.

## 2. Tag and push

```sh
git commit -am "Release v1.0.1"
git tag v1.0.1
git push origin main --tags
```

GitHub then builds the source archive at
`https://github.com/Abdelrahman-Yasser-1/maclean/archive/refs/tags/v1.0.1.tar.gz`.

## 3. Update the Homebrew tap

The formula lives in a separate repository named **`homebrew-tap`**, at `github.com/Abdelrahman-Yasser-1/homebrew-tap`. Homebrew finds it from the `brew install Abdelrahman-Yasser-1/tap/maclean` command.

First time only:

```sh
gh repo create homebrew-tap --public
git clone https://github.com/Abdelrahman-Yasser-1/homebrew-tap.git
mkdir -p homebrew-tap/Formula
cp packaging/homebrew/maclean.rb homebrew-tap/Formula/
```

For every release:

```sh
./packaging/homebrew/update-formula.sh 1.0.1      # fills in the URL and sha256
cp packaging/homebrew/maclean.rb ../homebrew-tap/Formula/
cd ../homebrew-tap
git commit -am "maclean 1.0.1" && git push
```

## 4. Check it

```sh
brew update
brew upgrade maclean || brew install Abdelrahman-Yasser-1/tap/maclean
maclean version
brew test maclean
```
