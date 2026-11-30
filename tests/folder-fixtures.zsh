#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Real browser/picker state and persistence, without needing a terminal ioctl.
emulate -R zsh
setopt pipe_fail
ROOT=${0:A:h:h}
TEST_HOME=$(mktemp -d -t maclean-folder-fixtures)
TEST_HOME=${TEST_HOME:A}
trap 'chmod -R u+rwX "$TEST_HOME"; rm -rf -- "$TEST_HOME"' EXIT
export HOME=$TEST_HOME NO_COLOR=1 LC_ALL=en_US.UTF-8 MACLEAN_NO_LAUNCHCTL=1
unset XDG_CONFIG_HOME XDG_CACHE_HOME MACLEAN_DEMO
mkdir -p "$HOME/A/B/C/D" "$HOME/.secret" "$HOME/Locked" "$HOME/Projects" "$HOME/Work" "$HOME/.config/maclean"
print '{}' > "$HOME/A/B/package.json"
ln -s "$HOME/A" "$HOME/Alias"
chmod 000 "$HOME/Locked"
source <(sed '/^# ---* main --/,$d' "$ROOT/maclean")
failures=0
check() { if ! eval "$2"; then print -u2 -r -- "FAIL: $1"; (( failures++ )); fi; }
typeset -a FB_ROOTS FB_ROWS FB_DEPTH FB_PARENTS PICK_VALUES PICK_LABELS
typeset -A FB_CHILDREN FB_LOADED FB_OPEN FB_CAN FB_NOTE FB_MORE FB_COUNT
SCREEN=5 SET_LIST=scan_root SET_EDIT= SET_REMOVE= SET_PICKER= SETUP_STEP= SET_CUR=1
settings_apply_effects() { refreshed=$(( ${refreshed:-0} + 1 )); }
folder_browser_open scan_root
check lazy '[[ -z ${FB_LOADED[$HOME/A]:-} && -n ${FB_CAN[$HOME/A]:-} ]]'
check hidden '(( ! ${FB_ROWS[(Ie)$HOME/.secret]} ))'
check link '[[ ${FB_NOTE[$HOME/Alias]} == link && ${FB_CAN[$HOME/Alias]} == 0 ]]'
# Literal apostrophe, kept outside eval quoting.
[[ ${FB_NOTE[$HOME/Locked]} == "can't open" ]] || { print 'FAIL: permissions'; (( failures++ )); }
for folder_path in "$HOME/A" "$HOME/A/B" "$HOME/A/B/C"; do
  FB_CUR=${FB_ROWS[(Ie)$folder_path]}; KEY=right; folder_browser_key; folder_browser_rows
done
check deep '(( ${FB_ROWS[(Ie)$HOME/A/B/C/D]} > 0 ))'
check module_count '(( ${FB_COUNT[$HOME/A]} == 1 ))'
FB_CUR=${FB_ROWS[(Ie)$HOME/A/B/C/D]}; KEY=left; folder_browser_key
check parent '[[ ${FB_ROWS[FB_CUR]} == $HOME/A/B/C ]]'
KEY=left; folder_browser_key
check collapse '[[ -z ${FB_OPEN[$HOME/A/B/C]:-} ]]'
folder_browser_choose "$HOME/A/B/C"
check saved '[[ $(<$SETTINGS_FILE) == *"scan_root = ~/A/B/C"* ]]'
folder_browser_choose "$HOME/A/B/C/D"
check covered '[[ $MSG == "~/A/B/C already covers this folder." ]]'
folder_browser_choose "$HOME/A"
check ask '[[ $FB_REPLACE == $HOME/A ]]'
KEY=y; folder_browser_key
check replace '[[ $(<$SETTINGS_FILE) == *"scan_root = ~/A"* && $(<$SETTINGS_FILE) != *"scan_root = ~/A/B/C"* ]]'
settings_save scan_root "$HOME/Projects" remove
folder_browser_choose "$HOME/A"
check last '[[ $MSG == "Keep at least one folder to scan" ]]'
KEY=.; folder_browser_key; folder_browser_rows
check show_hidden '(( ${FB_ROWS[(Ie)$HOME/.secret]} > 0 ))'
FB_CUR=${FB_ROWS[(Ie)$HOME/Alias]}; KEY=right; folder_browser_key
check no_link_expansion '[[ -z ${FB_OPEN[$HOME/Alias]:-} ]]'
folder_browser_close
check refresh '(( refreshed == 1 ))'
# Filtering visits loaded nested rows even below collapsed parents.
folder_browser_open scan_root
folder_browser_load "$HOME/A"; folder_browser_load "$HOME/A/B"
FB_QUERY=C; folder_browser_rows
check filter_loaded '(( ${FB_ROWS[(Ie)$HOME/A/B/C]} > 0 ))'
# More than 500 children is bounded, with an accurate overflow count.
mkdir "$HOME/Wide"
for n in {1..505}; do mkdir "$HOME/Wide/$n"; done
folder_browser_load "$HOME/Wide"
check cap '(( ${FB_MORE[$HOME/Wide]} == 5 && ${#${(f)FB_CHILDREN[$HOME/Wide]}} == 500 ))'
# Symlink choices store only their canonical target.
folder_browser_choose "$HOME/Alias"
check symlink_remove_last '[[ $MSG == "Keep at least one folder to scan" ]]'
# Protected-folder roots stay in the home tree; links save their real path.
folder_browser_open protected_path
check protected_roots '(( ${#FB_ROOTS} == 1 )) && [[ ${FB_ROOTS[1]} == $HOME ]]'
folder_browser_choose "$HOME/Alias"
check link_choice '[[ $(<$SETTINGS_FILE) == *"protected_path = ~/A"* && $(<$SETTINGS_FILE) != *"protected_path = ~/Alias"* ]]'
folder_browser_close
# Profile and schedule pickers share the actual persistence layer.
FB_SETTING=; KEY=enter; settings_picker_open profile
PICK_CUR=${PICK_VALUES[(Ie)web]}; settings_picker_key
check profile '[[ $SCHEDULE_PROFILE == web && $(<$SETTINGS_FILE) == *"schedule_profile = web"* ]]'
settings_picker_open schedule; PICK_CUR=2; KEY=enter; settings_picker_key
check confirmation '[[ -n $PICK_CONFIRM && ! -e $LAUNCH_PLIST ]]'
KEY=n; settings_picker_key
check reject_schedule '[[ ! -e $LAUNCH_PLIST ]]'
KEY=enter; settings_picker_key; KEY=y; settings_picker_key
check daily '[[ -f $LAUNCH_PLIST && $(<$LAUNCH_PLIST) == *"every day at 11:00"* ]]'
# Existing schedules select their own row and need confirmation to disable.
settings_picker_open schedule
check current '(( PICK_CUR == 2 ))'
PICK_CUR=1; KEY=enter; settings_picker_key
check off_confirm '[[ -n $PICK_CONFIRM && -e $LAUNCH_PLIST ]]'
KEY=y; settings_picker_key
check off '[[ ! -e $LAUNCH_PLIST ]]'
# First-run candidates at depth three are preselected, depth four is excluded.
mkdir -p "$HOME/Code/a/b/c" "$HOME/src/a/b/c/d"
print '{}' > "$HOME/Code/a/b/c/package.json"
print '{}' > "$HOME/src/a/b/c/d/package.json"
setup_start
check candidates '(( ${PROJECT_SCAN_ROOTS[(Ie)$HOME/Code]} && ! ${PROJECT_SCAN_ROOTS[(Ie)$HOME/src]} ))'
KEY=n; folder_browser_key
check step_two '[[ $SETUP_STEP == schedule && $SCHEDULE_PROFILE == web && $PICK_CUR == 1 ]]'
KEY=enter; settings_picker_key
check step_three '[[ $SETUP_STEP == mouse && $PICK_CUR == 1 ]]'
KEY=down; settings_picker_key; KEY=enter; settings_picker_key
check finished '(( SETUP_DONE == 1 && UI_MOUSE == 0 && SCREEN == 1 )) && [[ -z $SETUP_STEP && $(<$SETTINGS_FILE) == *"setup_done = on"* ]]'
# Exercise the public key dispatcher and rendered screens, not only leaf handlers.
W=100 H=32 UI_ASCII=1 UI_MOUSE=0
screen_size() { :; }
setup_start
refresh_before=${refreshed:-0}
KEY=n; tui_key
check defer_setup_rescan '(( ${refreshed:-0} == refresh_before ))'
check routed_schedule '[[ $SETUP_STEP == schedule && $SCREEN == 5 ]]'
settings_render > "$HOME/setup-schedule-frame"
check schedule_title '[[ $(<$HOME/setup-schedule-frame) == *"Clean up automatically?"* ]]'
KEY=enter; tui_key
check routed_mouse '[[ $SETUP_STEP == mouse && $SCREEN == 5 ]]'
settings_render > "$HOME/setup-mouse-frame"
check mouse_title '[[ $(<$HOME/setup-mouse-frame) == *"Mouse in maclean?"* ]]'
KEY=esc; tui_key
check routed_skip '[[ -z $SETUP_STEP && $SCREEN == 1 && $SETUP_DONE == 1 ]]'
check finish_setup_rescan '(( refreshed == refresh_before + 1 ))'
# Every setup step owns navigation and global action keys; esc skips even at confirmation.
for setup_stage in folders schedule mouse; do
  setup_start
  [[ $setup_stage != folders ]] && { KEY=n; tui_key; }
  [[ $setup_stage == mouse ]] && { KEY=enter; tui_key; }
  for KEY in tab backtab screen:1 1 2 5 a d p r x '?'; do
    tui_key
    check "setup_${setup_stage}_owns_$KEY" '[[ $SETUP_STEP == $setup_stage && $SCREEN == 5 ]]'
  done
  if [[ $setup_stage == schedule ]]; then
    KEY=down; tui_key; KEY=enter; tui_key
    check setup_pending '[[ -n $PICK_CONFIRM ]]'
  fi
  KEY=esc; tui_key
  check "setup_${setup_stage}_escape" '[[ -z $SETUP_STEP && $SCREEN == 1 ]]'
done
# Reopening setup must apply the light profile even to a pinned weekly schedule.
settings_save schedule_profile light
PROFILE_OPT=web; ARGS=(weekly); cmd_schedule >/dev/null
SETUP_STEP=; setup_start; KEY=n; folder_browser_key
PICK_CUR=2; KEY=enter; settings_picker_key
check setup_weekly_confirm '[[ -n $PICK_CONFIRM && $(<$LAUNCH_PLIST) == *"profile web"* ]]'
KEY=y; settings_picker_key
check setup_weekly_light '[[ $SETUP_STEP == mouse && $(<$LAUNCH_PLIST) == *"profile light"* ]]'
KEY=esc; settings_picker_key
# The browser and pickers use the frame's clipping at narrow widths, including ASCII.
W=45 H=32 UI_ASCII=1 UI_MOUSE=0
screen_size() { :; }
folder_browser_open scan_root
settings_render > "$HOME/frame"
check ascii '[[ $(<$HOME/frame) == *"- ~ (your home)"* && $(<$HOME/frame) != *▸* && $(<$HOME/frame) != *▾* ]]'
for W in 45 60; do
  settings_render > "$HOME/frame-$W"
  python3 -I - "$HOME/frame-$W" "$W" <<'PYCODE'
import pathlib, re, sys
text = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', pathlib.Path(sys.argv[1]).read_text())
assert all(len(line) <= int(sys.argv[2]) for line in text.splitlines()), text
PYCODE
  (( $? )) && { print 'FAIL: frame overflow'; (( failures++ )); }
done
# Colored picker output must keep terminal escapes out of text sanitization.
FB_SETTING=; settings_picker_open profile
B=$'\e[1m' D=$'\e[2m' N=$'\e[0m'
settings_render > "$HOME/profile-frame"
check picker_colors '[[ $(<$HOME/profile-frame) != *"?[1m"* && $(<$HOME/profile-frame) != *"?[2m"* ]]'
# An editor exposes presets and the allowed range in its row data.
SET_EDIT=age_days SET_INPUT=30
settings_rows
check presets '[[ ${SET_ROW_VALUE[age_days]} == *"7  14  [30]  60  90"* && ${(j: :)SET_ROWS} == *"1-3650 days"* ]]'
print -r -- "folder and setup fixtures: $failures failures"
(( failures == 0 ))
