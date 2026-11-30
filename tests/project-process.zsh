#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Process visibility must cover surviving processes before reporting clear.
emulate -R zsh
setopt extended_glob null_glob
root=${0:A:h:h}
set -- help
source <(sed '/^# ---* main --/,$d' "$root/maclean")
ps() { print 101; print 4242; }
lsof() { printf 'p101\0\nfcwd\0n/\0\n'; }
_projects_process_snapshot
[[ $_P_PROCESS_STATE == unknown ]] || { print -u2 'FAIL missing live PID accepted'; exit 1; }
lsof() { printf 'p101\0\nfcwd\0n/\0\np4242\0\nfcwd\0n/fixture/app\0\n'; }
_projects_process_snapshot
[[ $_P_PROCESS_STATE == clear ]] || { print -u2 'FAIL complete snapshot rejected'; exit 1; }
_projects_process /fixture/app
[[ $REPLY == active ]] || { print -u2 'FAIL project association missed'; exit 1; }
PROJECT_PROTECTED_PATHS=(/)
_projects_protection /fixture/app
[[ $REPLY == yes ]] || { print -u2 'FAIL protected root bypass'; exit 1; }
fixture=$(mktemp -d -t maclean-protection)
trap 'rm -rf -- "$fixture"' EXIT
ln -s / "$fixture/root-alias"
PROJECT_PROTECTED_PATHS=("$fixture/root-alias")
_projects_protection /fixture/app
[[ $REPLY == yes ]] || { print -u2 'FAIL root alias bypass'; exit 1; }
print 'process visibility and root protection passed'
