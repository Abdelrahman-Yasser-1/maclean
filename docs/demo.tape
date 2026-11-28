# Records docs/demo.gif. Run from the repository root:  vhs docs/demo.tape
# Source demo-env.sh to isolate project fixtures and history.
# MACLEAN_DEMO=1 shows made-up cache sizes and cleans nothing.

Output docs/demo.gif

Set Shell "bash"
Set FontSize 15
Set Width 1180
Set Height 720
Set Padding 20
Set TypingSpeed 60ms
Set Theme "Builtin Dark"

Env MACLEAN_DEMO "1"

Hide
Type "source docs/demo-env.sh; export PS1='$ '; clear"
Enter
Show

Type "maclean"
Sleep 400ms
Enter
Sleep 2.5s

# Smart Scan combines project dependencies with cache targets.
Type "s"
Sleep 2.5s
Space
Sleep 800ms
Enter
Sleep 1.5s
Escape
Sleep 800ms
Escape
Sleep 500ms

# Open cache targets from the dashboard.
Enter
Sleep 800ms

# select every safe cache, then look around
Type "a"
Sleep 1.5s
Down@300ms 6
Sleep 800ms

# start over with a profile instead
Type "n"
Sleep 600ms
Type "p"
Sleep 1.8s
Type "6"
Sleep 1.8s

# add one runtime by hand
Down@300ms 2
Space
Sleep 1.2s

# review, then clean
Enter
Sleep 2.5s
PageDown@350ms 5
Type "y"
Sleep 4.5s
