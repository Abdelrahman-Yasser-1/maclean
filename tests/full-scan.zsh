#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Native fixture roots only; never traverse the real device.
emulate -R zsh
setopt extended_glob null_glob pipe_fail
repo=${0:A:h:h}
fixture=$(mktemp -d /tmp/maclean-all-test.XXXXXX) || exit 1
fixture=${fixture:A}
trap 'rm -rf -- "$fixture"' EXIT
export HOME=$fixture/home
mkdir -p "$HOME"
set -- help
source <(sed '/^# ---* main --/,$d' "$repo/maclean")
fail() { print -u2 -- "FAIL: $*"; exit 1; }
(( $+functions[projects_scan_all] )) || fail 'full scan interface missing'
PROJECT_SCAN_MAX_DEPTH=1 PROJECT_INACTIVE_DAYS=60 PROJECT_PROTECTED_PATHS=()
PALL_OPT=1 PROOT_OPT= PPATH_OPT= AGE_OPT= PTYPE_OPT=node
local_root=$fixture/root
odd=$'odd\n$(touch INJECTED)'
mkdir -p "$local_root/deep/a/b/$odd/node_modules/nested/node_modules" "$local_root/meta" "$local_root/.git/hidden/node_modules" "$local_root/vendor/hidden/node_modules" "$local_root/.pnpm-store/hidden/node_modules"
print '{}' > "$local_root/meta/package.json"
ln -s "$local_root/deep" "$local_root/link"
_projects_all_roots() { _P_ROOTS=("$local_root" "$local_root/deep"); }
PROJECT_PROGRESS_FILE=$fixture/progress
projects_scan || fail scan
(( $#P_PATH == 1 )) || fail "expected outermost owner once, got $#P_PATH"
[[ $P_PATH[1] == "$local_root/deep/a/b/$odd" ]] || fail 'deep/newline path not retained'
[[ $P_ELIGIBLE[1] == 0 && $P_SCAN_MODE == all && $P_SCAN_STATUS == completed ]] || fail 'read-only scan state'
projects_validate 1 && fail 'full scan validation must fail closed'
PALL_OPT=0
projects_validate 1 && fail 'all-mode state must remain read-only after option reset'
PALL_OPT=1
[[ -s $PROJECT_PROGRESS_FILE ]] || fail 'progress missing'
projects_scan_export "$fixture/records" || fail export
saved=$P_PATH[1]
P_PATH=() _P_ROOTS=() P_SCAN_WARNINGS=()
projects_scan_import "$fixture/records" || fail import
[[ $P_PATH[1] == "$saved" && $#_P_ROOTS == 2 && $P_ELIGIBLE[1] == 0 ]] || fail 'round trip'
[[ ! -e INJECTED ]] || fail 'path executed'
print -rn -- 'invalid' > "$fixture/bad"
projects_scan_import "$fixture/bad" && fail 'malformed import accepted'
[[ $P_PATH[1] == "$saved" ]] || fail 'failed import changed state'
_projects_all_roots() { _P_ROOTS=("$local_root" "$fixture/missing"); }
projects_scan_all || fail 'partial scan must succeed'
[[ $P_SCAN_STATUS == partial && $P_SCAN_LIMITED -gt 0 && $#P_SCAN_WARNINGS -gt 0 ]] || fail 'partial scan state'
# Cancellation occurs after private traversal storage exists, before find.
_projects_all_roots() { _P_ROOTS=("$local_root"); }
_projects_process_snapshot() { kill -INT $$; }
TMPDIR=$fixture
projects_scan_all
rc=$?
[[ $rc == 130 && $P_SCAN_STATUS == cancelled ]] || fail 'cancellation status'
leftovers=("$fixture"/maclean-all.*(N))
(( $#leftovers == 0 )) || fail 'cancelled scan leaked traversal storage'
print 'full-scan native fixtures passed' 
