#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Real CLI, isolated home: no UI or cleanup touches the user's files.
emulate -R zsh
setopt errexit pipe_fail
ROOT=${0:A:h:h}
TMPD=$(mktemp -d -t maclean-config-test)
TMPD=${TMPD:A}
trap 'rm -rf -- "$TMPD"' EXIT
export HOME=$TMPD/home NO_COLOR=1 LC_ALL=en_US.UTF-8
unset XDG_CONFIG_HOME XDG_CACHE_HOME MACLEAN_DEMO
mkdir -p "$HOME/Projects" "$HOME/Work" "$HOME/.config/maclean" "$TMPD/bin"
BIN=$ROOT/maclean
CFG=$HOME/.config/maclean
fail() { print -u2 -- "FAIL: $*"; exit 1; }
expect() { local want=$1; shift; local got=$("$@"); [[ $got == $want ]] || fail "expected '$want', got '$got'"; }
reject() { local want=$1; shift; local out code=0; out=$("$@" 2>&1) || code=$?; [[ $code == 1 && $out == *$want* ]] || fail "expected rejection ($want), got $code: $out"; }
expect off "$BIN" config get setup_done
"$BIN" config set setup_done on >/dev/null
expect on "$BIN" config get setup_done
[[ $("$BIN" config list) != *setup_done* ]] || fail 'setup marker is visible'
[[ $("$BIN" config list --json) != *setup_done* ]] || fail 'setup marker is visible in JSON'
expect on "$BIN" config get grow_window
expect 'Saved: grow_window = off' "$BIN" config set grow_window off
expect off "$BIN" config get grow_window
"$BIN" config reset grow_window >/dev/null
expect on "$BIN" config get grow_window
expect 30 "$BIN" config get age_days
expect 'Saved: age_days = 14' "$BIN" config set age_days 14
expect 14 "$BIN" config get age_days
reject 'whole number from 1 to 3650' "$BIN" config set age_days 0
reject 'whole number' "$BIN" config set age_days '1+2'
reject 'valid settings' "$BIN" config get missing
reject 'add/remove' "$BIN" config set scan_root "$HOME/Work"
"$BIN" config add scan_root "$HOME/Work"
expect "$HOME/Projects
$HOME/Work" "$BIN" config get scan_root
"$BIN" config remove scan_root "$HOME/Projects"
reject 'Keep at least one folder to scan' "$BIN" config remove scan_root "$HOME/Work"
"$BIN" config add protected_path "$HOME/Work"
"$BIN" config remove protected_path "$HOME/Work"
[[ $(<$CFG/settings.zsh) == *'protected_path ='* ]] || fail 'empty list marker'
expect '' "$BIN" config get protected_path
reject 'existing directory' "$BIN" config add protected_path "$HOME/missing"
reject 'under' "$BIN" config add scan_root /tmp
print 'AGE_DAYS=60' > "$CFG/config.zsh"
expect 14 "$BIN" config get age_days
"$BIN" config list --json > "$TMPD/list.json"
python3 -I - "$TMPD/list.json" <<'PY'
import json, sys
x=json.load(open(sys.argv[1])); assert x['schema']==1
rows={r['name']:r for r in x['settings']}; assert len(rows)==16
assert rows['mascot']['value']=='on'
assert rows['animation']['value']=='full'
assert rows['theme']['value']=='auto'
assert rows['age_days']['value']==14 and rows['age_days']['source']=='settings.zsh'
assert rows['age_days']['default']==30
PY
"$BIN" -o 7 config list --json > "$TMPD/option.json"
python3 -I - "$TMPD/option.json" <<'PY'
import json,sys
r=next(r for r in json.load(open(sys.argv[1]))['settings'] if r['name']=='age_days')
assert r['value']==7 and r['source']=='option'
PY
MACLEAN_DEMO=1 "$BIN" scan --json > "$TMPD/scan.json"
python3 -I - "$TMPD/scan.json" <<'PY'
import json,sys
x=json.load(open(sys.argv[1])); assert any('not used in 14 days' in r['label'] for r in x['targets'])
PY
"$BIN" config reset age_days
expect 60 "$BIN" config get age_days
"$BIN" config list --json > "$TMPD/from-config.json"
python3 -I - "$TMPD/from-config.json" <<'PYCODE'
import json,sys
r=next(r for r in json.load(open(sys.argv[1]))['settings'] if r['name']=='age_days')
assert r['value']==60 and r['source']=='config.zsh'
PYCODE
out=$("$BIN" config set age_days 90)
[[ $out == *'Note: config.zsh also sets AGE_DAYS; this saved value wins.'* ]] || fail note
cat >> "$CFG/settings.zsh" <<'DATA'
# preserve this exact comment
foo = unchanged
cache_minutes = $(touch ~/executed)
DATA
"$BIN" config set mouse off > "$TMPD/out" 2> "$TMPD/err"
[[ $(<$TMPD/err) == *'unknown setting "foo" (ignored)'* ]] || fail warning
[[ ! -e $HOME/executed ]] || fail 'settings executed as shell'
[[ $(<$CFG/settings.zsh) == *$'# preserve this exact comment\nfoo = unchanged\ncache_minutes = $(touch ~/executed)'* ]] || fail preservation
[[ $(stat -f %Lp "$CFG/settings.zsh") == 600 ]] || fail permissions
[[ -z $(find "$CFG" -name '*.tmp.*') ]] || fail 'orphan temp files'
cat > "$TMPD/bin/open" <<'SH'
#!/bin/sh
printf '%s\n' "$@" > "$HOME/open-args"
SH
chmod +x "$TMPD/bin/open"
export MACLEAN_OPEN=$TMPD/bin/open EDITOR=/does/not/exist VISUAL=/does/not/exist
"$BIN" config edit
expect "-t
$CFG/settings.zsh" cat "$HOME/open-args"
"$BIN" config path > "$TMPD/paths"
[[ $(<$TMPD/paths) == *$CFG/settings.zsh*$CFG/config.zsh* ]] || fail paths
"$BIN" config > "$TMPD/list"
[[ $(<$TMPD/list) == *age_days* ]] || fail list
"$BIN" config reset --all <<< n
expect 90 "$BIN" config get age_days
"$BIN" -y config reset --all
expect 60 "$BIN" config get age_days
print 'config CLI: passed'
print '# boundary fixtures' > "$CFG/settings.zsh"
# Boundaries and units for every scalar; malformed data cannot execute zsh.
for spec in 'dry_run:on:off' 'age_days:1:3650' 'cache_minutes:0:1440' 'min_leftover_mb:0:102400' 'cert_warn_days:1:365' 'scan_depth:1:20' 'project_inactive_days:0:3650' 'mouse:on:off' 'mascot:on:off' 'animation:full:reduced' 'theme:auto:light' 'symbols:auto:ascii' 'schedule_profile:ios:light'; do
  parts=("${(@s.:.)spec}")
  "$BIN" config set "$parts[1]" "$parts[2]" >/dev/null
  expect "$parts[2]" "$BIN" config get "$parts[1]"
  "$BIN" config set "$parts[1]" "$parts[3]" >/dev/null
  expect "$parts[3]" "$BIN" config get "$parts[1]"
done
for spec in 'age_days:3651' 'cache_minutes:1441' 'min_leftover_mb:102401' 'cert_warn_days:366' 'scan_depth:21' 'project_inactive_days:3651'; do
  parts=("${(@s.:.)spec}")
  reject 'whole number' "$BIN" config set "$parts[1]" "$parts[2]"
done
reject 'on or off' "$BIN" config set mouse maybe
reject 'full, reduced or off' "$BIN" config set animation fast
reject 'auto, dark or light' "$BIN" config set theme bright
reject 'auto or ascii' "$BIN" config set symbols emoji
reject 'one of' "$BIN" config set schedule_profile absent
# A removed directory can still be removed from a managed list.
"$BIN" config add scan_root "$HOME/Work" >/dev/null
rmdir "$HOME/Work"
"$BIN" config remove scan_root "$HOME/Work" >/dev/null
# Raw bytes belonging to unrelated settings, including a missing final newline.
printf '# leading\nage_days = 12\n# trailing without newline' > "$CFG/settings.zsh"
"$BIN" config set age_days 13 >/dev/null
expect '# leading
age_days = 13
# trailing without newline' cat "$CFG/settings.zsh"
[[ $(tail -c 1 "$CFG/settings.zsh") == e ]] || fail 'trailing bytes changed'
# --terminal invokes the explicitly chosen editor without open -t.
export VISUAL=$TMPD/bin/open
"$BIN" config edit --terminal
expect "$CFG/settings.zsh" cat "$HOME/open-args"
XDG_CONFIG_HOME=$TMPD/private-config "$BIN" config set age_days 12 >/dev/null
[[ $(stat -f %Lp "$TMPD/private-config/maclean") == 700 ]] || fail 'private directory mode'
[[ $(stat -f %Lp "$TMPD/private-config/maclean/settings.zsh") == 600 ]] || fail 'private file mode'
print 'config boundaries: passed' 
# An unreadable/non-file settings path must never be replaced or report success.
print 'age_days = 15' > "$CFG/settings.zsh"
chmod 000 "$CFG/settings.zsh"
reject 'Could not save' "$BIN" config set cache_minutes 12
chmod 600 "$CFG/settings.zsh"
expect 'age_days = 15' cat "$CFG/settings.zsh"
rm "$CFG/settings.zsh"
mkdir "$CFG/settings.zsh"
reject 'Could not save' "$BIN" config set cache_minutes 12
[[ -z $(ls -A "$CFG/settings.zsh") ]] || fail 'wrote into directory'
rmdir "$CFG/settings.zsh"
# Comments are not assignments and cannot supply a value's provenance.
print '# Previous setting: AGE_DAYS=99' > "$CFG/config.zsh"
"$BIN" config list --json > "$TMPD/comment.json"
python3 -I - "$TMPD/comment.json" <<'PY'
import json,sys
r=next(r for r in json.load(open(sys.argv[1]))['settings'] if r['name']=='age_days')
assert r['source']=='default'
PY
print 'config failure safety: passed'
reject 'whole number' "$BIN" config set age_days -1
"$BIN" -o 007 config list --json > "$TMPD/zeros.json"
python3 -I - "$TMPD/zeros.json" <<'PYCODE'
import json,sys
r=next(r for r in json.load(open(sys.argv[1]))['settings'] if r['name']=='age_days')
assert r['value']==7 and r['source']=='option'
PYCODE
mkdir "$HOME/Trailing "
"$BIN" config add protected_path "$HOME/Trailing " >/dev/null
expect "$HOME/Trailing " "$BIN" config get protected_path
"$BIN" config remove protected_path "$HOME/Trailing " >/dev/null
# Atomic read-modify-write also serializes simultaneous processes.
python3 -I - "$BIN" "$CFG/settings.zsh" "$HOME" <<'PYCODE'
import subprocess,sys,os
binary,file,home=sys.argv[1:]
for attempt in range(3):
    open(file,'w').write('# preserve\n'*15000)
    commands=[['set','age_days','13'], ['set','cache_minutes','17']]
    procs=[subprocess.Popen([binary,'config',*c],stdout=subprocess.PIPE,stderr=subprocess.PIPE) for c in commands]
    for p in procs:
        out,err=p.communicate(timeout=20); assert p.returncode==0,err
    text=open(file).read(); assert 'age_days = 13' in text and 'cache_minutes = 17' in text
os.mkdir(home+'/Work')
open(file,'w').write('protected_path =\n')
procs=[subprocess.Popen([binary,'config','add','protected_path',home+'/'+p],stdout=subprocess.PIPE,stderr=subprocess.PIPE) for p in ['Work','Projects']]
for p in procs:
    out,err=p.communicate(timeout=20); assert p.returncode==0,err
text=open(file).read(); assert 'protected_path = ~/Work' in text and 'protected_path = ~/Projects' in text
PYCODE
print 'config concurrency: passed'

# Default-profile schedules follow saved changes; explicitly pinned profiles stay pinned.
export MACLEAN_NO_LAUNCHCTL=1
"$BIN" config set schedule_profile light >/dev/null
"$BIN" schedule weekly >/dev/null
"$BIN" config set schedule_profile ios >/dev/null
PL=$HOME/Library/LaunchAgents/io.github.abdelrahman-yasser-1.maclean.plist
python3 -I - "$PL" <<'PY'
import plistlib,sys
args=plistlib.load(open(sys.argv[1],'rb'))['ProgramArguments']
assert '--scheduled-profile' in args or args[args.index('--profile')+1]=='ios'
PY
"$BIN" schedule weekly -p web >/dev/null
"$BIN" config set schedule_profile android >/dev/null
python3 -I - "$PL" <<'PY'
import plistlib,sys
args=plistlib.load(open(sys.argv[1],'rb'))['ProgramArguments']
assert '--scheduled-profile' not in args and args[args.index('--profile')+1]=='web'
PY
print 'config schedules: passed'

rm -f "$CFG/settings.zsh" "$CFG/config.zsh"
mkdir -p "$HOME/Projects" "$HOME/Work"
source <(sed '/^# ---* main --/,$d' "$BIN")
fail=0
expect() { if ! eval "$2"; then print -u2 -- "FAIL: $1"; (( fail++ )); fi; }
# Application measurement/discovery has independent suites; record refresh dispatch here.
target Xcode derived-old 'DerivedData, not used in 30 days' '' : '' '' 'print 1'
measure() { refreshed=$(( ${refreshed:-0} + 1 )); }
tui_busy() { :; }
tui_scan_projects() { :; }
cert_refresh() { checked=$(( ${checked:-0} + 1 )); }
SCREEN=5 SET_CUR=1 SET_OFF=0 SET_EDIT= SET_LIST= SET_REMOVE= SET_LIST_CUR=1
KEY=enter; tui_key
expect dry '(( DRY == 1 )) && [[ $(<$SETTINGS_FILE) == *"dry_run = on"* ]]'
KEY=j; tui_key; KEY=enter; tui_key
KEY=1; tui_key; KEY=4; tui_key; KEY=enter; tui_key
expect age '(( AGE_DAYS == 14 && refreshed == 1 )) && [[ -z $SET_EDIT ]]'
KEY=left; tui_key; expect previous '(( AGE_DAYS == 7 ))'
KEY=right; tui_key; expect next '(( AGE_DAYS == 14 ))'
KEY=enter; tui_key; KEY=0; tui_key; KEY=enter; tui_key
expect invalid '[[ $SET_EDIT == age_days && $MSG == *"whole number"* ]]'
KEY=esc; tui_key
SET_CUR=7 KEY=enter; tui_key
expect list '[[ $SET_LIST == scan_root ]]'
KEY=t; tui_key
folder=$HOME/Work
for KEY in ${(s::)folder}; do tui_key; done
KEY=enter; tui_key
expect add '(( $#PROJECT_SCAN_ROOTS == 2 ))'
SET_LIST_CUR=2 KEY=d; tui_key; KEY=y; tui_key
expect remove '(( $#PROJECT_SCAN_ROOTS == 1 ))'
SET_LIST_CUR=1 KEY=d; tui_key; KEY=y; tui_key
expect refuse '(( $#PROJECT_SCAN_ROOTS == 1 )) && [[ $MSG == *"Keep at least one"* ]]'
KEY=esc; tui_key; SET_CUR=2 KEY=x; tui_key
expect reset '(( AGE_DAYS == 30 )) && [[ $(<$SETTINGS_FILE) != *age_days* ]]'
SET_CUR=6 KEY=right; tui_key
expect profile '[[ $SCHEDULE_PROFILE != light ]]'
SET_CUR=11 KEY=right; tui_key
expect cert '(( CERT_WARN_DAYS == 60 && checked == 1 ))'
# External changes revert removed overrides to the raw baseline.
print 'age_days = 19' > "$SETTINGS_FILE"
settings_reload_if_changed > /dev/null
expect reload '(( AGE_DAYS == 19 )) && [[ $MSG == "Settings reloaded." ]]'
rm "$SETTINGS_FILE"
settings_reload_if_changed > /dev/null
expect removal '(( AGE_DAYS == 30 ))'
DEMO=1 SET_CUR=1 KEY=enter; tui_key
expect demo '[[ ! -f $SETTINGS_FILE && $MSG == "Demo mode: not saved." ]]'
print "settings function fixtures: $fail failures"
(( fail == 0 ))

# Highest precedence remains in force after UI saves, resets, and reloads.
DRY_OPT=1 AGE_OPT=7 DEMO=0
settings_options
settings_reset dry_run
expect option_dry '(( DRY == 1 )) && [[ ${SET_SOURCE[dry_run]} == option ]]'
settings_ui_save age_days 50
expect option_age '(( AGE_DAYS == 7 )) && [[ ${SET_SOURCE[age_days]} == option ]]'
DRY_OPT=0 AGE_OPT= DRY=1
settings_value dry_run; SET_LOADED[dry_run]=off
print 'mouse = off' > "$SETTINGS_FILE"
settings_reload_if_changed > /dev/null
expect transient_dry '(( DRY == 1 ))'
# Same-size rapid in-place edits have different nanosecond stamps.
print 'age_days = 18' > "$SETTINGS_FILE"
settings_reload_if_changed > /dev/null
print 'age_days = 19' > "$SETTINGS_FILE"
settings_reload_if_changed > /dev/null
expect rapid_reload '(( AGE_DAYS == 19 ))'
(( fail == 0 )) || exit 1
print 'runtime settings regressions: passed'
# Display the current profile for schedules that resolve it at run time.
ARGS=(weekly); PROFILE_OPT=; SCHEDULE_PROFILE=light
cmd_schedule > /dev/null
SCHEDULE_PROFILE=ios
launchctl() { return 0; }
schedule_state '|'
expect schedule_caption '[[ $REPLY == *"ios profile"* ]]'
(( fail == 0 )) || exit 1
