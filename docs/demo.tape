# Records docs/demo.gif. Run from the repository root:  vhs docs/demo.tape
# Part 1 shows the real loading screen (with the animated mascot) in a throwaway
# HOME, with tests/sandbox-bin first on PATH so no system tool can run, and two
# sample targets that only take a few seconds to measure.
# Part 2 uses MACLEAN_DEMO=1: made-up sizes, and cleaning changes nothing.

Output docs/demo.gif

Set Shell "bash"
Set FontSize 15
Set Width 1240
Set Height 760
Set Padding 20
Set TypingSpeed 60ms
Set Theme "Builtin Dark"

Hide
Type "source docs/demo-env.sh; unset MACLEAN_DEMO; export PATH=$PWD/tests/sandbox-bin:$PATH MACLEAN_NO_RESIZE=1 COLORTERM=truecolor MACLEAN_SECURITY=/usr/bin/false MACLEAN_OPENSSL=/usr/bin/false MACLEAN_CODESIGN=/usr/bin/false PS1='$ '"
Enter
Type "mkdir -p $XDG_CONFIG_HOME/maclean; printf 'setup_done = on\n' > $XDG_CONFIG_HOME/maclean/settings.zsh"
Enter
Type `printf '%s\n' "target Demo sample-one 'Sample cache' '' true '' '' 'sleep 2.5; print 2048'" "target Demo sample-two 'Another sample cache' '' true '' '' 'sleep 3; print 4096'" > $XDG_CONFIG_HOME/maclean/targets.zsh; clear`
Enter
Sleep 1s
Show

# loading: the mascot wakes up, scans and thinks while maclean measures
Type "maclean"
Enter
Sleep 6s
Type "q"
Sleep 300ms

Hide
Type "export MACLEAN_DEMO=1; clear"
Enter
Sleep 500ms
Show

# overview with the mascot in the corner
Type "maclean"
Enter
Sleep 3.5s

# pick three caches, review, approve: the mascot sweeps while cleaning
Type "2"
Sleep 1.2s
Space
Down@250ms 2
Space
Down@250ms 2
Space
Sleep 1.2s
Enter
Sleep 2s
Type "y"
Sleep 5s
Enter
Sleep 2s

# code signing health and about
Type "3"
Sleep 2s
Type "6"
Sleep 3s
Type "q"
Sleep 1.5s
