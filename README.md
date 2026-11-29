# maclean

Reclaim disk space on your Mac. `maclean` finds the caches that developer tools pile up (Xcode, simulators and their runtimes, npm, Yarn, Gradle, the Android SDK, Homebrew, uv and more) and the folders that apps leave in `~/Library` after you uninstall them. It shows how big each one is and lets you pick what to clean in an interactive list.

![Maclean dashboard and cleanup review](docs/demo.gif)

- **One file, no dependencies.** It's a zsh script, and zsh ships with every Mac.
- **Safe by default.** You review everything before it runs, and dry run shows exactly what would happen. Targets that remove data, not just caches, are marked `!` and never picked for you. Leftover folders only go to the Trash.
- **Keeps what you use.** Age-based targets only remove DerivedData, device support files and simulators you haven't used in 30 days.
- **Fast.** Sizes are remembered for 10 minutes, so a second scan is instant.
- **Hands-off if you want.** Schedule a weekly clean with a macOS notification of what was freed.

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

To update, run `maclean update`, which uses Homebrew if that's how you installed it. To uninstall, run `brew uninstall maclean`, or `./install.sh --uninstall` from a clone.

## Use

| Command | What it does |
|---|---|
| `maclean` or `maclean ui` | Opens the storage dashboard. |
| `maclean pick` | Opens Cleanup Targets directly. |
| `maclean scan` | Shows what can be cleaned and how big it is. Add `--json` for scripts. |
| `maclean clean npm gradle` | Cleans the targets you name, after one confirmation. |
| `maclean clean -p web` | Cleans a profile (a named set of targets). |
| `maclean clean derived-old -o 14` | Uses 14 days instead of 30 for the age-based targets. |
| `maclean leftovers -t` | Asks about each leftover folder and moves the ones you approve to the Trash. |
| `maclean doctor` | Disk report: biggest folders, Xcode archives, device backups, big downloads, snapshots. |
| `maclean certs` | Checks signing certificates, their private keys, Apple intermediates and provisioning profiles, with a hint for each problem. `--json` for scripts, `--test-signing` to try each key. See [docs/certificates.md](docs/certificates.md). |
| `maclean schedule weekly` | Cleans the `light` profile every Monday at 11:00. See [docs/scheduling.md](docs/scheduling.md). |
| `maclean projects scan --json` | Discover project dependencies under configured roots. |
| `maclean projects scan --all --json` | Search accessible mounted volumes for dependency directories. |
| `maclean projects clean --path ~/Projects/app --dry-run` | Validate dependency cleanup for one selected project. |
| `maclean profiles` | Lists profiles. |
| `maclean list` | Lists every target ID without measuring anything. |
| `maclean history` | Shows what `maclean` cleaned before. |
| `maclean update` | Updates to the latest release. `--check` only tells you if there is one. |

Add `-n` to any clean for a dry run, `-y` to skip the confirmation, or `-f` to measure again instead of using sizes from the last 10 minutes.

### Dashboard and cleanup review

Press **Enter** on the dashboard to open Cleanup Targets, or **Tab** to browse the menu. Use the arrow keys or j/k to move and Enter to open a view. The sidebar becomes a separate menu below 80 columns. Scroll the dashboard to see recent activity, schedule status and the measurement timestamp. Smart Scan lists measured targets by size and **r** measures again. Cleanup History reads the existing history file. Settings shows the active configuration. Sections that depend on future features display their availability.

Disk capacity and usage come from the home volume. The largest measured safe cache gives one cleanup estimate without summing overlapping rules. Selected sizes are per-target estimates and can overlap. Project counts and storage trends require project scans and snapshots. The terminal supplies its own colors. Use `--no-color` or `NO_COLOR=1` for plain text and `UI_ICONS=ascii` in config.zsh for ASCII rendering.

### Smart Scan and dependency cleanup

Open **Smart Scan** to see cache targets and project `node_modules` together. The quick scan uses your configured folders. Click **Scan entire Mac** or press **m** to search accessible mounted filesystems without a depth limit. The progress view shows the current root and elapsed time. Escape or Cancel stops it. Open the scan report with **v** to inspect roots and permission diagnostics.

Select a project with Space or click its row, then choose **Review cleanup** or press **x**. **Preview** or **b** performs a dry run. Review performs a fresh check of the exact project and asks you to type **DELETE** before removing its `node_modules`. Dependencies must be reinstalled afterward. Protected, active, uncertain, shared-store and application-managed dependencies remain blocked by validation.

### Mouse and keyboard controls

The menu contains Dashboard, Smart Scan, Cleanup Targets, Projects, Cleanup History, Automation and Settings. Click a sidebar section, a cleanup target, or a visible action button. Use the mouse wheel to scroll. In Projects, click a project to inspect its details.

The arrow keys choose a section from the dashboard. Enter opens it. In Cleanup Targets, arrows move through targets, Space toggles selection, and Enter opens review. Left, Backspace, or Escape returns to the dashboard. Tab or Right opens navigation. Press q to quit.

Cleanup review still requires typing y after reviewing every page. Set `UI_MOUSE=0` in config.zsh to disable mouse reporting and use the keyboard.

### Picker keys

| Key | Action |
|---|---|
| `↑` `↓` or `k` `j` | Move |
| `space` | Select or unselect the current line |
| `a` | Select every safe cache (not leftovers, not lines marked `!`) |
| `p` | Select a profile (web, ios, android, python, light, all-safe) |
| `n` | Select nothing |
| `d` | Turn dry run on or off |
| `r` | Measure everything again |
| `enter` | Review the selection, then press `y` to clean |
| `/` | Search target names, IDs, paths, groups and notes |
| `f` / `s` | Cycle filters / sort order within groups |
| `c` / `i` | Collapse a group / inspect a target |
| `Tab` | Open navigation |
| `PgUp` / `PgDn` | Page through lists and cleanup review |
| `?` | Help |
| `Esc`, `Left`, or `Backspace` | Return to the dashboard |
| `q` | Quit |

## What it cleans

The full list, with the exact command each target runs, is in [docs/targets.md](docs/targets.md).

| Area | Targets |
|---|---|
| Xcode | DerivedData (all, or only projects not built in 30 days), SwiftUI Previews, device support files (all, or only old ones), Swift Package and CocoaPods caches |
| Simulators | Unavailable simulators, simulators not used in 30 days `!`, each installed runtime (iOS 18, iOS 26…) `!`, erasing all simulators `!` |
| JavaScript | npm, Yarn, pnpm, Bun, React Native downloads, Playwright and Puppeteer browsers |
| Android and Java | Gradle caches, old build-tools, old NDK versions `!`, system images no emulator uses `!` |
| Python | uv, pip |
| Other tools | Homebrew, Rust crates, Go build cache, unused Docker data `!` |
| Certificates and profiles | Expired, orphaned and superseded provisioning profiles `!` (moved to the Trash; certificates are never removed) |
| Apps and system | A downloaded VS Code update, logs older than 7 days, emptying the Trash `!` |
| Leftovers | Folders in `~/Library` that match no installed app ([how it works](docs/leftovers.md)) |

Targets whose tool isn't installed are hidden.

## Profiles

| Profile | Cleans |
|---|---|
| `light` | Old DerivedData and device support, Previews, unavailable simulators, old logs, Homebrew downloads, VS Code update, old Android build-tools. Good for a schedule. |
| `ios` | DerivedData, old device support, Previews, Swift Package and CocoaPods caches, unavailable simulators |
| `android` | Gradle caches, old build-tools |
| `web` | npm, Yarn, pnpm, Bun, React Native downloads, test browsers |
| `python` | uv, pip |
| `all-safe` | Every target that only removes caches |

Add your own in `~/.config/maclean/config.zsh`. See [docs/configuration.md](docs/configuration.md).

## Good to know

- After cleaning, the next build or install is slower while caches download again. That's expected.
- macOS can take a minute to report all of the freed space. "Erase all simulators" shows more than it really frees, because simulators share files with their runtime.
- `maclean` refuses to run with `sudo`. It only touches folders in your home directory.
- Some folders in `~/Library/Containers` are protected by macOS. If moving one fails, delete it in Finder.

## Docs

- [Targets](docs/targets.md): every target and the command it runs
- [Configuration](docs/configuration.md): settings, profiles, the keep file and your own targets
- [Projects](docs/projects.md) for dependency scans and reviewed cleanup
- [Certificates](docs/certificates.md): code-signing checks, statuses, JSON and exit codes
- [Scheduling](docs/scheduling.md): automatic cleaning with notifications
- [Leftovers](docs/leftovers.md): how leftover detection works, and its limits
- [Releasing](docs/releasing.md): how a release reaches GitHub and Homebrew
- [Contributing](CONTRIBUTING.md)
- `man maclean` after installing

## License

MIT. See [LICENSE](LICENSE).
