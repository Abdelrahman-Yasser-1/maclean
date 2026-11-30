#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Every test must reach only stand-ins for tools that act on the whole Mac
# (xcrun simctl, brew, docker, launchctl, tmutil, sudo ...). A throwaway HOME
# alone does not isolate maclean.
root=${0:A:h:h}
fail=0
expect() { if eval "$2"; then print "ok   $1"; else print "FAIL $1"; fail=1; fi; }
for f in $root/tests/*.py; do
  [[ ${f:t} == sandbox.py ]] && continue
  expect "${f:t} loads the sandbox" "grep -qE '^[^#]*(import sandbox|import dashboard|from dashboard)' '$f'"
done
for f in $root/tests/*.zsh $root/tests/*.sh; do
  [[ ${f:t} == sandbox.zsh ]] && continue
  expect "${f:t} sources the sandbox" "grep -q 'sandbox.zsh' '$f'"
done
expect 'zsh tests find the xcrun stand-in' '[[ ${commands[xcrun]} == $root/tests/sandbox-bin/xcrun ]]'
expect 'a real-mode PATH still finds the stand-in' '[[ $(PATH=/usr/bin:/bin; source $root/tests/sandbox.zsh; command -v xcrun) == $root/tests/sandbox-bin/xcrun ]]'
got=$(cd $root/tests && python3 -I -c 'import sys; sys.path.insert(0, "."); import sandbox, subprocess
print(subprocess.run(["/bin/sh", "-c", "command -v xcrun; command -v brew; command -v launchctl"], env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}, capture_output=True, text=True).stdout)')
expect 'Python subprocesses find the stand-ins' '[[ $got == *sandbox-bin/xcrun*sandbox-bin/brew*sandbox-bin/launchctl* ]]'
got=$(cd $root/tests && python3 -I -c 'import sys; sys.path.insert(0, "."); import sandbox, subprocess, os
print(subprocess.run(["/bin/sh", "-c", "command -v xcrun"], env={"PATH": "/tmp/own-fakes:/usr/bin:/bin"}, capture_output=True, text=True).stdout)')
expect 'stand-ins go after a test'"'"'s own fakes' '[[ $got == *sandbox-bin/xcrun* ]]'
(( fail )) && { print 'sandbox guard failed'; exit 1; }
print 'sandbox guard passed'
