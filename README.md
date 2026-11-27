# maclean

Reclaim disk space on your Mac. `maclean` finds the caches that developer tools pile up (Xcode, simulators, npm, Yarn, Gradle, Homebrew, uv and more) and the folders that apps leave in `~/Library` after you uninstall them. It shows how big each one is and lets you pick what to clean in an interactive list.

```
  maclean 1.0.0   63.2 GB can be cleaned · 115 GB free

  XCODE
› [x] swiftpm       Swift Package cache          2.6 GB ██           packages download again
  [ ] derived       DerivedData                  104 KB █            next build starts from scratch
  SIMULATORS
  [ ] sim-erase     ! Erase all simulators       682 MB █            keeps devices, wipes their apps
  JAVASCRIPT
  [x] yarn          Yarn cache                  16.3 GB ████████████
  [x] npm           npm cache                   12.2 GB █████████
  LEFTOVERS (BEST GUESS)
  [ ] Application Support/OldApp                 402 MB ███          moves to Trash

  Selected: 3 items · 31.1 GB
  ↑↓ move  space select  a all safe  n none  d dry run  enter clean  ? help  q quit
```

- **One file, no dependencies.** It's a zsh script, and zsh ships with every Mac.
- **Safe by default.** You review everything before it runs, and dry run shows exactly what would happen. Leftover folders are only moved to the Trash, never deleted.
- **Uses each tool's own cleaner** (`npm cache clean`, `brew cleanup`, `xcrun simctl`, `uv cache clean` and so on) wherever one exists.
- **Keeps a log** of everything it cleaned.

## Install

**Homebrew**

```sh
brew install Abdelrahman-Yasser-1/tap/maclean
```

**One line, no Homebrew**

```sh
curl -fsSL https://raw.githubusercontent.com/Abdelrahman-Yasser-1/maclean/main/install.sh | zsh
```

This puts `maclean` in `~/.local/bin`. Set `PREFIX=/some/dir` before `zsh` to install somewhere else.

**From a clone**

```sh
git clone https://github.com/Abdelrahman-Yasser-1/maclean.git
cd maclean && ./install.sh
```

To uninstall, run `./install.sh --uninstall` or `brew uninstall maclean`.

## Use

| Command | What it does |
|---|---|
| `maclean` | Opens the interactive picker. |
| `maclean scan` | Shows what can be cleaned and how big it is. Add `--json` for scripts. |
| `maclean list` | Lists every target ID without measuring anything. |
| `maclean clean npm gradle` | Cleans the targets you name, after one confirmation. |
| `maclean clean derived -n` | Dry run: prints what would happen and changes nothing. |
| `maclean leftovers` | Lists folders from apps that are no longer installed. |
| `maclean leftovers -t` | Asks about each leftover and moves the ones you approve to the Trash. |
| `maclean history` | Shows what `maclean` cleaned before. |

### Picker keys

| Key | Action |
|---|---|
| `↑` `↓` or `k` `j` | Move |
| `space` | Select or unselect the current line |
| `a` | Select every safe cache (not leftovers, not lines marked `!`) |
| `n` | Select nothing |
| `d` | Turn dry run on or off |
| `enter` | Review the selection, then press `y` to clean |
| `?` | Help |
| `q` or `Esc` | Quit without changing anything |

## What it cleans

The full list, with the exact command each target runs, is in [docs/targets.md](docs/targets.md). In short:

- **Xcode:** DerivedData, SwiftUI Previews, device support files, Swift Package and CocoaPods caches.
- **Simulators:** unavailable simulators. Erasing all simulators is a `!` target, because it wipes their apps and data.
- **JavaScript:** npm, Yarn, pnpm, Bun, React Native downloads (Hermes, DotSlash, Sentry), and Playwright and Puppeteer browsers.
- **Android and Java:** Gradle caches and wrapper downloads.
- **Python:** uv and pip.
- **Other tools:** Homebrew, Rust crates, Go build cache, and unused Docker data (a `!` target).
- **Apps:** a VS Code update that has been downloaded but not installed.
- **System:** logs older than 7 days, and emptying the Trash (a `!` target).
- **Leftovers:** folders in `~/Library` that match no installed app. See [docs/leftovers.md](docs/leftovers.md).

Targets whose tool isn't installed are hidden.

## Configure

| File | Purpose |
|---|---|
| `~/.config/maclean/keep` | Folder names that should never be flagged as leftovers, one per line. |
| `~/.config/maclean/targets.zsh` | Your own cleanup targets. See [docs/extending.md](docs/extending.md). |
| `~/.config/maclean/history.log` | Log of everything `maclean` cleaned. |

## Good to know

- After cleaning, the next build or install is slower while caches download again. That's expected.
- macOS can take a minute to report all of the freed space. Simulator sizes look larger than the space they really free, because simulators share files with the iOS runtime.
- `maclean` refuses to run with `sudo`. It only touches folders in your home directory.
- Some folders in `~/Library/Containers` are protected by macOS. If moving one fails, delete it in Finder.

## Docs

- [Targets](docs/targets.md): every target and the command it runs
- [Leftovers](docs/leftovers.md): how leftover detection works, and its limits
- [Extending](docs/extending.md): add your own targets
- [Releasing](docs/releasing.md): tag a version and update the Homebrew tap
- `man maclean` after a Homebrew install, or `man ./docs/maclean.1` from a clone

## Develop

```sh
zsh tests/smoke.sh     # runs against a throwaway HOME, never touches your files
```

## License

MIT. See [LICENSE](LICENSE).
