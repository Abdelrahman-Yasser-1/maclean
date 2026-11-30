# Configuration

Use **5 Settings** in the app or `maclean config` to change common settings. Changes save immediately and apply to the current app, future runs, and CLI commands. Number rows have an inline editor; left/right steps through presets. Folder rows open a browsable tree with **a**, retain a typed path option with **t**, and remove entries with **d**. Number editors show presets and the allowed range. Press **x** to reset the selected setting, or **e** to open the saved file in your Mac text editor. External edits reload automatically while the app runs.

```sh
maclean config                      # values, defaults, sources, descriptions
maclean config list --json
maclean config get age_days
maclean config set age_days 14
maclean config add scan_root ~/Work
maclean config remove scan_root ~/Projects
maclean config add protected_path ~/Work/production
maclean config reset age_days        # remove the saved override
maclean config reset --all           # asks y/N; -y skips the question
maclean config path
maclean config edit                 # open -t (normally TextEdit)
maclean config edit --terminal      # VISUAL, EDITOR, or nano
```

| Setting | Default | Meaning / allowed values |
|---|---|---|
| `dry_run` | `off` | Show what would happen without cleaning; `on` / `off` |
| `age_days` | `30` | Age for “not used” targets; 1–3650 days |
| `cache_minutes` | `10` | Remember sizes for 0–1440 minutes; 0 measures every time |
| `min_leftover_mb` | `1` | Minimum leftover size; 0–102400 MB |
| `cert_warn_days` | `30` | Signing expiry warning; 1–365 days |
| `schedule_profile` | `light` | Any built-in or custom profile name |
| `scan_root` | `~/Projects` | List of scan folders under your home or `/Volumes`; keep at least one |
| `scan_depth` | `6` | Maximum project discovery depth; 1–20 |
| `project_inactive_days` | `60` | Recent evidence blocks dependency cleanup; 0–3650 days |
| `protected_path` | none | List of folders excluded from dependency cleanup |
| `grow_window` | `on` | Ask the terminal to enlarge small interactive windows to 100 × 30; never shrink; restore on quit only after observed growth |
| `mouse` | `on` | Mouse reporting; `on` / `off` |
| `mascot` | `on` | Terminal companion; `on` / `off` |
| `animation` | `full` | `full` animates; `reduced` / `off` keep static state expressions |
| `theme` | `auto` | Mascot palette: `auto`, `dark`, `light`; auto uses COLORFGBG 7/15 as light |
| `symbols` | `auto` | Automatic symbols or plain `ascii` |

Folders must exist when added. Folder values retain trailing spaces so unusual names round-trip without losing protection. A saved folder may remain configured while a volume is disconnected; discovery reports inaccessible locations. Missing folders can still be removed from the saved list. Schedule on/off retains its typed **y** confirmation. Default-profile schedules read the saved profile each time they run; schedules created with `-p NAME` keep that explicit profile. Demo mode changes only the screen and never saves settings.

## Folder browser and setup

The folder browser starts with your home expanded one level. Folders to scan also includes mounted volumes under `/Volumes`, excluding the boot volume alias; Protected folders shows only your home. Expand any depth with **→** or **Enter**, move with **↑/↓**, and collapse or go to the parent with **←**. **Space** saves a choice immediately. Click a row to focus, its expander to expand/collapse, or its checkbox to choose. **Esc** returns to the list and refreshes node_modules discovery when settings changed.

Children load on expansion, sorted without regard to case; **.** toggles hidden folders. At most 500 children per folder appear, followed by an overflow count. **/** filters the names of loaded rows, including loaded descendants of collapsed folders; use **t** in the list to enter a path beyond the limit. Notes show coverage, direct child folders with `package.json`, unreadable folders, and links. Links never expand; choosing one saves its real path. A chosen ancestor blocks redundant choices, and choosing a parent asks before replacing the choices inside it. Scan roots remain limited to your home and `/Volumes` and cannot become empty.

**Cleanup profile** opens a picker showing built-in and custom profiles, descriptions and wrapped target IDs. Left/right still cycles profiles. **Automatic cleanup** offers Off, daily at 11:00, Monday at 11:00, or the first of each month at 11:00, with the chosen profile below. Any LaunchAgent change requires a typed **y**; a mouse click cannot confirm it.

Run `maclean setup` to choose scan folders, optional weekly cleanup with the light profile, and mouse preferences. Setup also appears on the first interactive start when neither `settings.zsh` nor `config.zsh` exists. It preselects existing common folders (`Projects`, `Developer`, `Code`, `code`, `src`, `work`, `Work`, `Documents/GitHub`, `repos`) containing a manifest or node_modules within three levels. Off and mouse On are the defaults. **n** advances from folders; **Enter** chooses the later options. **Esc** skips the remaining steps. Finishing or skipping saves the hidden boolean `setup_done = on`; it is parsed as data but omitted from Settings and `config list`, including JSON. Demo mode never runs setup or saves; `maclean pick` bypasses automatic setup.

## Files and precedence

Files live in `~/.config/maclean/`, or `$XDG_CONFIG_HOME/maclean/`. Every file is optional.

| File | Purpose |
|---|---|
| `settings.zsh` | Saved common settings, parsed as data, never executed |
| `config.zsh` | Advanced zsh configuration and custom profiles; requires an app restart |
| `targets.zsh` | Your own cleanup targets |
| `keep` | Folder names never flagged as leftovers, one per line |
| `history.log` | Cleanup history written by maclean |
| `schedule.log` | Scheduled run output written by maclean |

Precedence, from lowest to highest: built-in defaults → `config.zsh` → `settings.zsh` → command-line options such as `-o` and `-n`. The `source` field in `config list` is `default`, `config.zsh`, `settings.zsh`, or `option`. Reset removes the override in `settings.zsh`, revealing the value from `config.zsh` or the built-in default. When both files configure a value, `config set` explains that the saved value wins.

## settings.zsh

maclean writes this file atomically with mode 600, creating its configuration directory with mode 700 if needed. Unrelated lines and comments retain their order and content.

```text
# maclean settings. Changed with the Settings tab or `maclean config`.
# You can edit this file, but keep one "name = value" per line.
age_days = 14
cache_minutes = 30
scan_root = ~/Projects
scan_root = ~/Work
```

Spaces around `=` are optional. Blank lines and lines starting with `#` are ignored. Values are literal data: shell expressions, variables, quotes, and commands are never evaluated. `~` and `~/…` expand to your home. Unknown names and invalid values are ignored with a line-numbered warning on CLI runs.

One or more list lines replace the entire list from `config.zsh` or defaults. `protected_path =` explicitly clears that list. An empty `scan_root` is refused: keep at least one folder to scan. Use `add` / `remove`, rather than `set`, for lists.

## config.zsh (advanced)

This optional file is sourced as zsh on startup. Existing variable-based configuration continues to work; saved common settings take precedence.

```zsh
# ~/.config/maclean/config.zsh
profile morning derived-old npm yarn logs
PROFILE_DESC[morning]="what I clean before standup"
CAREFUL+=(my-big-folder)
# Legacy values remain supported (seconds and KB, unlike the common settings):
CACHE_TTL=1800
MIN_LEFTOVER_KB=10240
```

Run `maclean profiles` to see profiles and `maclean list` for target IDs. A profile can include `@safe`, meaning every target that only removes caches. The built-in `all-safe` profile uses `@safe`.

## keep

Stop a folder from being flagged as a leftover:

```sh
echo PAB >> ~/.config/maclean/keep
```

Names are compared without regard to case. Lines starting with `#` are ignored.

## targets.zsh

See [extending.md](extending.md).

## Environment variables

| Variable | Effect |
|---|---|
| `NO_COLOR=1` | Plain output, same as `--no-color` |
| `UI_ICONS=ascii` | Force ASCII glyphs, same as `--ascii`; overrides saved `symbols` |
| `ANDROID_HOME` or `ANDROID_SDK_ROOT` | Where the Android SDK is (default `~/Library/Android/sdk`) |
| `XDG_CONFIG_HOME` | Moves `~/.config` |
| `XDG_CACHE_HOME` | Moves the size cache (default `~/Library/Caches/maclean`) |
| `MACLEAN_NO_RESIZE=1` | Never send window resize requests or restoration sequences, regardless of `grow_window`. |
| `MACLEAN_DEMO=1` | Made-up sizes and leftovers, used to record the README GIF. Nothing is cleaned. |

## Mascot controls

`--no-mascot` and `MACLEAN_NO_MASCOT=1` override saved settings for one run. `--no-animation` and `MACLEAN_NO_ANIMATION=1` keep expressions static. Set `mascot = off` or `animation = reduced` in settings.zsh, or use the Display rows in Settings. `theme = light` selects the light ink palette without changing your terminal background.

The companion is automatically hidden for noninteractive commands, non-TTY output, any set `CI` variable, `--json`, and `TERM=dumb`. CLI reports and scheduled cleanup stay unchanged. `NO_COLOR` (even empty) and `--no-color` use monochrome half-blocks. `symbols = ascii`, `UI_ICONS=ascii`, and `--ascii` use the approved ASCII fallback. Colors otherwise follow COLORTERM and terminfo: truecolor, 256, or ANSI 16 colors.

Compact corner art is hidden if the first five body rows need its space. Review reserves five rows for its waiting expression when height allows. Typed prompts suspend the mascot; the review y gate and exact typed DELETE approval are unchanged.
