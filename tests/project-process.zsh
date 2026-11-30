#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Process visibility: the user's own live processes must be visible in lsof before
# reporting clear. Other users' processes and zombies need not be visible, but any
# cwd lsof does report (any user) counts. A surviving own process without a cwd is unknown.
emulate -R zsh
setopt extended_glob null_glob
root=${0:A:h:h}
set -- help
source <(sed '/^# ---* main --/,$d' "$root/maclean")

fail=0 checks=0
expect() { (( checks++ )); if ! eval "$2"; then print -u2 -- "FAIL: $1"; (( fail++ )); fi; }

# Root keeps the strict all-processes behavior; this fixture describes a user.
if (( EUID == 0 )); then
  print 'process visibility: root keeps strict behavior, user fixtures skipped'
  exit 0
fi
other_uid=$(( UID == 0 ? 1 : 0 ))

# A user process that survives both snapshots without a cwd record is unknown.
ps() { print "101 $UID S"; print "4242 $UID S"; }
lsof() { printf 'p101\0\nfcwd\0n/\0\n'; }
_projects_process_snapshot
expect 'surviving user PID without a cwd is unknown' '[[ $_P_PROCESS_STATE == unknown ]]'

# Another user's process cannot be inspected without admin rights.
ps() { print "101 $UID S"; print "202 $other_uid S"; }
lsof() { printf 'p101\0\nfcwd\0n/\0\n'; }
_projects_process_snapshot
expect 'another user invisible process is ignored' '[[ $_P_PROCESS_STATE == clear ]]'

# A zombie (state Z) has no working directory.
ps() { print "101 $UID S"; print "303 $UID Z"; }
lsof() { printf 'p101\0\nfcwd\0n/\0\n'; }
_projects_process_snapshot
expect 'zombie without a cwd is ignored' '[[ $_P_PROCESS_STATE == clear ]]'

# Own live process with a readable cwd: clear, and its project is active.
ps() { print "101 $UID S"; print "4242 $UID S"; }
lsof() { printf 'p101\0\nfcwd\0n/\0\np4242\0\nfcwd\0n/fixture/app\0\n'; }
_projects_process_snapshot
expect 'complete user snapshot is clear' '[[ $_P_PROCESS_STATE == clear ]]'
_projects_process /fixture/app
expect 'project association is active' '[[ $REPLY == active ]]'
_projects_process /fixture/other
expect 'unrelated project is clear' '[[ $REPLY == clear ]]'

# lsof may fail on unreadable processes but still emit usable cwd records.
ps() { print "101 $UID S"; print "4242 $UID S"; }
lsof() { printf 'p101\0\nfcwd\0n/\0\np4242\0\nfcwd\0n/fixture/app\0\n'; return 1; }
_projects_process_snapshot
expect 'lsof exit 1 with usable output is accepted' '[[ $_P_PROCESS_STATE == clear ]]'

# No output at all is unknown, not a false clear.
ps() { print "101 $UID S"; }
lsof() { return 1; }
_projects_process_snapshot
expect 'lsof failure without output is unknown' '[[ $_P_PROCESS_STATE == unknown ]]'

# Malformed fields are still rejected.
ps() { print "101 $UID S"; }
lsof() { printf 'garbage\0\n'; }
_projects_process_snapshot
expect 'malformed lsof output is unknown' '[[ $_P_PROCESS_STATE == unknown ]]'

# Another user's process whose cwd lsof does report still activates the project.
ps() { print "101 $UID S"; print "222 $other_uid S"; }
lsof() { printf 'p101\0\nfcwd\0n/\0\np222\0\nfcwd\0n/fixture/app\0\n'; }
_projects_process_snapshot
expect 'other-user visible cwd keeps snapshot clear' '[[ $_P_PROCESS_STATE == clear ]]'
_projects_process /fixture/app
expect 'other-user process in the project makes it active' '[[ $REPLY == active ]]'
_projects_process /elsewhere
expect 'other-user cwd does not activate unrelated project' '[[ $REPLY == clear ]]'

# A process exiting during lsof does not leave a visibility gap.
fixture=$(mktemp -d -t maclean-process)
trap 'rm -rf -- "$fixture"' EXIT
drop=$fixture/drop
ps() { print "101 $UID S"; [[ -e $drop ]] || print "4242 $UID S"; }
lsof() { printf 'p101\0\nfcwd\0n/\0\n'; : >| "$drop"; }
_projects_process_snapshot
expect 'a process that exits during lsof does not block' '[[ $_P_PROCESS_STATE == clear ]]'

# Protection checks are unchanged.
PROJECT_PROTECTED_PATHS=(/)
_projects_protection /fixture/app
expect 'protected root blocks cleanup' '[[ $REPLY == yes ]]'
ln -s / "$fixture/root-alias"
PROJECT_PROTECTED_PATHS=("$fixture/root-alias")
_projects_protection /fixture/app
expect 'root alias blocks cleanup' '[[ $REPLY == yes ]]'

print "$((checks-fail)) process visibility checks passed; $fail failed"
(( fail == 0 ))
