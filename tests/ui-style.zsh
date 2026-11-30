#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Rendering contracts: palette neutrality, glyph widths, row states, badges and
# the hitboxes of the rendered shell (tabs, rows, chips, hints; never y).
emulate -R zsh
setopt pipefail
root=${0:A:h:h}
fixture=$(mktemp -d -t maclean-ui)
trap 'rm -rf "$fixture"' EXIT
export HOME=$fixture XDG_CONFIG_HOME=$fixture/config NO_COLOR=1
source <(sed '/^# ---* main --/,$d' "$root/maclean")
fail=0; checks=0
expect() { (( checks++ )); if ! eval "$2"; then print -u2 -- "FAIL: $1"; (( fail++ )); fi; }
expect 'NO_COLOR leaves palette empty' '[[ -z $B$D$C$G$Y$R$N$RV ]]'
PLAIN=1; unset NO_COLOR; ui_colors
expect '--no-color leaves palette empty' '[[ -z $B$D$C$G$Y$R$N$RV ]]'
expect 'six screens' '[[ ${#SCREENS} == 6 && $SCREENS[1] == Overview && $SCREENS[2] == "Clean up" && $SCREENS[3] == Certificates && $SCREENS[4] == History && $SCREENS[5] == Settings && $SCREENS[6] == About ]]'
expect 'no sidebar or blue left' '(( ! $+functions[ui_nav_icon] && ! $+functions[dashboard_render] && ! $+functions[mouse_buttons] )) && [[ -z ${UI_BLUE:-} ]]'
UI_ASCII=1
ui_icon cursor; expect 'ASCII cursor' '[[ $REPLY == ">" ]]'
ui_icon selected; expect 'ASCII selection' '[[ $REPLY == x ]]'
ui_icon unavailable; expect 'ASCII unavailable box' '[[ $REPLY == "-" ]]'
ui_icon fill; expect 'ASCII bar fill' '[[ $REPLY == "#" ]]'
ui_icon rule; expect 'ASCII rule' '[[ $REPLY == "-" ]]'
ui_icon collapsed; expect 'ASCII collapsed group' '[[ $REPLY == "+" ]]'
UI_ASCII=0
for glyph_name in cursor selected unavailable ok error fill track rule collapsed divider dot caret clear; do
  ui_icon $glyph_name; glyph=$REPLY; picker_clip 1 "$glyph"
  expect "unicode $glyph_name fits one cell" '[[ $REPLY == $glyph ]]'
done

# A fixture list: caches, a leftover, two projects (one blocked) and profiles.
target Xcode derived "DerivedData" "/fixture/d" : "" "next build starts from scratch"
target Xcode derived-old "DerivedData, old" "" : "" "" 'print 1'
target Simulators sim-erase "Erase all simulators" "/fixture/s" : "" "wipes apps"
add_leftover "$L/Application Support/OldEditor"
T_KB=(4000 2000 3000 5000); T_SEL=(0 0 0 0)
CAREFUL+=(sim-erase)
build_rows
P_PATH=(/fixture/alpha /fixture/beta) P_NAME=(alpha beta) P_DEP=(/fixture/alpha/node_modules /fixture/beta/node_modules)
P_KB=(2048 3072) P_ELIGIBLE=(1 0) P_PROTECTED=(no yes) P_PROCESS=(clear clear) P_GIT=(clean clean) P_WORKSPACE=(none none)
P_REASON=('inactive by observed evidence; explicit review required' 'protected project path') P_RESTORE=('npm ci' 'npm ci') P_MANAGER=(npm npm)
P_SCAN_MODE=configured P_SELECTED=()
PROF_PATH=(/p/a.mobileprovision /p/b.mobileprovision) PROF_NAME=('Old App' 'Live App') PROF_STATUS=(expired ok)
PROF_KB=(16 20) PROF_EXPIRES=(1 4102444800) PROF_HINT=('Expired.' '') PROF_APPID=(T.com.a T.com.b) PROF_UUID=(A B) PROF_MINE=(1 1)
CERT_SHA1=(AA) CERT_NAME=('Apple Development: Jane (T1)') CERT_STATUS=(expired) CERT_EXPIRES=(1) CERT_TEAM=(T1) CERT_HINT=('Make a new one.') CERT_KIND=('Apple Development') CERT_KEY=(1)
DISK_FREE=1048576 DISK_TOTAL=4194304 SCREEN=2 CUR=1 OFF=0 P_FILTER=all MAXKB=5000
screen_size() { W=${width:-100}; H=${height:-30}; frame_area; }
paint() { frame=("$@"); }
UI_MOUSE=1 UI_ASCII=1
B=$'\e[1m'; C=$'\e[36m'; G=$'\e[32m'; Y=$'\e[33m'; R=$'\e[31m'; D=$'\e[2m'; N=$'\e[0m'; RV=$'\e[7m'
line_with() { local l; for l in "${frame[@]}"; do [[ $l == *$1* ]] && { REPLY=$l; return 0; }; done; REPLY=; return 1; }
# Decoration must preserve content, wrapping, pagination and hitboxes. Capture
# the content passed to paint, before it adds the mascot's own cells.
mascot_content_contract() {
  local saved_paint=$functions[paint] saved_read=$functions[read_key]
  local saved_enabled=$functions[mascot_enabled]
  local width height=30 SCREEN MASCOT=0 NO_MASCOT_OPT=0 MACLEAN_NO_MASCOT=0
  local PAGES_KIND= REVIEW_GO='y Clean up' QUIT=0 CERT_CUR=1 CERT_OFF=0
  local -a T_SEL=(1 0 1 1) P_SELECTED=(1) PROF_SEL=(1)
  local -a captured baseline baseline_hits captured_hits
  local renderer setting
  # This suite captures frames without a terminal; exercise both settings
  # while keeping mascot placement and rendering real.
  mascot_enabled() { (( MASCOT )); }
  paint() {
    frame=("$@")
    captured+=("${(F)frame}")
    captured_hits+=("${(F)UI_MOUSE_HITS}")
  }
  read_key() {
    KEY=esc
    (( last < ${#lines} )) && KEY=pgdn
    return 0
  }
  for width in 80 100 110 130 150; do
    for renderer in overview certificates review; do
      for setting in 0 1; do
        MASCOT=$setting captured=() captured_hits=()
        case $renderer in
          overview) SCREEN=1 height=30; overview_render ;;
          certificates) SCREEN=3 height=30 CERT_OFF=0; cert_render ;;
          review) SCREEN=2 height=20; picker_pages review 'Review cleanup' @review_src ;;
        esac
        if (( ! setting )); then
          baseline=("${captured[@]}") baseline_hits=("${captured_hits[@]}")
        else
          expect "$renderer preserves all content at $width with mascot on" '[[ ${(F)captured} == ${(F)baseline} ]]'
          expect "$renderer preserves hitboxes at $width with mascot on" '[[ ${(F)captured_hits} == ${(F)baseline_hits} ]]'
          if [[ $renderer == review ]]; then
            expect "review comparison covers multiple pages at $width" '(( ${#captured} > 1 ))'
          elif [[ $renderer == overview && $width == 150 ]]; then
            expect 'mascot still fits beside wide Overview content' '(( M_VISIBLE ))'
          elif [[ $renderer == certificates && $width == 110 ]]; then
            expect 'certificate headings keep Team at 110 columns' 'line_with Name && [[ $REPLY == *Name*Team*Expires*Status* ]]'
            expect 'mascot yields to certificate list at 110 columns' '(( ! M_VISIBLE ))'
          fi
        fi
      done
    done
  done
  functions[paint]=$saved_paint
  functions[read_key]=$saved_read
  functions[mascot_enabled]=$saved_enabled
}
mascot_content_contract
clean_render
expect 'tab row shows the current tab in reverse video' '[[ ${frame[1]} == *$RV*"Clean up"* ]]'
expect 'tabs are mouse targets' '[[ ${(F)UI_MOUSE_HITS} == *" screen:1"* && ${(F)UI_MOUSE_HITS} == *" screen:5"* && ${(F)UI_MOUSE_HITS} == *" screen:6"* ]]'
expect 'filter chips are mouse targets' '[[ ${(F)UI_MOUSE_HITS} == *" filter:projects"* && ${(F)UI_MOUSE_HITS} == *" filter:profiles"* ]]'
expect 'status hints are mouse targets' '[[ ${(F)UI_MOUSE_HITS} == *" enter"* && ${(F)UI_MOUSE_HITS} == *" q"* ]]'
expect 'cleanup chips and groups name node_modules' '[[ ${(F)frame} == *"node_modules 2"* && ${(F)frame} != *"Projects 2"* ]]'
details_pairs p:1
expect 'dependency details name the kind' '[[ $DP_KIND == node_modules ]]'
overview_sample
expect 'Overview counts owning projects explicitly' '[[ ${(F)OV_LOOK} == *"node_modules in 2 projects, 5 MB"* ]]'
expect 'no ID column' '[[ ${(F)frame} != *derived-old* ]]'
line_with 'Erase all simulators'
expect 'careful rows say they delete data' '[[ $REPLY == *"! Deletes data"* ]]'
line_with OldEditor
expect 'leftover rows name the folder and say Trash' '[[ $REPLY == *"OldEditor"*"Application Support"* && $REPLY == *"Moves to Trash"* ]]'
line_with alpha
expect 'eligible project can be reinstalled later' '[[ $REPLY == *"Reinstall later"* ]]'
line_with beta
expect 'protected project shows why, in yellow, unselectable' '[[ $REPLY == *"! Protected"* && $REPLY == *$Y* && $REPLY == *"[-]"* ]]'
line_with 'Old App'
expect 'stale profile joins the list and moves to Trash' '[[ $REPLY == *"Moves to Trash"* ]]'
expect 'working profile is not offered for cleanup' '! line_with "Live App"'
sel_toggle c:1
clean_render
line_with 'DerivedData, old'
expect 'covered child is shown as included, not selectable' '[[ $REPLY == *"Included above"* && $REPLY == *"[-]"* ]]'
expect 'selected row shows its marker in green' '[[ ${(F)frame} == *$G"[x]"*DerivedData* ]]'
expect 'status bar shows the running total' '[[ ${frame[-1]} == *"1 selected | about 4 MB"* ]]'
sel_toggle c:3; CUR=3; clean_render
line_with 'Erase all simulators'
expect 'focused selected careful row stays yellow and bold' '[[ $REPLY == *$Y$B"Erase all simulators"* ]]'
expect 'blocked project cannot be selected' '! sel_toggle p:2 && [[ $MSG == *"beta can"*"t be removed"* ]]'
expect 'projects are cleaned one at a time' 'sel_toggle p:1 && (( P_SELECTED[1] == 1 ))'
expect 'certificates are never selectable' '! sel_toggle k:1 && [[ $MSG == *"never removes certificates"* ]]'
expect 'working profiles are never selectable' '! sel_toggle r:2'
expect 'mouse never approves deletion' '[[ ${(F)UI_MOUSE_HITS} != *" DELETE"* && ${(F)UI_MOUSE_HITS} != *" y"* && ${(F)UI_MOUSE_HITS} != *" Y"* ]]'
UI_MOUSE_HITS=(); mouse_hit 1 1 5 1 y; mouse_hit 1 1 5 1 Y
expect 'y can never become a hitbox' '(( ${#UI_MOUSE_HITS} == 0 ))'
P_FILTER=projects; width=52; clean_render
expect 'narrow node_modules filter keeps Search entire Mac visible and clickable' '[[ ${(F)frame} == *"Search entire Mac"* && ${(F)UI_MOUSE_HITS} == *" m"* ]]'
P_FILTER=all
for width in 150 100 80 60 45; do
  for SCREEN in 1 2 3 4 5 6; do
    tui_render
    wide=0; for l in "${frame[@]}"; do ui_text "${l//$'\e'\[[0-9;]#m/}"; (( ${(m)#REPLY} > width )) && wide=1; done
    expect "screen $SCREEN fits $width columns" '(( ! wide && ${#frame} <= 30 ))'
  done
done
# Every tab has a complete, distinct hitbox, including the sixth tab.
DRY=0
for (( width=52; width<=150; width++ )); do
  for SCREEN in 1 2 3 4 5 6; do
    shell_begin; shell_header
    for tab in 1 2 3 4 5 6; do
      hit=
      for box in "${UI_MOUSE_HITS[@]}"; do
        parts=(${=box})
        [[ ${parts[5]} == screen:$tab ]] && { hit=$box; break; }
      done
      parts=(${=hit})
      expect "tab $tab is clickable at $width on screen $SCREEN" '[[ -n $hit ]] && (( parts[1] <= parts[3] && parts[3] <= width ))'
    done
  done
done
width=52; SCREEN=2; tui_render
for label in '1 Overview' '2 Clean' '3 Certs' '4 Hist' '5 Set' '6 About'; do
  expect "compact header keeps complete $label" '[[ ${frame[1]} == *"$label"* ]]'
done
# Full names take priority over decorative spacing and optional badges.
for DRY in 0 1; do
  for width in 69 78 79 84; do
    (( DRY && width < 79 )) && continue
    for SCREEN in 1 2 3 4 5 6; do
      tui_render
      for label in "${SCREENS[@]}"; do
        expect "full $label fits at $width (dry=$DRY)" '[[ ${frame[1]} == *"$label"* ]]'
      done
    done
  done
done
# Disk bars must shrink with the available width, independently of tab bands.
SCREEN=1; DRY=0; previous=1000
for width in 150 100 80 64 60 50 45 40; do
  tui_render
  line_with '% used'
  plain=${REPLY//$'\e'\[[0-9;]#m/}
  if [[ $plain =~ '([#.]+) +[0-9]+% used' ]]; then
    bar_length=${#match[1]}
    expect "disk bar shrinks at $width columns" '(( bar_length <= previous && (width >= 100 || bar_length < previous) ))'
    previous=$bar_length
  else
    expect "disk bar is visible at $width columns" false
  fi
done
# DRY RUN is a safety signal and wins over optional header content.
DRY=1; DEMO=1
for width in 150 100 80 60 52; do
  for SCREEN in 1 2 3 4 5 6; do
    tui_render
    expect "DRY RUN remains visible at $width on screen $SCREEN" '[[ ${frame[1]} == *"DRY RUN"* ]]'
    ui_text "${frame[1]//$'\e'\[[0-9;]#m/}"
    expect "dry header fits $width columns" '(( ${(m)#REPLY} <= width ))'
    for tab in 1 2 3 4 5 6; do
      expect "dry header keeps tab $tab at $width" '[[ ${(F)UI_MOUSE_HITS} == *" screen:$tab"* ]]'
    done
  done
done
DRY=0; DEMO=0
width=100
mkdir -p ${HISTORY_FILE:h}
today=$(date '+%Y-%m-%d')
print -r -- "2020-03-04 09:40	leftover	Application Support/OldEditor	928 MB
2020-03-04 09:41	project-dependencies	$HOME/Projects/old-site	412 MB
$today 14:02	yarn	Yarn cache	16.3 GB
$today 14:02	npm	npm cache	failed" > $HISTORY_FILE
SCREEN=4; tui_render
expect 'history totals what was freed' '[[ ${(F)frame} == *"Freed 17.6 GB in 3 cleanups since 4 Mar 2020"* ]]'
expect 'history groups by time, newest first, and flags failures' '[[ ${(F)frame} == *"Today 14:02"*"npm cache"*failed*"Yarn cache"*"16.3 GB"* ]]'
expect 'history names project folders and Trash moves' '[[ ${(F)frame} == *"node_modules in ~/Projects/old-site"* && ${(F)frame} == *"OldEditor -> Trash"* ]]'
rm -f $HISTORY_FILE
SCREEN=4; tui_render
expect 'empty history says so' '[[ ${(F)frame} == *"Nothing cleaned yet"* ]]'
SCREEN=5; DRY=0; SET_CUR=1; tui_render
expect 'settings show values in words' '[[ ${(F)frame} == *"Dry run"*Off* && ${(F)frame} == *"How deep"*"folders"* && ${(F)frame} == *"Automatic cleanup"*Off* ]]'
KEY=enter; settings_key
expect 'enter saves dry run' '(( DRY == 1 )) && [[ $MSG == "Saved." && $(<$SETTINGS_FILE) == *"dry_run = on"* ]]'
tui_render
expect 'header shows the dry run badge' '[[ ${frame[1]} == *"DRY RUN"* ]]'
KEY=enter; settings_key; MSG=
SCREEN=3; tui_render
expect 'certificates show what to do and never offer removal' '[[ ${(F)frame} == *"What to do"* && ${(F)frame} == *"never removes them"* ]]'
NO_COLOR=1; ui_colors; UI_ASCII=1
for SCREEN in 1 2 3 4 5 6; do
  tui_render
  expect "plain screen $SCREEN carries no color escapes" '[[ ${(F)frame} != *$'"'"'\e'"'"'* ]]'
  expect "ASCII screen $SCREEN carries no unicode" '[[ ${(F)frame} != *[^[:ascii:]]* ]]'
done
SCREEN=2; tui_render
expect 'NO_COLOR current tab uses brackets' '[[ ${frame[1]} == *"[Clean up]"* ]]'
# Header: DEMO goes before free space, and separators are real dots.
width=94; height=30; DEMO=1; SCREEN=2; tui_render
expect 'header keeps free space, drops DEMO first' '[[ ${frame[1]} == *"1.0 GB free"* && ${frame[1]} != *DEMO* ]]'
width=150; tui_render
expect 'wide header shows both, joined by a real separator' '[[ ${frame[1]} == *"1.0 GB free | DEMO"* && ${(F)frame} != *'"'"'$dot'"'"'* ]]'
DEMO=0
width=60; SCREEN=1; tui_render
expect 'narrow Overview categories keep units and real separators' '[[ ${(F)frame} == *"    Xcode 4 MB"* && ${(F)frame} != *'"'"'$dot'"'"'* ]]'
# The selection total wins over optional hints and names unmeasured items.
sel_clear; T_KB[2]=-1; T_SEL[2]=1; T_SEL[4]=1; width=100; SCREEN=2; tui_render
expect 'status bar shows the whole total' '[[ ${frame[-1]} == *"2 selected | about 5 MB + 1 not measured"* ]]'
T_KB[2]=2000; T_SEL=(0 0 0 0)
# Settings: saved wording and a gap between value and note.
PROJECT_SCAN_ROOTS=("$HOME/Projects/a-long-folder-name"); width=104; SCREEN=5; tui_render
expect 'settings say changes are saved' '[[ ${(F)frame} == *"Changes are saved in"* ]]'
line_with 'Folders to scan'
expect 'settings value never runs into its note' '[[ $REPLY == *"name  Where maclean looks for node_modules"* ]]'
PROJECT_SCAN_ROOTS=("$HOME/Projects/name|with-pipe"); tui_render
line_with 'Folders to scan'
expect 'literal pipe in folder names stays in the value column' '[[ $REPLY == *"name|with-pipe  Where maclean looks for node_modules"* ]]'
# Certificates below 80 columns keep a date; Overview counts only certificates.
CERTS_WWDR_HINT='Missing the WWDR G4 intermediate.'; CERTS_KEYCHAIN_OK=0
width=60; SCREEN=3; tui_render
line_with 'Apple Development'
expect 'narrow certificate rows keep a short date' '[[ $REPLY == *" Jan 70"* || $REPLY == *[0-9]" "[A-Z][a-z][a-z]" "[0-9][0-9]* ]]'
width=100; SCREEN=1; tui_render
expect 'Overview counts certificates only, intermediates separately' '[[ ${(F)frame} == *"1 signing certificate needs attention"* && ${(F)frame} == *"intermediate certificate is missing"* ]]'
expect 'stale profiles are called expired or replaced' '[[ ${(F)frame} == *"expired or replaced"* ]]'
CERTS_WWDR_HINT=; CERTS_KEYCHAIN_OK=1
# What to do: a long hint wraps to at most 5 lines and ends with a pointer, never mid-sentence.
CERTS_WWDR_HINT="${(l:700::word :)}"; W=90 UI_ASCII=0
cert_todo w:1
expect 'long What to do text is limited to 5 lines' '(( ${#WRAP} == 5 )) && [[ ${WRAP[5]} == *"… (i for details)" ]]'
expect 'truncated What to do line fits the box' '(( ${(m)#WRAP[5]} <= W - 4 ))'
CERTS_WWDR_HINT='Short hint.'; cert_todo w:1
expect 'short What to do text is kept whole' '[[ ${#WRAP} == 1 && ${WRAP[1]} == "Short hint." ]]'
CERTS_WWDR_HINT=; CERTS_KEYCHAIN_OK=1
width=38; tui_render
expect 'tiny window asks for more room' '[[ ${(F)frame} == *"Make the window bigger"* ]]'
saved_read_key=$functions[read_key]
# Settings mutations must finish on Settings after any busy frame.
# Drive the real event loop; only terminal input/output are replaced.
settings_cycle() {
  local SCREEN=5 SET_CUR=${cycle_row:-2} SET_EDIT= SET_LIST= SET_REMOVE= SET_ERROR= SET_INPUT= SET_REPLACE=0 SET_OFF=0
  local QUIT=0 RUN=0 PAGES_KEY= MSG= MSG_STYLE= CONFIRM_TEXT= KEY=
  local -a keys=("$@" q)
  read_key() { KEY=$keys[1]; shift keys; }
  tui_loop
}
saved_paint=$functions[paint]
paint() {
  frame=("$@")
  [[ ${(F)frame} == *'Updating '* || ${(F)frame} == *'Checking your keychain'* ]] && { (( busy_frames++ )); return 0; }
  if [[ -n $SET_LIST ]]; then
    [[ ${(F)frame} == *'Folders to scan'* ]] || (( missing_settings_frames++ ))
  else
    [[ ${(F)frame} == *'Age for "not used" items'* ]] || (( missing_settings_frames++ ))
  fi
}
unsetopt bgnice
width=150 DEMO=1 AGE_DAYS=30 missing_settings_frames=0 busy_frames=0
tui_measure; tui_scan_projects
settings_cycle right
expect 'age preset ends with message and settings hints' '[[ ${frame[-1]} == *"Demo mode: not saved."*"x Reset"*"q Quit"* ]]'
expect 'age preset leaves only Settings or explicit busy frames' '(( missing_settings_frames == 0 ))'
missing_settings_frames=0
settings_cycle enter 2 1 enter
expect 'age editor saves 21 with message and settings hints' '(( AGE_DAYS == 21 )) && [[ ${frame[-1]} == *"Demo mode: not saved."*"x Reset"*"q Quit"* ]]'
expect 'age editor never leaves a hintless refresh frame' '(( missing_settings_frames == 0 ))'
missing_settings_frames=0
settings_cycle x
expect 'demo reset restores baseline on screen with feedback' '(( AGE_DAYS == 30 )) && [[ ${(F)frame} == *"30 days"* && ${frame[-1]} == *"Demo mode: not saved."* ]]'
expect 'demo reset leaves only Settings or explicit busy frames' '(( missing_settings_frames == 0 ))'
# A config.zsh baseline also wins over a demo edit when reset.
SET_BASE[age_days]=45 SET_BASE_SOURCE[age_days]=config.zsh
settings_cycle x
expect 'demo reset restores custom config baseline' '(( AGE_DAYS == 45 )) && [[ ${(F)frame} == *"45 days"* && ${frame[-1]} == *"Demo mode: not saved."* ]]'
SET_BASE[age_days]=30 SET_BASE_SOURCE[age_days]=default
mkdir -p "$HOME/Projects" "$HOME/Work"
PROJECT_SCAN_ROOTS=("$HOME/Projects")
missing_settings_frames=0 cycle_row=7
settings_cycle enter t '~' / W o r k enter
expect 'folder add ends with feedback and list hints' '[[ ${(F)frame} == *"/Work"* && ${frame[-1]} == *"Demo mode: not saved."*"a Add"*"q Quit"* ]]'
settings_cycle enter j d y
expect 'folder removal ends with feedback and list hints' '[[ ${(F)frame} != *"/Work"* && ${frame[-1]} == *"Demo mode: not saved."*"a Add"*"q Quit"* ]]'
expect 'list mutations never leave hintless refresh frames' '(( missing_settings_frames == 0 ))'
cycle_row=11 missing_settings_frames=0
settings_cycle right
expect 'certificate setting refresh retains settings and feedback' '(( missing_settings_frames == 0 )) && [[ ${frame[-1]} == *"Demo mode: not saved."*"x Reset"*"q Quit"* ]]'
unset cycle_row
saved_size_one=$functions[size_one]
saved_projects_scan=$functions[projects_scan]
# Keep measurement real; replace only external size and project discovery.
size_one() { print -r -- "${T_ID[$1]}" >> "$fixture/measured"; print $AGE_DAYS; }
projects_scan() { print scan >> "$fixture/scanned"; P_PATH=(); }
: > "$fixture/measured"; : > "$fixture/scanned"
DEMO=1 AGE_DAYS=14 busy_frames=0
T_SEL[${T_IDX[derived-old]}]=1
settings_apply_effects age_days
expect 'age only measures age-dependent targets' '[[ ${(j: :)${(f)"$(sort "$fixture/measured")"}} == "derived-old devsupport-old sim-stale" ]]'
expect 'age updates labels and sizes but preserves unrelated sizes' '[[ ${T_LABEL[${T_IDX[derived-old]}]} == *"14 days"* ]] && (( T_KB[${T_IDX[derived-old]}] == 14 && T_KB[${T_IDX[npm]}] == 12793000 ))'
expect 'age skips projects and shows a busy frame' '[[ ! -s "$fixture/scanned" ]] && (( busy_frames > 0 ))'
expect 'age preserves selected targets' '(( T_SEL[${T_IDX[derived-old]}] == 1 ))'
: > "$fixture/measured"; busy_frames=0
settings_apply_effects scan_depth
expect 'project settings only scan projects with feedback' '[[ -s "$fixture/scanned" && ! -s "$fixture/measured" ]] && (( busy_frames > 0 ))'
functions[size_one]=$saved_size_one
functions[projects_scan]=$saved_projects_scan
tui_measure; tui_scan_projects
SCREEN=5 SET_EDIT=age_days SET_LIST= SET_INPUT=0 SET_ERROR= KEY=enter MSG=
settings_editor_key
settings_render; settings_render
expect 'invalid age stays open with yellow validation on the left' '[[ $SET_EDIT == age_days && ${frame[-1]} == *$Y*"whole number"*"enter Save"*"esc Cancel"* ]]'
SET_EDIT= SET_ERROR=
settings_cycle e
expect 'demo open explains what would happen' '[[ ${frame[-1]} == *"Demo mode: would open settings.zsh in your text editor."* ]]'
DEMO=0 AGE_DAYS=21
settings_saved_message age_days
expect 'saved age feedback names the applied value' '[[ $MSG == "Saved: age 21 days." ]]'
DEMO=1 MSG=
functions[paint]=$saved_paint
functions[read_key]=$saved_read_key

# Parse the rendered status line, not just HINTS: any clipped label, missing
# separator or leftover fragment fails even when the whole line fits the window.
status_hints_complete() {
  local line part label i found=0 matched sep=$'\x1f'
  local -a parts
  ui_text "${frame[-1]}"; line=$REPLY
  (( ${(m)#line} <= width )) || return 1
  parts=("${(@ps:\x1f:)${line//[ ][ ]##/$sep}}")
  for part in "${parts[@]}"; do
    [[ -z $part ]] && continue
    matched=0
    for (( i=2; i<=${#HINTS}; i+=2 )); do
      ui_text "${HINTS[i]}"; label=$REPLY
      [[ ${part# } == $label ]] && { matched=1; break; }
    done
    if (( matched )); then (( found++ ))
    elif [[ $part != ' '* ]] || (( found )); then return 1
    fi
  done
  (( found > 0 ))
}
read_key() { KEY=esc; }
sel_all_safe; MSG=; sel_stats
expect 'demo selection exercises 18 items including an unmeasured item' '(( SEL_N == 18 && SEL_UNKNOWN == 1 ))'
for UI_ASCII in 0 1; do
  for width in 150 100 80 70 60 45; do
    for SCREEN in 1 2 3 4 5; do
      SET_EDIT= SET_LIST= SET_REMOVE= MSG=
      tui_render
      expect "screen $SCREEN has complete hints at $width" 'status_hints_complete && [[ ${frame[-1]} == *"? Keys"*"q Quit"* ]]'
    done
    SEARCHING=1 SCREEN=2; tui_render
    expect "search editor pins Search and Cancel at $width" 'status_hints_complete && [[ ${frame[-1]} == *"enter Search"*"esc Cancel"* ]]'
    SEARCHING=0
    tui_profile
    expect "profile picker pins Add and Cancel at $width" 'status_hints_complete && [[ ${frame[-1]} == *"enter Add to selection"*"esc Cancel"* ]]'
    SCREEN=5 SET_CUR=2 SET_EDIT=age_days SET_INPUT=21 MSG=
    tui_render
    expect "number editor keeps Save and Cancel at $width" '[[ ${frame[-1]} == *"enter Save"*"esc Cancel"* ]] && status_hints_complete'
    SET_EDIT= SET_LIST=scan_root; tui_render
    expect "folder list has complete hints at $width" 'status_hints_complete'
    SET_EDIT=list; tui_render
    expect "folder add keeps Save and Cancel at $width" '[[ ${frame[-1]} == *"enter Save"*"esc Cancel"* ]] && status_hints_complete'
    SET_EDIT= SET_REMOVE=$HOME/Projects; tui_render
    expect "folder removal pins Yes and Cancel at $width" '[[ ${frame[-1]} == *"y Yes"*"esc Cancel"* ]] && status_hints_complete'
    SET_REMOVE= SET_LIST= CONFIRM_TEXT='Change the schedule?'; tui_render
    expect "settings confirmation pins Yes and No at $width" '[[ ${frame[-1]} == *"y Yes"*"esc No"* ]] && status_hints_complete'
    CONFIRM_TEXT=
    picker_pages review 'Review cleanup' @review_src
    expect "review has complete hints at $width" 'status_hints_complete && [[ ${frame[-1]} == *"esc Back to list"* ]]'
    functions[original_mouse_hit]=$functions[mouse_hit]
    hint_hit_actions=()
    mouse_hit() { [[ $2 == $H ]] && hint_hit_actions+=("$5"); original_mouse_hit "$@"; }
    review_keys=(G esc)
    read_key() { KEY=$review_keys[1]; shift review_keys; }
    picker_pages review 'Review cleanup' @review_src
    expect "final review has no y hitbox at $width" '[[ ${(F)UI_MOUSE_HITS} != *" y"* && ${(F)UI_MOUSE_HITS} != *" Y"* ]]'
    expect "final review skips y hit testing at $width" '(( ! ${hint_hit_actions[(Ie)y]} && ! ${hint_hit_actions[(Ie)Y]} ))'
    expect "final review pins confirmation and cancellation at $width" 'status_hints_complete && [[ ${frame[-1]} == *"y Clean up"*"esc Cancel"* ]]'
    functions[mouse_hit]=$functions[original_mouse_hit]
    read_key() { KEY=esc; }
    picker_pages help Keys 'Keyboard help'
    expect "help has complete hints at $width" 'status_hints_complete && [[ ${frame[-1]} == *"esc Close"*"q Quit"* ]]'
  done
done
width=45 SCREEN=5 SET_EDIT=age_days SET_INPUT=21 MSG='A long validation message that must yield to essential editor keys.'
tui_render
expect 'long error messages yield to Save and Cancel' '[[ ${frame[-1]} == *"enter Save"*"esc Cancel"* ]] && status_hints_complete'
shell_begin
STATUS_LEFT='Some selection'
HINTS=(a 'a A very long optional action' b 'b Short' '?' '? Keys' q 'q Quit')
shell_paint
expect 'optional hints are dropped from the right as whole labels' '[[ ${frame[-1]} != *"b Short"* && ${frame[-1]} == *"? Keys"*"q Quit"* ]] && status_hints_complete'
# ASCII fallback expands arrow glyphs; budget their rendered width before
# deciding which full labels fit, or the final pinned label gets clipped.
UI_ASCII=1; sel_clear; shell_begin
HINTS=(right '→ → Presets' enter 'enter Save' '?' '? Keys' q 'q Quit')
shell_paint
expect 'ASCII expansion cannot clip the final pinned hint' 'status_hints_complete && [[ ${frame[-1]} == *"? Keys"*"q Quit"* ]]'
functions[read_key]=$saved_read_key
SET_EDIT= SET_LIST= SET_REMOVE= CONFIRM_TEXT= DEMO=0

print "$((checks-fail)) UI style checks passed; $fail failed"
(( fail == 0 ))
