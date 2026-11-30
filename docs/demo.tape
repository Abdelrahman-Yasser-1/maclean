# Records docs/demo.gif. Run from the repository root:  vhs docs/demo.tape
# Source demo-env.sh to isolate project fixtures and history.
# MACLEAN_DEMO=1 shows made-up cache sizes and cleans nothing.
# The default companion animates on Overview; typed cleanup prompts never tick.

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
Sleep 3.5s

# Clean up, filtered to the safe caches
Type "2"
Sleep 1.2s
Type "f"
Sleep 1.5s

# select all safe caches; children already included are skipped
Type "a"
Sleep 2s

# add one item that deletes data by hand
Type "f"
Sleep 1.2s
Down@300ms 1
Space
Sleep 1.5s

# review: grouped by what happens, y only works on the last page
Enter
Sleep 3s
PageDown
Sleep 2s
Escape
Sleep 800ms

# code signing health
Type "3"
Sleep 2.5s
Down@250ms 7
Space
Sleep 2.5s

# about: project links and the author
Type "6"
Sleep 2.5s
Type "q"
Sleep 500ms
