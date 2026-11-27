#!/bin/zsh
# Smoke tests for maclean. They run against a throwaway HOME, so nothing on
# your Mac is touched.   Usage: zsh tests/smoke.sh
emulate -R zsh
setopt pipe_fail

ROOT=${0:A:h:h}
BIN=$ROOT/maclean
FAKE=$(mktemp -d -t maclean-test)
trap 'rm -rf "$FAKE"' EXIT
export HOME=$FAKE NO_COLOR=1
unset XDG_CONFIG_HOME

pass=0 fail=0
ok()   { print "  ✓ $1"; (( pass++ )); }
bad()  { print "  ✗ $1"; (( fail++ )); }
check() { local name=$1; shift; if "$@" >/dev/null 2>&1; then ok "$name"; else bad "$name"; fi; }
mkfile2m() { mkdir -p "${1:h}"; dd if=/dev/zero of="$1" bs=1024 count=2048 2>/dev/null; }

# fake data
mkfile2m "$HOME/Library/Developer/Xcode/DerivedData/App-abc/build.o"
mkfile2m "$HOME/Library/Caches/Yarn/v6/pkg.tgz"
mkfile2m "$HOME/Library/Application Support/zz-gone-app-maclean-test/data.db"

print "maclean smoke tests"
check "syntax"                       zsh -n "$BIN"
check "version"                      zsh -c "'$BIN' version | grep -q '^maclean [0-9]'"
check "help"                         zsh -c "'$BIN' help | grep -q 'Usage'"
check "list shows derived"           zsh -c "'$BIN' list | grep -q derived"
check "scan --json is valid JSON"    zsh -c "'$BIN' scan --json | python3 -I -m json.tool"
check "scan --json finds DerivedData" zsh -c "'$BIN' scan --json | grep -q '\"id\":\"derived\"'"
check "unknown target fails"         zsh -c "! '$BIN' clean no-such-target"
check "unknown option fails"         zsh -c "! '$BIN' --bogus"

"$BIN" clean derived -n >/dev/null 2>&1
check "dry run keeps files"          test -f "$HOME/Library/Developer/Xcode/DerivedData/App-abc/build.o"

"$BIN" clean derived yarn -y >/dev/null 2>&1
check "clean empties DerivedData"    test ! -e "$HOME/Library/Developer/Xcode/DerivedData/App-abc"
check "clean keeps the folder"       test -d "$HOME/Library/Developer/Xcode/DerivedData"
check "clean empties Yarn cache"     test ! -e "$HOME/Library/Caches/Yarn/v6"
check "history records the clean"    grep -q derived "$HOME/.config/maclean/history.log"

check "leftovers finds unknown app"  zsh -c "'$BIN' leftovers | grep -q zz-gone-app-maclean-test"
mkdir -p "$HOME/.config/maclean"; print "zz-gone-app-maclean-test" >> "$HOME/.config/maclean/keep"
check "keep file hides it"           zsh -c "! '$BIN' leftovers | grep -q zz-gone-app-maclean-test"

mkdir -p "$HOME/.config/maclean"
cat > "$HOME/.config/maclean/targets.zsh" <<'EOF'
target "My stuff" my-tmp "My temp folder" "$HOME/my-tmp" 'rm -rf "$HOME/my-tmp/"*'
EOF
mkfile2m "$HOME/my-tmp/junk.bin"
check "custom target is listed"      zsh -c "'$BIN' list | grep -q my-tmp"
"$BIN" clean my-tmp -y >/dev/null 2>&1
check "custom target cleans"         test ! -e "$HOME/my-tmp/junk.bin"

print "\n$pass passed, $fail failed"
(( fail == 0 ))
