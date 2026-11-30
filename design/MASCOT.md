# Maclean mascot — round 4

Source of truth: [reference-2.png](reference-2.png), especially the large top-right mascot.
Standalone preview only; no changes to `maclean`.

## Character

Two rounded mint humps meet at an M valley. The cheeks bulge at eye level and
curve into a broad, nearly flat rounded bottom. Short hands overlap the sides;
two small rounded feet sit below. Thin outward-leaning antennae have dot tips.

All showcase concepts use 9×9 white sockets containing filled 7×7 dark teal
irises (row widths 3, 5, 7, 7, 7, 5, 3), a 2×2 upper-left white reflection and
one interior lower-right glint. Short curved brows sit two clear pixels above
the sockets. Large uses 7×7 sockets and 5×5 irises to fit its smaller canvas.
Scanning moves the iris and both highlights together inside the fixed socket.
Blinking replaces the eye with a single line and end lashes.

| Concept | Treatment |
| --- | --- |
| A — Faithful | Light crescents follow both upper-left hump contours; mint center; 2–3 pixel teal lower/right contour band |
| B — Graphic | Thick teal outline around mint body and attached hands/feet |
| C — Iconic | Flat mint silhouette with the same round eyes and appendages |

| Size | Pixel canvas | Terminal cells | Detail |
| --- | --- | --- | --- |
| Showcase | 40×32 | 40×16 | Full eyes, brows, curved shading, broom and dust |
| Large | 26×20 | 26×10 | Smaller round eyes, broom and dust |
| Compact | 14×10 | 14×5 | Thin antenna stems, small dot tips, 3×3 highlighted eyes, smile, rounded base and tiny feet |
| Inline | 6×4 | 6×2 | Two antenna dots, humps/dip, two dark eye pixels, rounded base; shown beside `Cleaning… 42%` |

Compact retains A shading, B outlining and C flat color. Inline abbreviates the
character within four pixel rows; cleaning pulses its bottom pixel. Use compact
or larger when the broom must convey the action.

## Motion and rendering

Eight poses per concept/size/state give **288 frames**. Idle has a small shoulder
rise and brief blink during a three-second loop. Scanning alternates left,
center and right gaze. Cleaning pivots a roughly ten-pixel handle in the right
hand across four positions. The six-pixel fan uses three bristle shades.
Showcase emits six staggered particle lifecycles (five at large); they travel
right/up from their birth position and fade white → gray → dark gray → absent
in the dark palette. The light palette fades toward the light background.
Compact abbreviates the broom and dust to fit.

The zsh preview generates semantic pixel maps once, then packs each pair of
vertical pixels into a half-block with independent foreground/background ink.
The runtime renderer does not interpret geometry or spawn subprocesses.
`--check` validates every frame's cell dimensions, both pixel maps, known color
roles, motion between key poses and the fixed large/showcase antenna band.

## Interactive preview

```sh
env -u NO_COLOR zsh design/mascot-preview.zsh --concept all --size showcase --theme dark --color truecolor
```

| Key | Action |
| --- | --- |
| ← / → | Previous / next state: idle, scanning, cleaning |
| ↑ / ↓ | Next / previous size: inline, compact, large, showcase |
| a / b / c or 1 / 2 / 3 | Select concept |
| t | Toggle dark / light ink palette |
| m | Cycle truecolor / 256 / 16 / mono |
| space | Pause / resume animation and paging |
| q | Quit |

Current choices, controls, pause state and page are shown beneath the art.
`all` selections tile and page in the available area. An arrow selects one
size or state from that collection. Larger sizes that cannot fit are skipped
when selected interactively; an oversized initial selection gives a clear error.
At narrow widths the status text is clipped to prevent wrapping.

The preview reserves rows once and repaints in place with cursor movement and
line erasure; it never clears the whole screen per frame. Cursor and colors
are restored on exit, q, Ctrl-C, termination and errors. Rerun after resizing
if the current terminal no longer fits the selection. `--seconds` stops by
wall-clock time, including while paused. `--fps` controls repaint frequency;
idle blinking retains its three-second cadence.

All existing flags remain available, including `--frames`, `--check`, `--ascii`,
`--mono`, `--seconds`, detection and `all`. Redirected output defaults to a
labeled static dump. For a full library:

```sh
zsh -n design/mascot-preview.zsh
zsh design/mascot-preview.zsh --check
zsh design/mascot-preview.zsh --ascii --check
zsh design/mascot-preview.zsh --concept all --size all --state all --frames --color truecolor
```

## Round 4 evidence

[Dark pixel grid](previews/round4-dark-grid.png) and
[light pixel grid](previews/round4-light-grid.png) decode the exact truecolor
`--frames` output. Rows show showcase idle, showcase cleaning, large idle,
compact idle and inline idle; columns show A, B and C. These are pixel-grid
visualizations, not terminal screenshots. [Annotated comparison](previews/round4-comparison.png) shows scanning, blinking,
four sweep positions and inline beside status text. Complete static libraries:
[dark](previews/round4-dark.ansi), [light](previews/round4-light.ansi).

VHS tapes with quoted absolute screenshot paths are saved in
`/private/tmp/claude-501/-Users-ayasser/8d15f9b5-36c4-4c8b-8736-e2c209ef4144/scratchpad/mascot5/`.
VHS crashed allocating its local port in this sandbox, so inspection used the
review's truecolor frame fallback. Genuine PTY recordings preserve terminal
colors, cursor movement and status text:

| Size | Dark | Light |
| --- | --- | --- |
| Showcase | [recording](previews/round4-showcase-dark.ansi) | [recording](previews/round4-showcase-light.ansi) |
| Large | [recording](previews/round4-large-dark.ansi) | [recording](previews/round4-large-light.ansi) |
| Compact | [recording](previews/round4-compact-dark.ansi) | [recording](previews/round4-compact-light.ansi) |
| Inline beside text | [recording](previews/round4-inline-dark.ansi) | [recording](previews/round4-inline-light.ansi) |

[Controls recording](previews/round4-controls.ansi) and
[validation results](previews/round4-validation.txt) cover tooling compatibility.
Recordings are raw terminal output, not timed video.

## Palette and compatibility

Dark: mint `#B7E5CD`, teal `#5CB2A4`, edge `#418F89`, highlight `#DEF5E0`,
dark teal facial ink `#09373C`, warm eye white `#F1F8E8`. Light uses mint
`#9AD1B8`, shadow `#3C8F83` and edge `#1B6763`. Theme toggling chooses ink
contrast; it leaves the actual terminal background under the user's control.

Truecolor, xterm-256, ANSI-16, monochrome and ASCII remain available. `NO_COLOR`
(including empty) overrides explicit and interactive color selection. Auto color
uses `COLORTERM`, then terminfo depth. Auto theme uses `COLORFGBG` 7/15 as light,
otherwise dark. Use a monospace font with contiguous half-blocks and normal line
spacing, such as Menlo, SF Mono or DejaVu Sans Mono.
