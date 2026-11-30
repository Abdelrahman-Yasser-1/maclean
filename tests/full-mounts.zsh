#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
emulate -R zsh
setopt extended_glob null_glob
repo=${0:A:h:h}
set -- help
source <(sed '/^# ---* main --/,$d' "$repo/maclean")
fixture=$(mktemp -d -t maclean-mounts) || exit 1
fixture=${fixture:A}
trap 'rm -rf -- "$fixture"' EXIT
mkdir "$fixture/Space Volume" "$fixture/Alias Volume"
mount() {
  print -r -- "/dev/fixture on $fixture/Space Volume (apfs, local)"
  print -r -- "/dev/alias on $fixture/Alias Volume (apfs, local)"
}
_projects_identity() {
  case $1 in
    /) REPLY=1:1 ;;
    /System/Volumes/Data) REPLY=2:1 ;;
    "$fixture/Space Volume"|"$fixture/Alias Volume") REPLY=3:1 ;;
    *) return 1 ;;
  esac
}
_projects_all_roots 2>/dev/null || exit 1
(( ${_P_ROOTS[(Ie)$fixture/Space Volume]} )) || { print -u2 'FAIL custom mount missing'; exit 1; }
(( ! ${_P_ROOTS[(Ie)$fixture/Alias Volume]} )) || { print -u2 'FAIL alias counted twice'; exit 1; }
P_SCAN_WARNINGS=() P_SCAN_LIMITED=0
for n in {1..150}; do _projects_all_warning "diagnostic $n" 2>/dev/null; done
(( P_SCAN_LIMITED==150 && ${#P_SCAN_WARNINGS}<=101 )) || exit 1
print 'Mounted volume and warning-limit fixtures passed'
