#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Picker fixtures use the application's functions, with a scripted terminal.
emulate -R zsh
root=${0:A:h:h}
fixture=$(mktemp -d -t maclean-picker)
trap 'rm -rf "$fixture"' EXIT
export HOME=$fixture XDG_CONFIG_HOME=$fixture/config NO_COLOR=1
source <(sed '/^# ---* main --/,$d' "$root/maclean")
fail=0
expect() { if ! eval "$2"; then print -u2 -- "FAIL: $1"; (( fail++ )); fi; }

# read_key: Esc followed quickly by another key keeps that key; shift-tab is backtab.
keys_from() {  # count -> the KEY values read_key produces from stdin, space separated
  local -a out; local n
  for (( n=1; n<=$1; n++ )); do read_key; out+=("$KEY"); done
  print -r -- "$out"
}
expect 'Esc then f stays two keys' '[[ $(printf "\ef" | keys_from 2) == "esc f" ]]'
expect 'Esc Esc is two Escapes' '[[ $(printf "\e\e" | keys_from 2) == "esc esc" ]]'
expect 'shift-tab maps to backtab' '[[ $(printf "\e[Zx" | keys_from 2) == "backtab x" ]]'
expect 'arrows and page keys still parse' '[[ $(printf "\e[A\e[6~\e[B" | keys_from 3) == "up pgdn down" ]]'

target Builds zebra Zebra "/fixture/z" : "" "rebuild next time"
target Builds alpha Alpha "/fixture/a" :
target Tools docker Docker "" : "" "removes data"
add_leftover "$L/Caches/Retired App"
T_KB=(400 200 -1 2048)
T_SEL=(1 0 1 1)
build_rows
MAXKB=$(max_kb); CUR=1; OFF=0; SCREEN=2; DISK_FREE=1000; UI_ASCII=1
screen_size() { H=${height:-12}; W=${width:-50}; }
paint() { frame=("$@"); frames+=("${(F)@}"); }
read_key() { KEY=${keys[1]:-esc}; shift keys 2>/dev/null || :; }
typeset -a keys frame frames
P_QUERY=ReBuIlD
clean_render
expect 'case-insensitive search of notes hides other targets' '[[ ${(F)frame} == *Zebra* && ${(F)frame} != *Docker* ]]'
expect 'hidden choices still count' '[[ ${(F)frame} == *"3 selected"* ]]'
P_QUERY=; P_FILTER=careful
clean_render
expect 'careful filter excludes leftover and safe rows' '[[ ${(F)frame} == *Docker* && ${(F)frame} != *Zebra* && ${(F)frame} != *"Retired App"* ]]'
P_FILTER=leftovers
clean_render
expect 'leftover rows show the folder and its Library area' '[[ ${(F)frame} == *"Retired App  Caches"* && ${(F)frame} == *Trash* ]]'
P_FILTER=all; P_SORT=name
clean_render
expect 'sort by name inside group' '[[ ${(F)frame} == *Alpha*Zebra* ]]'
P_COLLAPSED=(Builds)
clean_render
expect 'collapsed group retains heading with a count' '[[ ${(F)frame} == *"+ Builds (2)"* && ${(F)frame} != *Alpha* ]]'
P_COLLAPSED=(); P_SORT=size
width=50; height=12; keys=(y); frames=()
expect 'early yes cannot approve unseen targets' '! tui_confirm'
keys=(pgdn pgdn pgdn pgdn pgdn pgdn pgdn pgdn y); frames=()
expect 'review can finish after paging' 'tui_confirm'
expect 'review groups by consequence, with unknown size and the Trash destination' '[[ ${(F)frames} == *"Deletes data"* && ${(F)frames} == *"size unknown"* && ${(F)frames} == *"Moves to Trash"* && ${(F)frames} == *"Retired App"* && ${(F)frames} == *"Rebuilds on its own"* ]]'
expect 'review shows y only on its last page' '[[ ${frames[1]} != *"y Clean up"* && ${frames[-1]} == *"y Clean up 3 items"* ]]'
frames_fit() {
  local f line
  local -a lines
  for f in "${frames[@]}"; do
    lines=("${(@f)f}")
    (( $#lines <= height )) || return 1
    for line in "${lines[@]}"; do (( ${(m)#line} <= width )) || return 1; done
  done
}
expect 'review fits terminal height and width' frames_fit
width=20; height=3; keys=(y esc)
expect 'unreadable review refuses confirmation' '! tui_confirm'
width=80; height=14; keys=(esc); frames=()
details_show c:3
expect 'unknown size is explained in details' '[[ ${(F)frames} == *"unknown"* ]]'
expect 'careful detail states its consequence' '[[ ${(F)frames} == *"removes data"* && ${(F)frames} == *"Deletes data"* ]]'
P_FILTER=all; P_SORT=size; P_QUERY=; P_COLLAPSED=(); CUR=1; UI_ASCII=1
T_LABEL[1]=$'Café\e[2J'
clean_render
escape_char=$'\e'
expect 'ASCII mode and controls in a custom label' '[[ ${(F)frame} != *é* && ${(F)frame} != *"$escape_char"* ]]'
expect 'compact row shows selected marker' '[[ ${(F)frame} == *"[x]"* ]]'
keys=(x esc); P_QUERY=zebra
picker_search
expect 'cancel search restores old query' '[[ $P_QUERY == zebra ]]'
keys=(enter); P_QUERY='[*'
picker_search
expect 'literal metacharacter search has empty state' '[[ ${(F)frame} == *"Nothing matches"* ]]'
P_QUERY=; CUR=1; clean_view; picker_collapse; clean_render
expect 'collapse moves cursor to expandable heading' '[[ ${(F)frame} == *"> + Builds (2)"* ]]'
picker_collapse; clean_render
expect 'expanding restores first selectable target' '[[ ${CL_ROWS[${CL_STOPS[CUR]}]} == c:1 ]]'
profile dangerous docker zebra
pnames=("${(@ko)PROFILES}")
keys=("${pnames[(Ie)dangerous]}"); T_SEL=(0 0 0 0); tui_profile
expect 'profile adds safe targets and requires manual choice of careful ones' '[[ ${(j:,:)T_SEL} == 1,0,0,0 ]]'
expect 'profile reports what it added' '[[ $MSG == *"dangerous profile: 1 safe item"* ]]'

# Overlap is fixed, not disclosed: a parent includes its child.
T_COVERS[zebra]=alpha; T_LABEL[1]=Zebra
T_SEL=(1 0 0 0)
expect 'a selected parent covers its child' 'row_cover c:2 && [[ $COVER == included && $REPLY == c:1 ]]'
expect 'a covered child cannot be selected' '! sel_toggle c:2 && (( T_SEL[2] == 0 ))'
expect 'the refusal names the parent' '[[ $MSG == *"Already included in Zebra"* ]]'
T_SEL=(0 1 0 0); sel_toggle c:1
expect 'selecting the parent drops the child' '[[ ${(j:,:)T_SEL} == 1,0,0,0 ]]'
T_SEL=(1 1 0 0); sel_stats
expect 'totals never count a covered child twice' '(( SEL_KB == 400 && SEL_N == 1 ))'
T_SEL=(0 0 0 0); sel_all_safe
expect 'a selects the parent only, never careful items or leftovers' '[[ ${(j:,:)T_SEL} == 1,0,0,0 ]]'
expect 'the safe total skips included children' '[[ $(total_kb) == 400 ]]'
sel_all_safe
expect 'a again clears the safe caches' '[[ ${(j:,:)T_SEL} == 0,0,0,0 ]]'
T_SEL=(1 1 0 0); width=80; height=24; keys=(y); frames=()
tui_confirm
expect 'review lists covered children as not included' '[[ ${(F)frames} == *"Not included"* && ${(F)frames} == *"already covered by Zebra"* ]]'
T_EXCLUSIVE=(zebra docker docker zebra); T_SEL=(0 0 1 0)
expect 'mutually exclusive items overlap' 'row_cover c:1 && [[ $COVER == overlap ]]'
unset 'T_COVERS[zebra]'; T_EXCLUSIVE=(sim-erase sim-stale sim-stale sim-erase)

# Dry run changes the review title, summary and the final key copy.
T_SEL=(1 0 0 0); DRY=1; keys=(y); frames=()
tui_confirm
expect 'dry run review says nothing changes' '[[ ${(F)frames} == *"Review dry run"* && ${(F)frames} == *"Dry run: nothing will be"* && ${(F)frames} == *"y Show what would happen"* ]]'
DRY=0
(( fail == 0 )) && print 'Picker fixture checks passed'
(( fail == 0 ))
