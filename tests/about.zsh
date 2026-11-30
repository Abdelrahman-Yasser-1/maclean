#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Public About output, link dispatch, clipboard and compatibility in a temporary HOME.
emulate -R zsh
setopt pipefail
root=${0:A:h:h}
fixture=$(mktemp -d -t maclean-about)
fixture=${fixture:A}
trap 'rm -rf "$fixture"' EXIT
export HOME=$fixture XDG_CONFIG_HOME=$fixture/config NO_COLOR=1
fail=0; checks=0
expect() { (( checks++ )); if ! eval "$2"; then print -u2 -- "FAIL: $1"; (( fail++ )); fi; }
text=$("$root/maclean" about)
expect 'About prints version and author' '[[ $text == *"maclean 1.2.1"* && $text == *"Made by Abdelrahman Yasser"* ]]'
expect 'About shows known contacts and hides Portfolio' '[[ $text == *abdelrahman.yasser.365@gmail.com* && $text == *+201019347297* && $text == *linkedin.com/in/abdelrahman-yasser-346491197* && $text != *TODO* && $text != *Portfolio* ]]'
# Version stands alone; the description wraps independently before a blank.
for columns in 50 80; do
  COLUMNS=$columns "$root/maclean" about > "$fixture/layout"
  python3 - "$fixture/layout" "$columns" <<'PYTEST'
from pathlib import Path
import sys
lines = Path(sys.argv[1]).read_text().splitlines()
assert lines[0] == 'maclean 1.2.1', lines[0]
blank = lines.index('')
assert ' '.join(lines[1:blank]) == ('Reclaim disk space on macOS: developer caches, '
    'simulators, node_modules, app leftovers and code signing checks.')
assert all(len(line) <= int(sys.argv[2]) for line in lines[1:blank])
PYTEST
  layout_code=$?
  expect "CLI description wraps at $columns columns" '(( layout_code == 0 ))'
done
"$root/maclean" about --json > "$fixture/about.json"
python3 - "$fixture/about.json" <<'PY'
import json, sys
x = json.load(open(sys.argv[1]))
assert x['schema'] == 1 and x['version'] == '1.2.1'
assert x['author'] == 'Abdelrahman Yasser'
entries = {e['label']: e for e in x['entries']}
assert entries['Source code']['url'] == 'https://github.com/Abdelrahman-Yasser-1/maclean'
assert entries['Docs']['url'] == 'https://github.com/Abdelrahman-Yasser-1/maclean/tree/main/docs'
assert entries['Report an issue']['url'] == 'https://github.com/Abdelrahman-Yasser-1/maclean/issues'
assert entries['Changelog']['url'] == 'https://github.com/Abdelrahman-Yasser-1/maclean/releases'
assert entries['GitHub']['url'] == 'https://github.com/Abdelrahman-Yasser-1'
assert entries['License']['text'] == 'MIT'
assert entries['Email']['text'] == 'abdelrahman.yasser.365@gmail.com'
assert entries['Email']['url'] == 'mailto:abdelrahman.yasser.365@gmail.com'
assert entries['Phone']['text'] == '+201019347297'
assert entries['Phone']['url'] == 'tel:+201019347297'
assert entries['LinkedIn']['url'] == 'https://www.linkedin.com/in/abdelrahman-yasser-346491197/'
assert 'Portfolio' not in entries and 'TODO' not in str(x)
PY
json_code=$?
expect 'About JSON schema and values' '(( json_code == 0 ))'
mkdir -p "$fixture/Projects/app/node_modules" "$fixture/bin"
cat > "$fixture/bin/ps" <<'SH'
#!/bin/sh
printf '%s %s S\n' 1 "$(id -u)"
SH
cat > "$fixture/bin/lsof" <<'SH'
#!/bin/sh
printf 'p1\000\nfcwd\000n/\000\n'
SH
chmod +x "$fixture/bin/ps" "$fixture/bin/lsof"
print '{"name":"about-fixture"}' > "$fixture/Projects/app/package.json"
print '{}' > "$fixture/Projects/app/package-lock.json"
for flags in '' '--json'; do
  PATH=$fixture/bin:$PATH "$root/maclean" projects scan --root "$fixture/Projects" ${=flags} > "$fixture/legacy" 2> "$fixture/legacy.err"
  legacy=$?
  PATH=$fixture/bin:$PATH "$root/maclean" node-modules scan --root "$fixture/Projects" ${=flags} > "$fixture/alias" 2> "$fixture/alias.err"
  alias_code=$?
  expect "alias matches projects scan $flags" '(( legacy == 0 && alias_code == 0 )) && cmp -s "$fixture/legacy" "$fixture/alias" && cmp -s "$fixture/legacy.err" "$fixture/alias.err"'
done
# Exercise UI behavior directly when a sandbox cannot grant terminal ioctls.
source <(sed '/^# ---* main --/,$d' "$root/maclean")
cat > "$fixture/open" <<'SH'
#!/bin/zsh
print -rl -- "$@" >> "$HOME/opened"
SH
cat > "$fixture/pbcopy" <<'SH'
#!/bin/zsh
cat > "$HOME/copied"
SH
chmod +x "$fixture/open" "$fixture/pbcopy"
MACLEAN_OPEN=$fixture/open MACLEAN_PBCOPY=$fixture/pbcopy DEMO=0
about_entries; ABOUT_CUR=1
about_open
expect 'Source code dispatches exact URL' '[[ $(<"$fixture/opened") == https://github.com/Abdelrahman-Yasser-1/maclean && $MSG == "Opened github.com/Abdelrahman-Yasser-1/maclean in your browser." ]]'
for i in 1 2 3 4 5 6 7; do KEY=down; about_key; done
expect 'link navigation skips License and Installed at' '[[ ${ABOUT_LABEL[ABOUT_CUR]} == GitHub ]]'
KEY=c; about_key
expect 'copy dispatches focused display value' '[[ $(<"$fixture/copied") == github.com/Abdelrahman-Yasser-1 && $MSG == Copied. ]]'
KEY=enter; about_key
expect 'GitHub dispatches profile URL' '[[ $(tail -n 1 "$fixture/opened") == https://github.com/Abdelrahman-Yasser-1 ]]'
DEMO=1; rm "$fixture/opened"; about_open
expect 'demo never launches open' '[[ ! -e $fixture/opened && $MSG == "Demo mode: would open https://github.com/Abdelrahman-Yasser-1" ]]'
DEMO=0
# The real contact rows use the shared action wrapper and clipboard.
ABOUT_CUR=7; about_open
expect 'email dispatch and status' '[[ $(tail -n 1 "$fixture/opened") == mailto:abdelrahman.yasser.365@gmail.com && $MSG == "Opened a new email to abdelrahman.yasser.365@gmail.com" ]]'
KEY=c; about_key
expect 'copy email' '[[ $(<"$fixture/copied") == abdelrahman.yasser.365@gmail.com ]]'
ABOUT_CUR=8; about_open
expect 'phone dispatch and status' '[[ $(tail -n 1 "$fixture/opened") == tel:+201019347297 && $MSG == "Calling +201019347297 with FaceTime (or the default phone app)." ]]'
KEY=c; about_key
expect 'copy phone' '[[ $(<"$fixture/copied") == +201019347297 ]]'
ABOUT_CUR=9; about_open
expect 'LinkedIn dispatch' '[[ $(tail -n 1 "$fixture/opened") == https://www.linkedin.com/in/abdelrahman-yasser-346491197/ ]]'
MACLEAN_OPEN=/usr/bin/false; about_open
expect 'failed opening reports failure' '[[ $MSG == "Couldn"*"open"* ]]'
commands[maclean]=/opt/homebrew/bin/maclean
about_entries
expect 'Homebrew installation label' '[[ ${ABOUT_TEXT[6]} == "/opt/homebrew/bin/maclean (Homebrew)" ]]'
commands[maclean]=/tmp/maclean
about_entries
expect 'standalone installation label' '[[ ${ABOUT_TEXT[6]} == /tmp/maclean ]]'
SCREEN=5; KEY=tab; tui_key
expect 'tab includes About' '(( SCREEN == 6 ))'
KEY=tab; tui_key
expect 'tab wraps to Overview' '(( SCREEN == 1 ))'
KEY=backtab; tui_key
expect 'shift-tab wraps to About' '(( SCREEN == 6 ))'
# Rendering and short-height scrolling use the normal frame and mouse hitboxes.
screen_size() { W=${width:-80}; H=${height:-30}; }
paint() { frame=("$@"); }
UI_ASCII=1 UI_MOUSE=1 ABOUT_CUR=1 ABOUT_OFF=0 ABOUT_FOLLOW=1
for width in 150 100 80 60 45; do
  MSG=; about_render
  expect "About content at $width columns" '[[ ${(F)frame} == *"maclean 1.2.1"* && ${(F)frame} == *"Source code"* && ${(F)frame} != *TODO* ]]'
  expect "About hints at $width columns" '[[ ${frame[-1]} == *"enter Open"*"c Copy"*"? Keys"*"q Quit"* ]]'
  expect "About links clickable at $width columns" '[[ ${(F)UI_MOUSE_HITS} == *" about:1"* ]]'
done
for width in 62 64 66 70 78; do
  about_render
  if (( width >= 65 )); then
    expect "full tab row includes complete About at $width columns" '[[ ${frame[1]} == *"About"* && ${frame[1]} == *"Certificates"* ]]'
  else
    expect "short tab row includes complete About at $width columns" '[[ ${frame[1]} == *"6 About"* ]]'
  fi
done
height=10; width=45; KEY=G; about_key; about_render
expect 'short About scrolls to last link' '[[ ${(F)frame} == *GitHub* ]]'
KEY=g; about_key; about_render
expect 'short About scrolls back to source' '[[ ${(F)frame} == *"Source code"* ]]'
print "$((checks-fail)) About CLI checks passed; $fail failed"
(( fail == 0 ))
