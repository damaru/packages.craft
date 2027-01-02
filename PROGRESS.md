# TUI Port — Progress Checklist

Machine-readable tracker (the session todo tool is malfunctioning; this file is
the source of truth for task state). Updated after every agent validation.

Status: `[x]` done+validated · `[~]` agent in flight · `[ ]` pending

## Phase 1 — Style, theme, engine types
- [x] P1.1 style.blood completion (Box/Scroll/Overlay, to_term/to_text, border.craft) — demo PASS
- [x] P1.2 theme.blood + color.blood (src/theme.craft, ColorDepth/Ground) — demo PASS, lib tests 4/4
- [x] P1.3 engine/packed.blood → src/engine/packed.craft — demo PASS (sizeof 16/alignof 4 verified), lib tests 4/4
- [x] P1.4 engine/slab.blood → src/engine/slab.craft — demo PASS, lib tests 4/4, regression green

## Phase 2 — Terminal foundation parity
- [~] P2.1 terminal cell.blood + subcell.blood (spawning)
- [ ] P2.2 grid.blood (Blood-API grid)
- [ ] P2.3 draw.blood
- [ ] P2.4 sanitize.blood

## Phase 3 — Text and measurement
- [ ] P3.1 spec.blood + measure.blood
- [ ] P3.2 text.blood
- [ ] P3.3 rich_text.blood part 1
- [ ] P3.4 rich_text.blood part 2
- [ ] P3.5 bidi.blood
- [ ] P3.6 engine/metrics.blood

## Phase 4 — Layout engine
- [ ] P4.1 flex.blood
- [ ] P4.2 measure.blood
- [ ] P4.3 place.blood

## Phase 5 — Rasterizer
- [ ] P5.1 scratch.blood
- [ ] P5.2 engine/text.blood
- [ ] P5.3 engine/widgets.blood
- [ ] P5.4 raster.blood
- [ ] P5.5 surface.blood
- [ ] P5.6 canvas.blood

## Phase 6 — Input pipeline
- [ ] P6.1 input/escape.blood
- [ ] P6.2 input/stream.blood
- [ ] P6.3 input/replies.blood + input.blood

## Phase 7 — Interaction
- [ ] P7.1 engine/hit.blood
- [ ] P7.2 engine/focus.blood

## Phase 8 — View builder
- [ ] P8.1 view.blood part 1
- [ ] P8.2 view.blood part 2
- [ ] P8.3 leaves.blood

## Phase 9 — Runtime
- [ ] P9.1 engine/host.blood
- [ ] P9.2 runtime.blood
- [ ] P9.3 engine/settle.blood
- [ ] P9.4 harness.blood

## Phase 10 — Widgets
- [ ] P10.1 input.blood (text input)
- [ ] P10.2 commands.blood
- [ ] P10.3 vlist.blood

## Phase 11 — Kit
- [ ] P11.1 chrome.blood
- [ ] P11.2 dialog.blood
- [ ] P11.3 feedback.blood
- [ ] P11.4 table.blood

## Phase 12 — Terminal deepening
- [ ] P12.1 screen.blood
- [ ] P12.2 scroll + split_scrollback
- [ ] P12.3 encode.blood (full)
- [ ] P12.4 color_caps + caps_replies
- [ ] P12.5 wake.blood
- [ ] P12.6 host.blood (full)

## Phase 13 — Integration and test parity
- [ ] P13.1 full tui-library app demo
- [ ] P13.2 layout_tests port
- [ ] P13.3 runtime + focus tests port
- [ ] P13.4 paint/vlist/input/widget tests port
- [ ] P13.5 win_console skip decision

## Log
- P1.1 validated: demo builds+PASS, border.craft added, regression green.
- P1.2 validated: demo builds+PASS (light truecolor SGR correct), lib.craft
  tests 4/4, demo.craft regression green. Deviations: local ColorDepth,
  minimal Ground (full OKLCH detection → P12.4).
## Workflow update
- Phase-boundary demo upgrades added (P1.D..P12.D): after each phase
  validates, demo.craft is upgraded to exercise the new layer before the next
  phase starts. Tracked as the "demo" group in tui-port.json.
