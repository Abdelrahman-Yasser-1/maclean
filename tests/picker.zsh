#!/bin/zsh
# Picker fixtures use the application's functions, with a scripted terminal.
emulate -R zsh
root=${0:A:h:h}
fixture=$(mktemp -d -t maclean-picker)
trap 'rm -rf "$fixture"' EXIT
export HOME=$fixture XDG_CONFIG_HOME=$fixture/config NO_COLOR=1
source <(sed '/^# ---* main --/,$d' "$root/maclean")
target Builds zebra Zebra "/fixture/z" : "" "rebuild next time"
target Builds alpha Alpha "/fixture/a" :
target Tools docker Docker "" : "" "removes data"
add_leftover "$L/Caches/Retired App"
T_KB=(400 200 -1 2048)
T_SEL=(1 0 1 1)
build_rows
MAXKB=$(max_kb); FREE=1000; CUR=1; OFF=0
fail=0
expect() { if ! eval "$2"; then print -u2 -- "FAIL: $1"; (( fail++ )); fi; }
screen_size() { H=${height:-12}; W=${width:-50}; }
paint() { frame=("$@"); frames+=("${(F)@}"); }
read_key() { KEY=${keys[1]:-esc}; shift keys 2>/dev/null || :; }
typeset -a keys frame frames
P_QUERY=ReBuIlD
tui_render
expect 'case-insensitive search of notes hides other targets' '[[ ${(F)frame} == *Zebra* && ${(F)frame} != *Docker* ]]'
expect 'hidden choices still count' '[[ ${(F)frame} == *"Selected: 3"* ]]'
P_QUERY=; P_FILTER=careful
tui_render
expect 'careful filter excludes leftover and safe rows' '[[ ${(F)frame} == *Docker* && ${(F)frame} != *Zebra* && ${(F)frame} != *"Retired App"* ]]'
P_FILTER=all; P_SORT=name
tui_render
expect 'sort by name inside group' '[[ ${(F)frame} == *Alpha*Zebra* ]]'
P_COLLAPSED=(Builds)
tui_render
expect 'collapsed group retains heading' '[[ ${(F)frame} == *Builds* && ${(F)frame} != *Alpha* ]]'
width=50; height=8; keys=(y); frames=()
expect 'early yes cannot approve unseen targets' '! tui_confirm'
keys=(pgdn pgdn pgdn pgdn pgdn pgdn pgdn pgdn y); frames=()
expect 'review can finish after paging' 'tui_confirm'
expect 'review includes each risk, unknown size and leftover destination' '[[ ${(F)frames} == *"Careful"* && ${(F)frames} == *"unknown"* && ${(F)frames} == *"Trash"* && ${(F)frames} == *"Retired App"* ]]'
frames_fit() {
  local f line
  local -a lines
  for f in "${frames[@]}"; do
    lines=("${(@f)f}")
    (( $#lines <= height )) || return 1
    for line in "${lines[@]}"; do (( $#line <= width )) || return 1; done
  done
}
expect 'review fits terminal height and width' frames_fit
width=20; height=3; keys=(y esc)
expect 'unreadable review refuses confirmation' '! tui_confirm'
width=80; height=12; keys=(esc); frames=()
picker_detail 3
expect 'unknown size is explained in details' '[[ ${(F)frames} == *"unknown"* ]]'
expect 'careful detail states its consequence' '[[ ${(F)frames} == *"removes data"* ]]'
P_FILTER=all; P_SORT=size; P_QUERY=; P_COLLAPSED=(); CUR=1; UI_ASCII=1
T_LABEL[1]=$'Café\e[2J'
tui_render
escape_char=$'\e'
expect 'ASCII mode and controls in a custom label' '[[ ${(F)frame} != *é* && ${(F)frame} != *"$escape_char"* ]]'
expect 'compact row shows selected marker' '[[ ${(F)frame} == *"[x]"* ]]'
keys=(x esc); P_QUERY=zebra
picker_search
expect 'cancel search restores old query' '[[ $P_QUERY == zebra ]]'
keys=(enter); P_QUERY='[*'
picker_search
expect 'literal metacharacter search has empty state' '[[ ${(F)frame} == *"No matching targets"* ]]'
P_QUERY=; CUR=1; picker_view; picker_collapse; tui_render
expect 'collapse moves cursor to expandable heading' '[[ ${(F)frame} == *"> + Builds"* ]]'
picker_collapse; tui_render
expect 'expanding restores first selectable target' '[[ ${P_ROWS[${P_STOPS[CUR]}]} == i:1 ]]'
profile dangerous docker zebra
pnames=("${(@ko)PROFILES}")
keys=("${pnames[(Ie)dangerous]}"); T_SEL=(0 0 0 0); tui_profile
expect 'profile adds safe targets and requires manual choice of careful ones' '[[ ${(j:,:)T_SEL} == 1,0,0,0 ]]'
T_SEL=(1 0 1 1); width=50; height=8; keys=(y); frames=()
tui_confirm
expect 'review names estimated size and overlapping targets' '[[ ${(F)frames} == *"overlap"* ]]'
(( fail == 0 )) && print 'Picker fixture checks passed'
(( fail == 0 ))
