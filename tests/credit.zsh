#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Footer credit placement, fallback, styling and safe mouse dispatch.
emulate -R zsh
setopt pipefail
root=${0:A:h:h}
fixture=$(mktemp -d -t maclean-credit)
trap 'rm -rf "$fixture"' EXIT
export HOME=$fixture XDG_CONFIG_HOME=$fixture/config NO_COLOR=1
source <(sed '/^# ---* main --/,$d' "$root/maclean")
fail=0; checks=0
expect() { (( checks++ )); if ! eval "$2"; then print -u2 -- "FAIL: $1"; (( fail++ )); fi; }
screen_size() { W=${width:-100}; H=30; frame_area; }
paint() { frame=("$@"); }
width=100 UI_MOUSE=1 UI_ASCII=1 DEMO=0 DRY=1 SCREEN=1
full='Thoughtfully crafted by Abdelrahman Yasser'
# Nothing is executed: the one selected fixture only builds review content.
target Fixture fixture 'Fixture cache' "$fixture/cache" : '' 'rebuild later'
T_KB=(1024); T_SEL=(1); MAXKB=1024
build_rows
check_credit() {
  local want=$1 box fields left right rule plain
  rule=${frame[-3]}
  expect "blank row separates credit and status" '[[ -z ${frame[-2]// /} ]]'
  plain=${rule//$'\e'\[[0-9;]#m/}
  expect 'credit occupies third-to-last row in a full-height frame' '(( ${#frame} == H )) && [[ $plain == *"$want"* && ${frame[-1]} != *"$want"* ]]'
  left=${plain%%"$want"*}; right=${plain#*"$want"}
  left=${left// /}; right=${right// /}
  expect 'credit stays centered with at least four rule characters either side' '(( ${#left} >= 4 && ${#right} >= 4 && ${#left} - ${#right} <= 1 && ${#right} - ${#left} <= 1 ))'
  expect 'plain ASCII footer has no escapes or Unicode' '[[ $rule != *$'"'"'\e'"'"'* && $rule != *[^[:ascii:]]* ]]'
  local found=0
  for box in "${UI_MOUSE_HITS[@]}"; do
    fields=(${=box})
    if [[ ${fields[5]} == screen:6 ]] && (( fields[2] == H - 2 + Y0 )); then
      found=1
      expect 'only credit text is clickable in the footer' '[[ ${plain[fields[1]-X0,fields[3]-X0]} == "$want" ]] && (( fields[4] == H - 2 + Y0 ))'
      UI_RESIZED=0; KEY=
      mouse_read <<< "0;${fields[1]};${fields[2]}M"
      expect 'credit mouse packet produces screen:6 only' '[[ $KEY == screen:6 ]]'
      tui_key
      expect 'credit click opens About without approving cleanup' '(( SCREEN == 6 && ! ${RUN:-0} ))'
      mouse_read <<< "0;$(( fields[1] - 1 ));${fields[2]}M"
      expect 'adjacent rule is not clickable' '[[ -z $KEY ]]'
    fi
  done
  expect 'footer includes its About hitbox' '(( found ))'
}
for SCREEN in 1 2 3 4 5 6; do
  tui_render
  check_credit "$full"
done
LD_TITLE='Getting things ready' LD_STEP=2 LD_FOUND=1 LD_TOTAL=1 LD_DONE=0 LD_TICK=0
MEASURE_BIG_I=0 LD_AGE=0
tui_loading_render
expect 'loading keeps credit and only a quit hitbox' '[[ ${frame[-3]} == *"$full"* && ${(F)UI_MOUSE_HITS} == *" q" && ${(F)UI_MOUSE_HITS} != *" screen:6"* ]]'
# Drive the real overlay renderers, returning through their ordinary close key.
functions[saved_read_key]=$functions[read_key]
read_key() { KEY=esc; }
SCREEN=2; tui_review
expect 'review was actually rendered' '[[ ${(F)frame} == *"Review dry run"* ]]'
check_credit "$full"
help_overlay
expect 'help was actually rendered' '[[ ${(F)frame} == *Keys* ]]'
check_credit "$full"
tui_profile
expect 'profile overlay was actually rendered' '[[ ${(F)frame} == *"Select a profile"* ]]'
check_credit "$full"
# Exercise navigation through the actual overlay callers, not just tui_key.
read_key() {
  local box fields
  for box in "${UI_MOUSE_HITS[@]}"; do
    fields=(${=box})
    if [[ ${fields[5]} == screen:6 ]] && (( fields[2] == H - 2 + Y0 )); then
      mouse_read <<< "0;${fields[1]};${fields[2]}M"
      return
    fi
  done
  KEY=esc
}
for action in '?' x p; do
  SCREEN=2; RUN=0; KEY=$action; tui_key
  expect "credit opens About from overlay $action" '(( SCREEN == 6 && ! RUN ))'
done
# Search must close on the footer click rather than treat it as query input.
click_count=0
functions[credit_click]=$functions[read_key]
read_key() { (( click_count++ )); if (( click_count == 1 )); then credit_click; else KEY=esc; fi; }
SCREEN=2; P_QUERY=; KEY=/; tui_key
expect 'credit opens About from search' '(( SCREEN == 6 )) && [[ -z $P_QUERY ]]'
functions[read_key]=$functions[credit_click]
# The scan worker is deliberately inert; navigation cancels and reaps it.
functions[saved_projects_scan_all]=$functions[projects_scan_all]
projects_scan_all() { sleep 0.2; return 1; }
SCREEN=2; KEY=m; tui_key
expect 'credit opens About from scan progress' '(( SCREEN == 6 && ! ${RUN:-0} ))'
functions[projects_scan_all]=$functions[saved_projects_scan_all]
SCREEN=5; SET_EDIT=cache_ttl SET_INPUT=123; KEY=screen:6; tui_key
expect 'credit navigation escapes the settings editor without saving' '(( SCREEN == 6 )) && [[ $SET_INPUT == 123 ]]'
SET_EDIT= SET_INPUT=
functions[read_key]=$functions[saved_read_key]
for pair in '100|Thoughtfully crafted by Abdelrahman Yasser' '70|Thoughtfully crafted by Abdelrahman Yasser' '57|Thoughtfully crafted by Abdelrahman Yasser' '53|Crafted by Abdelrahman Yasser' '43|Crafted by Abdelrahman Yasser' '40|by Abdelrahman Yasser'; do
  width=${pair%%|*}; want=${pair#*|}
  tui_render; check_credit "$want"
done
width=32; tui_render
expect 'credit hides when four rules either side cannot fit' '[[ ${(F)frame} != *"Abdelrahman Yasser"* ]]'
# Exercise the rule's hidden fallback independently of the small-window notice.
W=32; H=30; mouse_frame_begin; shell_bottom_rule
expect 'too-narrow rule has neither credit nor its hitbox' '[[ $LN != *"Abdelrahman Yasser"* ]] && (( ${#UI_MOUSE_HITS} == 0 ))'
# Unicode uses the same dim treatment as the top rule.
width=100; UI_ASCII=0; unset NO_COLOR; ui_colors; tui_render
expect 'credit shares the dim rule style' '[[ ${frame[-3]} == " $D"*"$full"*"$N" && ${frame[-3]} == *─* ]]'
# The visible credit is inert during loading; its packet never becomes a key.
for box in "${UI_MOUSE_HITS[@]}"; do
  fields=(${=box})
  if [[ ${fields[5]} == screen:6 ]] && (( fields[2] == H - 2 + Y0 )); then
    credit_x=${fields[1]} credit_y=${fields[2]}
  fi
done
UI_ASCII=1; NO_COLOR=1; ui_colors; SCREEN=1; tui_loading_render
expect 'loading does not register credit navigation' '[[ ${(F)UI_MOUSE_HITS} != *" screen:6"* ]]'
tui_loading_poll <<< $'\e[<'"0;$credit_x;${credit_y}M"
expect 'loading credit click is dropped' '(( SCREEN == 1 && ! ${RUN:-0} ))'

print "$((checks-fail)) credit checks passed; $fail failed"
(( fail == 0 ))
