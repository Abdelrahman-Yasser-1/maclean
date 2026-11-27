# Changelog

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
