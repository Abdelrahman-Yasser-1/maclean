# Changelog

## 1.2.2 - 2026-11-30

- The Cleaning screen shows the mascot again: it sweeps while items run and reacts when cleaning ends (success, error or stopped). A short list no longer reserves the whole screen.
- The Cleaning screen keeps the blank row between the credit and the keys, like every other screen.
- New demo gif with the animated mascot: loading, Overview, cleaning and About.

## 1.2.1 - 2026-11-30

- Fix stray mouse text (like `[<65;40;12M`) still reaching the shell after quitting on slow or busy Macs and over SSH: leftover input is read all at once, the app waits for 150 ms of quiet, checks once more before it ends, and empties anything left at its time limit.
- `maclean update` and `update --check` work when the GitHub API is rate-limited (common on shared networks) by falling back to the repository's tag list.

## 1.2.0 - 2026-11-30

A new interactive app: six screens (Overview, Clean up, Certificates, History, Settings, About), an animated mascot, cleaning inside the app, node_modules cleanup that works on real Macs, code signing health checks, settings you can change without an editor, and many fixes.

- Keep fast trackpad scrolling responsive by batching redraws and using cached terminal dimensions for mouse packets.
- Drain queued mouse input before restoring terminal echo on exit, including loading-screen quits and interrupts.
- Separate the author credit from the actions/status row with a blank line on every screen; retain the compact layout below 16 terminal rows.
- Clean up without leaving the app and without measuring everything again. After the review's `y` the app stays on its screen and shows a Cleaning screen: one row per item (waiting, running, done with the space freed, failed with the reason), `3 of 7`, and the last lines of the running command's output. `q` or Ctrl-C stop after the current item (a second Ctrl-C stops now); the terminal is restored on every exit. A results screen shows the total freed and every item (`Enter` back, `q` quit). Only the cleaned items (and the ones whose size overlaps them) are measured again, removed `node_modules` rows and moved profiles are dropped, and free space is refreshed; `r` still measures everything. Items that may ask for a password (`sudo`) and the typed `DELETE` step for `node_modules` still run on the normal screen. History entries are unchanged.
- Fix: a failed cleanup whose only output line was a single line showed one character as its reason.
- Fixed: every node_modules row said "Can't check" on a real Mac. Only the current user's live processes must now be visible to `lsof`; other users' processes (unreadable without admin rights) and zombies (no working directory) need not be, but any working directory `lsof` does report for any user still marks a project as in use. A surviving process of yours without a readable folder, or one working inside a project, still blocks removal, and `lsof` exiting non-zero with usable output is accepted.
- A missing default `~/Projects` folder is a normal empty state in the app (Settings offers the folder picker), and `maclean node-modules scan` names the missing folder and how to set another one. Covered by tests.
- Redesign About as a centered card (name and version, tagline, license / install / config facts, then Project and Author sections with icons, a dim label column, and the focused row's action at the right). Project links now include Docs, Report an issue and Changelog. The compact mascot appears at the top right only on terminals wide enough that it covers nothing.

- Fix the app freezing on "Looking for node_modules": the scan now runs in the background with progress (found, reading, measuring N of M), q and Ctrl-C work during it, node_modules sizes are measured in parallel, and the folder walk no longer starts a process per folder. The expensive per-project checks (open files, Git, recent use, hard links, disks) run when you select a project ("Not checked" until then); they still run again before anything is removed.
- Add the approved mint mascot: twelve expressions, four sizes, half-block and ASCII rendering, and dark/light palettes.
- Follow real loading, review, cleanup and signing-health states with foreground-only animation and static scrollback marks.
- Add Display settings for mascot, animation and theme, plus run-specific flags and environment overrides. Preserve monochrome and noninteractive output.
- Add complete frame fixtures, engine/input/performance checks and PTY animation/terminal restoration coverage to CI.

- Center loading without tabs, free space or selection totals; retain the author credit and a centered Quit hint, with reduced detail in short windows.
- Add shared frame padding and matching mouse offsets on every screen; reduce margins in small windows.
- Add the default-on Display setting `grow_window` to request at least 100 × 30 on interactive start and restore an observed change on exit. Skip unsupported multiplexed/VS Code contexts; `MACLEAN_NO_RESIZE=1` disables window operations.

- Name Node dependency cleanup `node_modules` throughout the UI. `maclean node-modules` is the documented command; `maclean projects` remains compatible, including JSON fields and typed DELETE approval.
- Add a sixth About tab (6, Tab/Shift-Tab and mouse) and `maclean about [--json]`: version, project links, license, installation path and author. Open or copy links; unknown contacts stay hidden, and demo mode never opens links. Content wraps and scrolls in small terminals.
- Browse nested scan and protected folders with keyboard or mouse, hidden-folder toggling, loaded-name filtering, coverage checks and immediate saved choices; typed paths remain available.
- Choose cleanup profiles with descriptions and target lists, choose daily/weekly/monthly schedules with typed confirmation, and see number presets and allowed ranges while editing.
- Add first-run setup and `maclean setup` for node_modules scan folders, optional weekly cleanup and mouse preferences, remembered with a hidden `setup_done` setting.

- Save every common Settings change immediately in a managed, atomic `settings.zsh` file, with shared validation and `maclean config` commands for listing, editing, resetting and managing folder lists.
- Edit numbers and folders inside Settings, open the saved file in your Mac text editor, and reload external edits automatically. Advanced `config.zsh` remains supported; command-line options take precedence.

- The interactive app opens at once and shows a loading screen (steps, `n of total` with a bar, the biggest item so far) while it measures, after a cleanup and on `r`. `q` or Ctrl-C stops the measuring jobs and leaves cleanly.

### Interactive app redesign

- Six screens: Overview, Clean up, Certificates, History, Settings and About, with a tab row (1–6, Tab, Shift-Tab, click) and one status bar that always shows the selection total and the keys that matter.
- Clean up is one selectable list of caches, project `node_modules`, leftovers and stale provisioning profiles, with filter chips, search, sort, collapse, info line and a details pane at 130+ columns. Smart Scan, Cleanup Targets, Projects and Automation are folded into it and into Settings.
- Overlap is fixed instead of disclosed: a selected parent (DerivedData, Device support) includes its children, the two simulator cleanups exclude each other, and every total is deduplicated. Overview shows "You can free about X safely".
- New Certificates screen: report-only certificate and intermediate health with "What to do", and stale provisioning profiles that join the selection and move to the Trash after review.
- The review groups items by consequence (Deletes data, Moves to Trash, Rebuilds on its own, Not included, Separate approval) and still accepts a typed y only on its last page. After a cleanup the app measures again and returns to Clean up.
- Blocked projects say why (`! In use`, `! Can't check`, `! Protected`…) and can't be selected. Settings saves common cleaning, project, signing-warning, schedule-profile and display preferences; the weekly schedule retains its confirmation flow.
- Fixed: certificate dates parse in every locale; symlinked profile folders no longer list profiles twice; profiles run with `--yes` (schedules) skip careful targets; `-n` and the confirmation list the profiles `profiles-stale` would move; Trash moves report "Moved N items to the Trash" instead of "Freed about 0 KB".
- Fixed: a project folder that does not exist is no longer reported as a scan failure; Overview says so and opens Settings on "Folders to scan", and a real read failure opens the scan report. The Certificates "What to do" box now shows the whole text (up to 5 lines) instead of cutting it off.
- Fixed: Esc followed quickly by another key no longer swallows that key; demo mode shows the same free space everywhere; `maclean certs` no longer fails when the keychain or profile list is empty.

### Code signing

- The Certificates tab and `maclean certs` now explain what the values mean: column headings, dates with the relative time ("in 326 days", "35 days ago"), plain status labels with a legend of the ones on screen, and details that name every field in plain words.
- `maclean certs [--json] [--test-signing]` checks signing identities, private keys, Apple WWDR intermediates and provisioning profiles, with a one-line hint for each problem. It exits 3 when problems are found. JSON uses `"schema":1`.
- `--test-signing` (opt-in) signs a temporary copy of `/usr/bin/true` with each identity to catch keys that fail with `errSecInternalComponent`.
- New careful target `profiles-stale` moves your expired and superseded provisioning profiles to the Trash (only profiles of a team you have a certificate for, and only superseded by a newer profile that works here for the same app). Orphaned profiles and certificates without their key here are reported for information, never trashed and never counted as problems. A keychain that lists no identities means "can't tell". Certificates and keys are never touched.
- `maclean doctor` has a Code signing summary. `CERT_WARN_DAYS` sets how early expiry warnings start (default 30).

- Add cancellable whole-device dependency discovery with mounted-volume enumeration and permission reports.
- Include node_modules in the TUI Smart Scan and offer preview and confirmed selected-project cleanup.
- Refresh the terminal palette, navigation icons and seven-section menu, with ASCII and NO_COLOR support.
- Protect application-managed dependencies and APFS aliases during cleanup review.

- Show project scan roots and depth, include scope in project JSON, and clear stale results after a failed rescan.

- Click sidebar sections, target checkboxes and action buttons. Scroll with the mouse wheel.
- Use arrow keys and Enter for navigation, back keys to return, and a selectable Projects list with details.

- Responsive storage dashboard with live volume measurements, history and schedule status.
- Search, filter, sort, collapse and inspect cleanup targets. Review the full selection across pages before confirming.

### Project dependencies

- Discover Node projects and dependency directories with native metadata inspection.
- Preview or explicitly approve cleanup for a selected eligible project.


## 1.1.0 - 2026-11-27

### New
- **Simulator runtimes:** each installed runtime (iOS 18, iOS 26…) is its own target, with its size and when it was last used. These are often 5 to 10 GB each.
- **Age-based cleaning:** `derived-old`, `devsupport-old` and `sim-stale` only remove what you haven't used in 30 days. Change the days with `-o DAYS` or `AGE_DAYS` in the config.
- **Android SDK:** old build-tools, old NDK versions and system images that no emulator uses.
- **`maclean doctor`:** disk report with the biggest folders, Xcode archives, device backups, old and big downloads, Time Machine snapshots and duplicate installs.
- **Profiles:** `light`, `ios`, `android`, `web`, `python` and `all-safe`, plus your own in `config.zsh`. Use them with `maclean clean -p NAME` or `p` in the picker.
- **Scheduled cleaning:** `maclean schedule weekly|daily|monthly` sets up a LaunchAgent that cleans a profile and shows a notification.
- **`maclean update`:** updates to the latest release, through Homebrew when that's how you installed it.
- **Size cache:** sizes are reused for 10 minutes, so a second scan takes about a second instead of 30. Use `-f` or `r` in the picker to measure again.
- **Settings file:** `~/.config/maclean/config.zsh`.
- **Releases are automated:** pushing a tag publishes a GitHub release, and the Homebrew tap updates itself.
- **Demo GIF** in the README, recorded in demo mode with made-up sizes.

### Changed
- `scan --json` includes `version` and a `careful` flag for each target.
- The picker header shows when sizes came from the cache.

## 1.0.0 - 2026-11-27

First release.

- Interactive picker with grouped targets, size bars, a live selected total, dry-run mode, a review screen and help.
- `scan` (with `--json`), `list`, `clean`, `leftovers`, `history`, `version` and `help` commands.
- 23 built-in targets across Xcode, simulators, JavaScript, Android and Java, Python, Homebrew, Rust, Go, Docker, VS Code and system logs.
- Leftover detection for uninstalled apps. Leftovers only ever go to the Trash. A keep file stops a folder from being flagged.
- Targets that remove real data (`sim-erase`, `docker`, `trash`) are marked `!` and never picked by select-all.
- Your own targets in `~/.config/maclean/targets.zsh`.
- A history log of everything cleaned.
- Installer, Homebrew formula, man page and smoke tests.
