#!/bin/zsh
# Rendering contracts: palette neutrality, selection state and actual row hitboxes.
emulate -R zsh
setopt pipefail
root=${0:A:h:h}
fixture=$(mktemp -d -t maclean-ui)
trap 'rm -rf "$fixture"' EXIT
export HOME=$fixture XDG_CONFIG_HOME=$fixture/config NO_COLOR=1
source <(sed '/^# ---* main --/,$d' "$root/maclean")
fail=0; checks=0
expect() { (( checks++ )); if ! eval "$2"; then print -u2 -- "FAIL: $1"; (( fail++ )); fi; }
expect 'NO_COLOR leaves palette empty' '[[ -z $B$D$C$G$Y$R$N$UI_BLUE ]]'
PLAIN=1; unset NO_COLOR; ui_colors
expect '--no-color leaves palette empty' '[[ -z $B$D$C$G$Y$R$N$UI_BLUE ]]'
expect 'only implemented navigation remains' '[[ ${#NAV_TITLES} == 7 && $NAV_TITLES[2] == "Smart Scan" && $NAV_TITLES[3] == "Cleanup Targets" && $NAV_TITLES[4] == Projects ]]'
UI_ASCII=1
ui_icon cursor; expect 'ASCII cursor' '[[ $REPLY == ">" ]]'
ui_icon selected; expect 'ASCII selection' '[[ $REPLY == x ]]'
ui_icon divider; expect 'ASCII border' '[[ $REPLY == "|" ]]'
UI_ASCII=0
ui_icon cursor; picker_clip 1 "$REPLY"; expect 'Unicode cursor fits one cell' '[[ $REPLY == "›" ]]'
ui_icon selected; picker_clip 1 "$REPLY"; expect 'Unicode selection fits one cell' '[[ $REPLY == "✓" ]]'
for nav_id in {1..7}; do
  ui_nav_icon $nav_id; glyph=$REPLY; picker_clip 1 "$glyph"
  expect "navigation icon $nav_id fits one cell" '[[ $REPLY == $glyph ]]'
done
UI_ASCII=1
PROJECT_SUMMARY=('alpha  2 MB  npm' 'beta  3 MB  npm' 'gamma  4 MB  npm')
P_NAME=(alpha beta gamma); P_PATH=(/a /b /c); P_ELIGIBLE=(1 0 0); P_PROTECTED=(no yes no)
P_SELECTED=(1 0 0); PROJECT_CUR=1
PANEL=(Title '' Scope Rules); PROJECT_PANEL_ROWS=()
project_panel_rows
expect 'selected dependency has visible state' '[[ $PANEL[5] == *"[x] Selected"* ]]'
expect 'protection state visible' '[[ $PANEL[6] == *Protected* ]]'
expect 'blocked dependency state visible' '[[ $PANEL[7] == *Blocked* ]]'
expect 'project map follows actual appended rows' '[[ $PROJECT_PANEL_ROWS[5] == 1 && $PROJECT_PANEL_ROWS[7] == 3 ]]'
PANEL=(Title '' 'Extra smart scan summary' '' Scope Rules); PROJECT_PANEL_ROWS=(); project_panel_rows
expect 'map works after extra Smart Scan summary rows' '[[ $PROJECT_PANEL_ROWS[7] == 1 && $PROJECT_PANEL_ROWS[9] == 3 ]]'
P_SELECTED=(0 1 0); PANEL=(); PROJECT_PANEL_ROWS=(); project_panel_rows
expect 'selection cannot hide protection' '[[ $PANEL[2] == *"Selected / Protected"* ]]'
P_SELECTED=(0 0 0); P_SCAN_MODE=all; PANEL=(); PROJECT_PANEL_ROWS=(); project_panel_rows
expect 'full discovery invites fresh review' '[[ $PANEL[3] == *"Review required"* ]]'
P_SELECTED=(1 0 0); P_SCAN_MODE=configured
# Capture renderer without any real terminal or filesystem scan.
screen_size() { W=100; H=24; }
paint() { frame=("$@"); }
NAV_PAGE=4 NAV_OPEN=0 PANEL_OFF=0 PROJECT_LOADED=1 PROJECT_SCOPE=/fixture P_SCAN_MODE=configured
UI_MOUSE=1
B=$'\e[1m'; C=$'\e[36m'; G=$'\e[32m'; Y=$'\e[33m'; D=$'\e[2m'; UI_BLUE=$'\e[34m'; N=$'\e[0m'
dashboard_render
expect 'headings carry ANSI cyan' '[[ ${frame[1]} == *$C* ]]'
expect 'focused project carries green' '[[ ${(F)frame} == *$G*Selected* ]]'
expect 'blocked/protected state carries yellow' '[[ ${(F)frame} == *$Y*Protected* ]]'
expect 'mouse rows use project IDs' '[[ ${(F)UI_MOUSE_HITS} == *"project:1"* && ${(F)UI_MOUSE_HITS} == *"project:3"* ]]'
expect 'hitbox uses exact rendered project row' '[[ ${UI_MOUSE_HITS[(r)*project:1]} == "24 7 100 7 project:1" ]]'
PROJECT_CUR=2; dashboard_render
protected_line=''
for line in "${frame[@]}"; do [[ $line == *Protected* ]] && protected_line=$line; done
expect 'focused protected project keeps warning color' '[[ $protected_line == *$B$Y*Protected* ]]'
PROJECT_CUR=1; dashboard_render
expect 'review cleanup is visible' '[[ ${(F)frame} == *"x Review cleanup"* ]]'
expect 'mouse never approves deletion' '[[ ${(F)UI_MOUSE_HITS} != *" DELETE"* && ${(F)UI_MOUSE_HITS} != *" y"* ]]'
NAV_PAGE=2; dashboard_render
expect 'Smart Scan renders node_modules rows' '[[ ${(F)frame} == *"Project dependencies (node_modules)"*Selected* ]]'
expect 'Smart Scan maps project rows after its summaries' '[[ $PROJECT_PANEL_ROWS[8] == 1 && ${UI_MOUSE_HITS[(r)*project:1]} == "24 10 100 10 project:1" ]]'
NAV_PAGE=4
NO_COLOR=1; ui_colors; dashboard_render
expect 'plain frame carries no color escapes' '[[ ${(F)frame} != *$'"'"'\e'"'"'* ]]'
expect 'ASCII frame carries no unicode' '[[ ${(F)frame} != *[^[:ascii:]]* ]]'
screen_size() { W=50; H=24; }
dashboard_render
expect 'narrow project view has a clickable menu' '[[ ${(F)frame} == *Menu* && ${(F)UI_MOUSE_HITS} == *" tab"* ]]'
expect 'narrow project view keeps full scan visible' '[[ ${(F)frame} == *"Scan entire Mac"* ]]'
print "$((checks-fail)) UI style checks passed; $fail failed"
(( fail == 0 ))
