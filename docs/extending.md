# Adding your own targets

`maclean` loads `~/.config/maclean/targets.zsh` after its built-in targets. Each line there that calls `target` adds one cleanup target, which then shows up in `maclean list`, `maclean scan`, `maclean clean` and the picker.

## Format

```zsh
target GROUP ID LABEL PATHS COMMAND [TOOL] [NOTE] [SIZE_COMMAND]
```

| Field | Meaning |
|---|---|
| `GROUP` | Section heading in the picker. Use an existing group (`Xcode`, `JavaScript`, `Python`…) or a new one. |
| `ID` | Short name used with `maclean clean`. It must be unique. |
| `LABEL` | What people see in the list. |
| `PATHS` | The folders to measure, separated by `\|`. Use `""` if the size can't be measured. |
| `COMMAND` | What cleaning runs. Write it in single quotes so it runs at clean time, not load time. |
| `TOOL` | Optional. A command that must be installed. If it's missing, the target is hidden. |
| `NOTE` | Optional. A short hint shown in grey next to the size. |
| `SIZE_COMMAND` | Optional. A command that prints a size in KB, for when measuring folders isn't accurate. |

`$HOME`, `$L` (`~/Library`) and `$DEV` (`~/Library/Developer`) are available.

## Examples

```zsh
# ~/.config/maclean/targets.zsh

# Flutter / Dart package cache
target "Flutter" pub "Dart pub cache" "$HOME/.pub-cache" \
  'flutter pub cache clean -f' flutter "packages download again"

# Maven repository
target "Android & Java" maven "Maven repository" "$HOME/.m2/repository" \
  'rm -rf "$HOME/.m2/repository"' "" "dependencies download again"

# Old screen recordings on the Desktop (more than 30 days)
target "Personal" old-recordings "Screen recordings > 30 days" "" \
  'find "$HOME/Desktop" -name "Screen Recording*.mov" -mtime +30 -delete' "" "" \
  'find "$HOME/Desktop" -name "Screen Recording*.mov" -mtime +30 -exec stat -f %b {} + | awk "{s+=\$1} END{print int(s/2)}"'
```

To make a target that removes real data, not just a cache, add its ID to the `CAREFUL` list near the top of the `maclean` script. Then `a` won't select it and it's shown with a `!`.

## Sharing a target

If a target would help other people, open a pull request that adds it to `define_targets` in the `maclean` script. Add it to [targets.md](targets.md) too, and add a line to `tests/smoke.sh` if you can.
