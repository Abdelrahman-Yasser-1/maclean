# Adding your own targets

`maclean` loads `~/.config/maclean/targets.zsh` after its built-in targets. Each `target` call there adds one cleanup target, which then shows up in `maclean list`, `maclean scan`, `maclean clean`, profiles and the app's Clean up list.

## Format

```zsh
target GROUP ID LABEL PATHS COMMAND [TOOL] [NOTE] [SIZE_COMMAND]
```

| Field | Meaning |
|---|---|
| `GROUP` | Group heading in Clean up. Use an existing group (`Xcode`, `JavaScript`, `Python`…) or a new one. |
| `ID` | Short name used with `maclean clean`. It must be unique. |
| `LABEL` | What people see in the list. |
| `PATHS` | The folders to measure, separated by `\|`. Use `""` if you give a `SIZE_COMMAND` or the size can't be measured. |
| `COMMAND` | What cleaning runs. Write it in single quotes so it runs at clean time, not load time. |
| `TOOL` | Optional. A command that must be installed. If it's missing, the target is hidden. |
| `NOTE` | Optional. A short hint shown in grey next to the size. |
| `SIZE_COMMAND` | Optional. A command that prints a size in KB, for when measuring folders isn't accurate. |

These are available inside commands:

| Name | Meaning |
|---|---|
| `$HOME`, `$L`, `$DEV`, `$SDK` | Your home, `~/Library`, `~/Library/Developer`, and the Android SDK folder |
| `$AGE_DAYS` | The "not used in N days" setting |
| `kb_paths PATH...` | Prints the total size of the paths in KB |
| `older_than_age PATH...` | True when the newest of the paths is older than `$AGE_DAYS` |
| `old_versions DIR` | Prints every version folder in `DIR` except the newest |

## Examples

```zsh
# ~/.config/maclean/targets.zsh

# Flutter / Dart package cache
target "Flutter" pub "Dart pub cache" "$HOME/.pub-cache" \
  'flutter pub cache clean -f' flutter "packages download again"

# Maven repository
target "Android & Java" maven "Maven repository" "$HOME/.m2/repository" \
  'rm -rf "$HOME/.m2/repository"' "" "dependencies download again"

# Old Flutter SDK versions kept by fvm, except the newest
target "Flutter" fvm-old "Old Flutter versions (fvm)" "" \
  'rm -rf ${(f)"$(old_versions "$HOME/fvm/versions")"}' fvm "keeps the newest" \
  'kb_paths ${(f)"$(old_versions "$HOME/fvm/versions")"}'

# Screen recordings on the Desktop older than AGE_DAYS
target "Personal" old-recordings "Old screen recordings" "" \
  'find "$HOME/Desktop" -name "Screen Recording*.mov" -mtime +$AGE_DAYS -delete' "" "" \
  'find "$HOME/Desktop" -name "Screen Recording*.mov" -mtime +$AGE_DAYS -exec stat -f %b {} + | awk "{s+=\$1} END{print int(s/2)}"'
```

If a target removes real data, not just a cache, mark it careful in `config.zsh` with `CAREFUL+=(my-id)`. It's then shown with a `!`, and `a`, `all-safe` and schedules never pick it.

You can use your targets in profiles too:

```zsh
# ~/.config/maclean/config.zsh
profile flutter pub fvm-old
```

## Sharing a target

If a target would help other people, open a pull request. See [CONTRIBUTING.md](../CONTRIBUTING.md).
