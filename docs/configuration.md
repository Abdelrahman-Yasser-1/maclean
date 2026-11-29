# Configuration

All settings live in `~/.config/maclean/`, or in `$XDG_CONFIG_HOME/maclean/` if you set that. Every file is optional.

| File | Purpose |
|---|---|
| `config.zsh` | Settings and your own profiles |
| `targets.zsh` | Your own cleanup targets |
| `keep` | Folder names that are never flagged as leftovers, one per line |
| `history.log` | Everything `maclean` cleaned (written by `maclean`) |
| `schedule.log` | Output of scheduled runs (written by `maclean`) |

## config.zsh

It's a zsh file that `maclean` loads on start. Options on the command line override it.

```zsh
# ~/.config/maclean/config.zsh

PROJECT_SCAN_ROOTS=("$HOME/Projects" "$HOME/Work")
PROJECT_SCAN_MAX_DEPTH=6     # Maximum project discovery depth
PROJECT_INACTIVE_DAYS=60    # Recent evidence blocks dependency cleanup
PROJECT_PROTECTED_PATHS=("$HOME/Projects/production")
UI_MOUSE=1               # Mouse reporting in interactive mode (0 disables it)
UI_ICONS=ascii           # ASCII interface glyphs (default auto, uses locale)
AGE_DAYS=14              # "not used in N days" targets (default 30)
CACHE_TTL=1800           # reuse measured sizes for 30 minutes (default 600 seconds)
MIN_LEFTOVER_KB=10240    # only show leftovers over 10 MB (default 1 MB)
SCHEDULE_PROFILE=ios     # profile that `maclean schedule` cleans (default light)
CERT_WARN_DAYS=14        # `maclean certs` warns this many days before expiry (default 30)

# Your own profiles: profile NAME target-id target-id ...
profile morning derived-old npm yarn logs
PROFILE_DESC[morning]="what I clean before standup"

# Add a target to the "careful" list: it's marked ! and never picked by `a`
CAREFUL+=(my-big-folder)
```

Run `maclean profiles` to see every profile, and `maclean list` for every target ID.

A profile can include the special entry `@safe`, which means every target that only removes caches. The built-in `all-safe` profile is just `profile all-safe @safe`.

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
| `ANDROID_HOME` or `ANDROID_SDK_ROOT` | Where the Android SDK is (default `~/Library/Android/sdk`) |
| `XDG_CONFIG_HOME` | Moves `~/.config` |
| `XDG_CACHE_HOME` | Moves the size cache (default `~/Library/Caches/maclean`) |
| `MACLEAN_DEMO=1` | Made-up sizes and leftovers, used to record the README GIF. Nothing is cleaned. |
