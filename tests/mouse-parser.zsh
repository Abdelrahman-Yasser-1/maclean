#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# A delayed mouse packet must never become a keyboard confirmation.
emulate -R zsh
setopt extended_glob
root=${0:A:h:h}
set -- help
source <(sed '/^# ---* main --/,$d' "$root/maclean")
UI_MOUSE_DISCARD=0
mouse_read <<< '0;1;'
(( UI_MOUSE_DISCARD == 1 )) || exit 1
mouse_read < /dev/null
(( UI_MOUSE_DISCARD == 1 )) || { print -u2 'FAIL abandoned tail became keyboard input'; exit 1; }
mouse_read <<< 'y;1M'
[[ -z $KEY && $UI_MOUSE_DISCARD == 0 ]] || exit 1
UI_MOUSE_DISCARD=1
mouse_read <<< $'\e'
[[ $KEY == esc && $UI_MOUSE_DISCARD == 0 ]] || exit 1
print 'Mouse packet recovery passed'
