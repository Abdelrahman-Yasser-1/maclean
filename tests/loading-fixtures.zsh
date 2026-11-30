#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Startup precedence and loading frames, with a disposable HOME and no terminal.
emulate -R zsh
setopt pipe_fail
ROOT=${0:A:h:h}
TEST_HOME=$(mktemp -d -t maclean-loading-fixtures)
TEST_HOME=${TEST_HOME:A}
trap 'rm -rf -- "$TEST_HOME"' EXIT
export HOME=$TEST_HOME NO_COLOR=1 LC_ALL=en_US.UTF-8
unset XDG_CONFIG_HOME XDG_CACHE_HOME MACLEAN_DEMO UI_ICONS
mkdir -p "$HOME/.config/maclean"
print 'UI_ICONS=auto' > "$HOME/.config/maclean/config.zsh"
print 'symbols = auto' > "$HOME/.config/maclean/settings.zsh"
failures=0
for mode in env flag; do
  (
    if [[ $mode == env ]]; then export UI_ICONS=ascii; set --
    else set -- --ascii; fi
    source <(sed '/^# ---* main --/,$d' "$ROOT/maclean")
    UI_ASCII=0
    # Use the same effects path used when settings are reloaded in the app.
    settings_apply_effects symbols
    (( UI_ASCII )) || { print -u2 "FAIL: $mode ASCII override lost"; exit 1; }
    screen_size() { H=32; }
    paint() { print -rl -- "$@"; }
    LD_TITLE='Getting things ready' LD_STEP=2 LD_FOUND=10 LD_DONE=2 LD_TOTAL=10 LD_TICK=0 LD_AGE=0 MEASURE_BIG_I=0
    SCREEN=1 UI_MOUSE=0
    for W in 150 100 80 60 45; do
      tui_loading_render > "$HOME/loading-$mode-$W"
      overview_render > "$HOME/overview-$mode-$W"
      python3 -I - "$HOME" "$mode" "$W" <<'PYCODE'
from pathlib import Path
import re, sys
home, mode, width = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
for kind in ('loading', 'overview'):
    text = (home / f'{kind}-{mode}-{width}').read_text()
    assert text.isascii(), text
    assert max(map(len, text.splitlines())) <= width, text
    assert not re.search(r'\x1b\[[0-9;:]*m', text), text
text = (home / f'loading-{mode}-{width}').read_text()
assert 'Getting things ready' in text, text
assert re.search(r'[|/\\-]\s+Measuring sizes\s+2 of 10', text), text
row = next(line for line in text.splitlines() if 'Measuring sizes' in line)
assert bool(re.search(r'[#.]{6,}', row)) == (width >= 60), row
PYCODE
      (( $? )) && exit 1
    done
    exit 0
  ) || (( failures++ ))
done
print -r -- "loading fixtures: $failures failures"
(( failures == 0 ))
