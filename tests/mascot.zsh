#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Real engine fixtures. No UI, keychain access or cleanup; disposable HOME.
emulate -R zsh
setopt pipe_fail
ROOT=${0:A:h:h}
TEST_HOME=$(mktemp -d -t maclean-mascot)
trap 'rm -rf -- "$TEST_HOME"' EXIT
export HOME=$TEST_HOME LC_ALL=en_US.UTF-8
unset XDG_CONFIG_HOME XDG_CACHE_HOME CI NO_COLOR
source <(sed '/^# ---* main --/,$d' "$ROOT/maclean")
fail() { print -u2 -- "FAIL: $*"; exit 1; }
(( $+functions[mascot_state] )) || fail 'mascot engine missing'
for sz in showcase large compact inline; do
  mascot_size $sz || fail "size $sz"
  for st in startup idle scanning analyzing cleaning waiting processing success warning error cancellation exit; do
    mascot_state $st || fail "state $st"
    for f in {1..8}; do
      mascot_bitmap $sz $st $f || fail "bitmap $sz/$st/$f"
      (( ${#REPLY} == M_W * M_H * 2 )) || fail "dimensions $sz/$st/$f"
      [[ $REPLY != *[^obtlkwqmhrdfgsv.]* && $REPLY == *[^.]* ]] || fail "roles/empty $sz/$st/$f"
      mascot_render $sz $st $f
      (( ${#M_LINES} == M_H )) || fail 'render height'
      for row in "${M_LINES[@]}"; do
        row=${row//$'\e'\[[0-9;]#m/}
        (( ${(m)#row} == M_W )) || fail "render width $sz/$st/$f"
      done
    done
  done
done
# Independent digest of the approved branch's A/A/A/C paired pixel rasters.
for sz in showcase large compact inline; do
  for st in idle scanning cleaning; do
    for f in {1..8}; do
      mascot_bitmap $sz $st $f
      print -r -- "$sz/$st/$f $REPLY"
    done
  done
done > "$HOME/approved"
python3 -I - "$HOME/approved" <<'PYCODE'
import hashlib,sys
assert hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest() == '631e17c47024ba36d4724e0652af0510417732f169accaaaceb0f973869fda5a'
PYCODE
(( $? == 0 )) || fail 'approved poses changed'
mascot_bitmap showcase idle 1
outline=${REPLY//[^o]/}
mascot_bitmap showcase cancellation 1
cancel_outline=${REPLY//[^o]/}
(( ${#cancel_outline} >= ${#outline} * 3 / 4 )) || fail 'cancellation erased the character outline'
[[ $REPLY != *[dfg]* ]] || fail 'cancellation still has active dust'
mascot_size bad && fail 'invalid size accepted'
mascot_state bad && fail 'invalid state accepted'
settings_validate animation reduced || fail 'animation choice rejected'
settings_validate animation fast && fail 'invalid animation accepted'
settings_assign mascot off
(( MASCOT == 0 )) || fail 'mascot bool not assigned'
MASCOT=1
for mode in full reduced off; do
  ANIMATION=$mode
  mascot_state scanning; M_STARTED=$(( EPOCHREALTIME - 0.5 )); mascot_frame; first=$REPLY
  M_STARTED=$(( EPOCHREALTIME - 1.1 )); mascot_frame
  if [[ $mode == full ]]; then [[ $first != $REPLY ]] || fail 'full clock stopped'
  else (( REPLY == 1 )) || fail 'static clock ticking'; fi
done
NO_COLOR=1 UI_ASCII=0
mascot_render compact error 1
[[ ${(F)M_LINES} != *$'\e['* ]] || fail 'NO_COLOR emits SGR'
UI_ASCII=1
mascot_render compact cleaning 1
[[ ${(F)M_LINES} != *[^\ -~$'\n']* ]] || fail 'ASCII emits Unicode'
# Substitute terminal capability only; exercise real frame composition/state code.
mascot_enabled() { return 0; }
UI_ASCII=0 ANIMATION=full
screen_size() { W=150 H=32 X0=0 Y0=0; }
LD_TITLE='Getting things ready' LD_STEP=1 LD_FOUND=10 LD_DONE=2 LD_TOTAL=10 LD_TICK=0 LD_AGE=0 MEASURE_BIG_I=0
SCREEN=1 UI_MOUSE=0
mascot_off
tui_loading_render > "$HOME/frame"
(( M_VISIBLE )) || fail 'loading does not draw mascot'
[[ $M_STATE == startup ]] || fail 'loading must start with startup'
LD_STEP=2; tui_loading_render > "$HOME/frame"
[[ $M_STATE == scanning ]] || fail 'measurement is not scanning'
LD_STEP=3; tui_loading_render > "$HOME/frame"
[[ $M_STATE == analyzing ]] || fail 'project scan is not analyzing'
python3 -I - "$HOME/frame" <<'PYCODE'
import sys,re
s=open(sys.argv[1]).read()
assert 'Getting things ready' in s and 'Looking for node_modules' in s
assert re.search('[▀▄█]', s)
s=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', s)
assert max(map(len,s.splitlines())) <= 150
PYCODE
(( $? == 0 )) || fail 'loading render composition'
mascot_size compact; mascot_state scanning; mascot_draw 3 130
M_STARTED=$(( EPOCHREALTIME - .45 )) M_PAINTED=0 M_LAST=1
mascot_tick > "$HOME/tick"
[[ -s $HOME/tick ]] || fail 'tick emitted nothing'
python3 -I - "$HOME/tick" <<'PYCODE'
import sys,re
s=open(sys.argv[1]).read()
assert '\x1b[H' not in s and '\x1b[J' not in s
moves=re.findall(r'\x1b\[(\d+);(\d+)H',s)
assert moves == [(str(y),'130') for y in range(3,8)], moves
PYCODE
(( $? == 0 )) || fail 'tick touched cells outside mascot'
mascot_tick > "$HOME/tick"
[[ ! -s $HOME/tick ]] || fail 'tick not throttled'
BODY=("${(pl:150:: :)}" "${(pl:150:: :)}" "${(pl:150:: :)}" "" "")
LY_BODY=28 W=150 H=32
mascot_off; mascot_corner waiting
(( M_VISIBLE )) || fail 'blank padded rows hide mascot'
BODY[1]=${(pl:145::x:)}
mascot_off; mascot_corner waiting
(( ! M_VISIBLE )) || fail 'mascot covers real content'
# A failed canonical-mode transition must never be reported as successful work.
ITEMS=() PROF_PATH=() P_PATH=("$HOME/project") P_SELECTED=(1)
TTY=$HOME/nonterminal
: > "$TTY"
SAVED_STTY= UI_ENTERED=0
M_STATE=idle
(tui_run > "$HOME/run" 2>&1; [[ $M_STATE == error ]]) || fail 'cleanup setup failure was reported as success'
mascot_off
print 'mascot fixtures: 384 frames; dimensions, roles, rendering, settings, clock, mono/ASCII passed'
