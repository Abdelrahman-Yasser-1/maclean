# maclean

Reclaim disk space on your Mac. `maclean` finds the caches that developer tools pile up (Xcode, simulators and their runtimes, npm, Yarn, Gradle, the Android SDK, Homebrew, uv and more) and the folders that apps leave in `~/Library` after you uninstall them. It shows how big each one is and lets you pick what to clean in an interactive list.

![maclean Overview, Clean up, review and Certificates](docs/demo.gif)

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
| `maclean` or `maclean ui` | Opens the interactive app on Overview. |
| `maclean pick` | Opens the app on Clean up. |
| `maclean scan` | Shows what can be cleaned and how big it is. Add `--json` for scripts. |
| `maclean clean npm gradle` | Cleans the targets you name, after one confirmation. |
| `maclean clean -p web` | Cleans a profile (a named set of targets). |
| `maclean clean derived-old -o 14` | Uses 14 days instead of 30 for the age-based targets. |
| `maclean leftovers -t` | Asks about each leftover folder and moves the ones you approve to the Trash. |
| `maclean doctor` | Disk report: biggest folders, Xcode archives, device backups, big downloads, snapshots. |
| `maclean certs` | Checks signing certificates, their private keys, Apple intermediates and provisioning profiles, with a hint for each problem. `--json` for scripts, `--test-signing` to try each key. See [docs/certificates.md](docs/certificates.md). |
| `maclean setup` | Choose scan folders, automatic cleanup and mouse preferences again. |
| `maclean config …` | List, get, set, add/remove, reset, or edit saved settings. See [configuration](docs/configuration.md). |
| `maclean schedule weekly` | Cleans the `light` profile every Monday at 11:00. See [docs/scheduling.md](docs/scheduling.md). |
| `maclean node-modules scan --json` | Discover project dependencies under configured roots. |
| `maclean node-modules scan --all --json` | Search accessible mounted volumes for dependency directories. |
| `maclean node-modules clean --path ~/Projects/app --dry-run` | Validate dependency cleanup for one selected project. |
| `maclean profiles` | Lists profiles. |
| `maclean list` | Lists every target ID without measuring anything. |
| `maclean about [--json]` | Prints version, source, docs, issues, changelog, license, installation path and author links. |
| `maclean history` | Shows what `maclean` cleaned before. |
| `maclean update` | Updates to the latest release. `--check` only tells you if there is one. |

`maclean projects` remains an alias for `maclean node-modules`, with the same options, behavior and JSON fields.

Add `-n` to any clean for a dry run, `-y` to skip the confirmation, or `-f` to measure again instead of using sizes from the last 10 minutes.

### Terminal companion

The mint mascot follows loading, review and cleanup, with a quiet companion on Overview and Certificates when there is room. It uses the approved A character at 40×16, 26×10 and 14×5 cells, and the small C mark at 6×2 cells. Expressions reflect the current work; the mascot never delays startup.

Use `maclean --no-mascot` to hide it for one run, or `maclean config set mascot off` to save that choice. `--no-animation` keeps static expressions; Settings → Display → Animation offers full, reduced and off. Reduced and off both change expressions only when the state changes. `MACLEAN_NO_MASCOT=1` and `MACLEAN_NO_ANIMATION=1` work too. CLI commands and redirected/CI output have no mascot. `NO_COLOR` keeps a monochrome shape; `--ascii` uses plain characters. See [configuration](docs/configuration.md) for palette controls.

### The interactive app

`maclean` opens six screens. Switch with **1**–**6**, **Tab** / **Shift-Tab**, or a click on the tab row.

| Screen | What it shows |
|---|---|
| **1 Overview** | Free disk space, how much you can free safely (no double counting), and a short "Worth a look" list. **Enter** opens Clean up; **a** selects every safe cache. |
| **2 Clean up** | One list of everything maclean can remove: caches, project `node_modules`, folders left by deleted apps and stale provisioning profiles. Filter chips: All, Safe, Careful, node_modules, Leftovers, Profiles, Selected. |
| **3 Certificates** | Signing certificates, Apple intermediates and provisioning profiles, with "What to do" for the focused row. Certificates are report only; your expired and replaced profiles can be selected and moved to the Trash. |
| **4 History** | What maclean cleaned and how much it freed. |
| **5 Settings** | Change all common settings in place: cleaning, schedule, project folders, signing warnings and display. Changes save immediately. **Enter** edits, **←/→** steps presets, **x** resets, and **e** opens the saved file in your Mac text editor. |

| **6 About** | A centered card: **maclean 1.2.0**, tagline, and a dim facts row (license · install method · config folder), then **Project** (source code, docs, report an issue, changelog) and **Author** sections with an icon and label per row. **↑/↓** focuses a row, which shows its action at the right; **Enter** or a click opens it, **c** copies its value. Unknown contact details stay hidden. The compact mascot shows at the top right only when the window is wide enough to leave content untouched. |

The status bar shows the running total of your selection and the keys that matter there. About offers **enter Open**, **c Copy**, **? Keys**, **q Quit**. A selected parent includes its children (for example DerivedData, all projects includes DerivedData not used in 30 days), so the child shows **Included above** and is never counted twice.

maclean opens with a centered loading block showing progress while it measures. Tabs, free space and selection totals appear after loading. Startup and refresh (`r`) share this layout; while loading only **q** and **Ctrl-C** quit.

Cleaning stays inside the app. After you approve the review with `y`, a **Cleaning** screen lists every item with its state (waiting, running, done with the space freed, or failed with the reason), a `3 of 7` counter and the last lines of the running command's output. **q** stops after the current item; **Ctrl-C** does the same and closes the app, and a second Ctrl-C stops right away. When it finishes you see the total freed and each result (`Enter` goes back, `q` quits), and only what was cleaned is measured again, so the rest of the list keeps its sizes and the app does not reload. Items that may ask for your password (a command with `sudo`) and the typed `DELETE` step for `node_modules` still run on the normal terminal screen, then the app comes back. `r` still measures everything again. The footer keeps the centered author credit. Small windows omit the tip first, then the biggest-item line.

Every screen has two columns of side padding and an empty row above and below. Below 60 columns the side padding becomes one column; below 16 rows the empty rows disappear.

**Enter** (or **x**) opens the review. It groups the selection into *Deletes data*, *Moves to Trash* and *Rebuilds on its own*, lists anything already covered under *Not included*, and accepts **y** only on its last page. A project's `node_modules` is cleaned after that, one project at a time, with a fresh check and a typed **DELETE**. Leftovers and profiles only move to the Trash. After a cleanup maclean measures again and returns to Clean up; press **q** at the prompt to quit instead.

Under the **node_modules** filter, **m** searches the entire Mac (read only, Esc stops it) and **v** opens the scan report. node_modules folders that can't be removed show why (`! In use`, `! Can't check`, `! Has changes`, `! Used recently`, `! Protected`…); **i** explains what to do.

In **Settings**, open **Folders to scan** or **Protected folders**, then press **a** to browse a nested folder tree. Use **↑/↓** to move, **→/Enter** to expand, **←** to collapse or move to the parent, and **Space** to choose. **.** shows hidden folders, **/** filters loaded names, **t** in the list types a path, and **Esc** goes back. Mouse clicks focus rows, expand folders or toggle checkboxes. Choosing a parent asks before replacing chosen folders inside it; the last scan folder cannot be removed.

On the first interactive start without either configuration file, setup offers common folders to scan for node_modules, optional weekly cleanup with the light profile, and mouse preferences. **Esc** skips and remembers that choice. Run `maclean setup` to reopen it. Demo mode and `maclean pick` bypass automatic setup. Cleanup profile and automatic cleanup rows open pickers; changing a LaunchAgent still requires a typed **y**. Number editors show presets and allowed ranges.

The **Grow small windows** Display setting (`grow_window`, on by default) asks the terminal to enlarge windows smaller than 100 × 30 on interactive start, without shrinking either dimension. maclean waits up to about 300 ms and restores the original size after leaving the alternate screen on quit only if growth was observed. Disable it with `maclean config set grow_window off` or `MACLEAN_NO_RESIZE=1`.

Terminal.app supports this request. iTerm2 supports it unless “Disable session-initiated window resizing” is enabled; xterm, Kitty and WezTerm generally support it. Warp, Ghostty, VS Code, tmux, cmux and Alacritty may ignore it or lack support. Requests are skipped in VS Code and inside tmux/screen. Unsupported terminals continue at the current size, with a notice showing the required and current dimensions below the 40 × 10 minimum.

The terminal supplies its own colors. Use `--no-color` or `NO_COLOR=1` for plain text and `--ascii` or the environment variable `UI_ICONS=ascii` to force ASCII glyphs, including when settings were saved. Set `UI_MOUSE=0` to turn off mouse reporting. At 130 inner columns and wider (134 terminal columns with padding), Clean up and Certificates show a details pane on the right.

### Keys

| Key | Action |
|---|---|
| `1`…`6`, `Tab`, `Shift-Tab` | Switch screen |
| `↑` `↓` or `k` `j`, `PgUp` `PgDn`, `g` `G` | Move, page, jump |
| `space` | Select or unselect the row (rows marked `[–]` can't be selected; the status bar says why) |
| `enter` or `x` | Review the selection, then type `y` |
| `i` or `→` | Details of the row |
| `esc`, `←`, `Backspace` | Back (clears a search first; does nothing on Overview) |
| `/` | Search names, IDs, paths, groups and notes |
| `f` / `F` | Next / previous filter |
| `s`, `c` | Sort (size, name, kind), collapse a group |
| `a` | Select every safe cache (never `!` items, leftovers, node_modules or profiles) |
| `p` | Add a profile (web, ios, android, python, light, all-safe) |
| `n` | Select nothing |
| `d` | Dry run on or off |
| `r` | Measure again (on Certificates: check again) |
| `m` / `v` | Search entire Mac / scan report (node_modules filter) |
| `?` | All keys |
| `q` | Quit |

About links use the default browser, email app or phone app. In demo mode opening a link only reports what would open. About content scrolls in short windows.

Fast trackpad and mouse-wheel scrolling preserves every step while batching screen redraws; quitting drains queued mouse input before restoring the terminal. The mouse can click tabs, filter chips, rows (which also toggles them), "Worth a look" lines and key hints. Approval is never clickable: `y` and `DELETE` are always typed.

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
| Certificates and profiles | Your expired and replaced provisioning profiles `!` (moved to the Trash; certificates are never removed) |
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
- [node_modules cleanup](docs/projects.md) for dependency scans and reviewed cleanup
- [Certificates](docs/certificates.md): code-signing checks, statuses, JSON and exit codes
- [Scheduling](docs/scheduling.md): automatic cleaning with notifications
- [Leftovers](docs/leftovers.md): how leftover detection works, and its limits
- [Releasing](docs/releasing.md): how a release reaches GitHub and Homebrew
- [Contributing](CONTRIBUTING.md)
- `man maclean` after installing

## License

MIT. See [LICENSE](LICENSE).
