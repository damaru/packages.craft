# Blood TUI → Craft Port Plan

Goal: a complete, functional Craft equivalent of `refs/blood/pkg/tui` (plus its
`pkg/terminal`, `pkg/ui/tokens`, `pkg/ui/doc`, `pkg/fuzzy` dependencies).
One background subagent per task, tasks executed strictly one at a time.
Every task ships a runnable demo under `examples/tui/demos/`.

## Ground rules (for every agent)

- Read `examples/tui/CONVENTIONS.md` first. Key traps: `box`/`try_box` are Craft
  builtins (never name functions that); `craft check` does NOT catch lowering
  gaps — always verify with `craft build`; generics use parentheses not angle
  brackets; no numeric literal suffixes (use `as`).
- Source of truth: `refs/blood/...`. Do not modify anything under `refs/`.
- Never run `find /` or any full-filesystem search; scope lookups to the repo
  (`refs/blood/...`, `examples/tui/...`, `compiler/...`) or use targeted glob/grep.
- Work only inside `examples/tui/` (src/, packages/, demos/, this plan's Notes).
- Verify every task with: `./compiler/build/craft build <demo> -o /tmp/<name>`
  then run the binary and confirm expected output. `check` alone is not enough.
- Blood test files (`*_tests.blood`) are behavioral references: consult them
  when porting semantics, and mirror key cases in demos/tests.
- Keep public API names as close to Blood as Craft allows; document deviations
  in the task's Notes section below.
- Build order flag: `--os-binding posix` only when the demo touches FFI
  (`packages/terminal/src/host.craft`, `std/poll`).

## Phase-boundary demo upgrades (workflow rule)

After a phase's tasks are all validated, run that phase's demo task BEFORE
spawning the next phase's first task. Demo tasks upgrade `demo.craft` (the
user-facing interactive app) to exercise the newly ported layer, keeping the
counter working and adding the new capability on top.

- P1.D (after Phase 1): theme-driven colors via `src/theme.craft` pens.
- P2.D (after Phase 2): grid/draw via Blood-API grid + draw primitives.
- P3.D (after Phase 3): text rendering via tokens text/measure/rich_text.
- P4.D (after Phase 4): layout via engine flex/measure/place.
- P5.D (after Phase 5): render via raster/surface path.
- P6.D (after Phase 6): input via terminal input pipeline (arrows/mouse/paste).
- P7.D (after Phase 7): focus/hit interaction (focus ring, hit-tested clicks).
- P8.D (after Phase 8): UI tree via View builder.
- P9.D (after Phase 9): run on Runtime; harness-driven regression demo.
- P10.D (after Phase 10): widgets in-app (input box, palette, vlist).
- P11.D (after Phase 11): kit widgets in-app (panel/status/tabs/dialog/table).
- P12.D (after Phase 12): full terminal stack (diff encode, alt screen, caps).
- P13.1 remains the final integration/polish pass.

Demo tasks follow the same rules: build + run `demo.craft`, verify exit 0 and
visible behavior, then update `tui-port.json`.

## Craft primer for port agents

Canonical syntax reference: `book/llm-guide.md`. This section records only
what the port actually uses, plus the traps.

### Modules and packages
- Each unit is a `.craft` file; import with `use alias = include(path);`
  (relative paths, or stdlib like `std/str.craft`).
- Packages carry `craft.toml` (`[package]`, `[lib] root = "src/lib.craft"`);
  the root unit re-includes submodules. Lib units have no `main`.
- Only `pub` items are visible to importers; everything else is private.

### Declarations
- `const NAME: T = expr;` and `var x: T = expr;`; reassignment is a statement
  (`x = x + 1;`), not an expression.
- Functions: `fn name(a: T) -> R { ... }`. Methods/associated fns:
  `fn Type.method(self: ^Type, ...)` — there are NO `impl` blocks.
  `self: &Type` = shared borrow, `self: ^Type` = mutable borrow,
  `self: ref(a, Type)` = lifetime borrow when the return value borrows from self.
- Structs: `pub struct S { f: T, ... }`; literals `S { f: v, ... }`.
  NO field defaults — spell every field or provide `S.new()`.
- Enums: `pub enum E { A, B(u32), }`; match arms `E.B(x) => expr`,
  `E.A => expr`, exhaustive or `_ =>`.
- Generics use PARENTHESES: `fn f(T: type) -> T`, `struct Box(T: type)`.
- Results: `R or E` (propagate with `?`); `Option(T)` exists in std.

### Strings, vecs, numbers
- `str` is a fat slice: `s[i]` yields a byte (u8), `s.len` byte length.
- `std/str.craft` `text.String` builder: `new/with_capacity/from_str/
  push_byte/push_str/as_str/len/clear`.
- `std/vec.craft` `vec.Vec(T)`: `push/len/index/clear`.
- NO numeric literal suffixes (`42u32` is invalid): write `42` and cast
  with `as u32` where the type matters.

### Protocols (traits) and derives
```
pub protocol RichMeasurer(M: type) {
    fn measure_text(m: ref(M), s: str) -> u64;
}
implement RichMeasurer(FixedMeasurer) { ... }
```
Generic consumers take `M: type` as a leading argument. Derives are
STATEMENTS: `use derive = include(std/derive.craft);` then
`derive.derive_eq(MyType);`. Copy is implicit for value structs; Show/Hash
only where fields support them.

### FFI
```
extern "C" {
    fn sc_term_read(fd: c_int, buf: ptr u8, cap: usize,
                    timeout_ms: u64, got: ptr usize) -> c_int;
}
```
FFI-touching units build with `--os-binding posix` (pulls std/poll for CAP_OS).

### Ownership translation rules (Blood -> Craft)
- `mut x` params do not exist: use `self: ^T` or out-params (`out: ^u64`).
- Growable `str` returns become owned `text.String` (no owned-borrow returns
  into caller buffers).
- `trait` -> `protocol` + `implement`.
- `@derive(Eq, Show, Copy)` -> `derive.derive_eq(T);` (+ format derives where
  fields allow); Copy is implicit.
- Owned clones that cannot borrow -> owned collections (e.g. `vec.Vec(u8)`).

### Traps
- `box` / `try_box` are BUILTINS — never name a function `box` (the old
  `Grid.box` failed lowering; it is now `Grid.border`).
- `craft check` misses lowering gaps; ALWAYS verify with `craft build` and run.
- Build cache is content-hash based; if visibility/include changes look stale,
  clear the cache before trusting results.
- Ported `*_tests.blood` files are the behavioral spec; mirror their cases.
- Never run `find /`; scope searches to the repo.

## Current state (DONE)

- `packages/tokens`: cell_bits, keys, pt64, area, theme, kitty (partial tokens).
- `packages/terminal`: host.craft (sc_term FFI: raw mode, size, read/write),
  grid.craft (simple cell grid; `border` method — NOT `box`, builtin collision),
  encode.craft (ANSI frame encoder). Simplified vs Blood; deepened in Phase 12.
- `packages/ansi`: vendored from packages.craft repo.
- `packages/doc`: contract + doc (Document, undo/redo, splices) — build-verified.
- `packages/fuzzy`: scorer/matcher/query — 8/8 tests pass.
- `src/`: id.craft, style.craft (~80% of style.blood), lib.craft.
- `demo.craft`: interactive counter on the simple grid — works.

## Phase 1 — Style, theme, engine types

- **P1.1** style.blood completion: add `Box`, `Scroll`, `Overlay` structs +
  `Box.fill/hug/fixed/row`, `Box.to_scroll`, `Box.to_overlay`, `Scroll.to_box`,
  `Overlay.to_box`, `Border.to_term`, `Style.to_text` to `src/style.craft`.
  Demo: `demos/p1_style.craft` — build/convert containers, print resolved fields.
- **P1.2** tui `theme.blood` (121) + `color.blood` (9): semantic `Theme`,
  pen resolution by ColorDepth, Ground adaptation.
  Demo: `demos/p1_theme.craft` — resolve pens at 4/8/24-bit, print SGR strings.
- **P1.3** `engine/packed.blood` (174): 16-byte packed `TuiStyle` + enum bits.
  Demo: `demos/p1_packed.craft` — pack/unpack round-trips, size asserts.
- **P1.4** `engine/slab.blood` (410): `Decl`/`Laid`/`NodeKind`/`RichSpan`/`Hit`
  slab collections, clear-in-place reuse, `NO_NODE` sentinel.
  Demo: `demos/p1_slab.craft` — push/clear/reuse cycles, index invariants.

## Phase 2 — Terminal foundation parity

- **P2.1** `terminal/cell.blood` (326) + `subcell.blood` (218): full cell model
  (char, pen, subcells/combining, wide chars).
  Demo: `demos/p2_cell.craft` — cell/subcell round-trips, width rules.
- **P2.2** `terminal/grid.blood` (1203): Blood-API grid (pool, spans, resize,
  cell access) replacing/extending current grid.craft. Engine depends on this.
  Demo: `demos/p2_grid.craft` — build/resize/dump grids.
- **P2.3** `terminal/draw.blood` (898): draw primitives (rects, runs, lines).
  Demo: `demos/p2_draw.craft` — draw shapes, ASCII dump.
- **P2.4** `terminal/sanitize.blood` (252): output sanitization.
  Demo: `demos/p2_sanitize.craft` — hostile strings stripped correctly.

## Phase 3 — Text and measurement

- **P3.1** `tokens/spec.blood` (82) + `tokens/measure.blood` (181): measure
  specs and cell-width rules. Demo: `demos/p3_measure.craft`.
- **P3.2** `tokens/text.blood` (646): text utilities (width, truncate, wrap).
  Demo: `demos/p3_text.craft`.
- **P3.3** `tokens/rich_text.blood` (1612) part 1: span model, attrs, runs.
  Demo: `demos/p3_rich1.craft`.
- **P3.4** `tokens/rich_text.blood` part 2: iteration/layout over spans.
  Demo: `demos/p3_rich2.craft`.
- **P3.5** `tokens/bidi.blood` (630): bidirectional algorithm.
  Demo: `demos/p3_bidi.craft` — mixed RTL/LTR reordering assertions.
- **P3.6** `engine/metrics.blood` (331): probe memo cache + text/rich measure
  helpers (zero-alloc warm path). Demo: `demos/p3_metrics.craft`.

## Phase 4 — Layout engine

- **P4.1** `engine/flex.blood` (442): main-axis Fill largest-remainder
  distribution + overflow scaling. Demo: `demos/p4_flex.craft` — distribution
  cases incl. overflow and rounding.
- **P4.2** `engine/measure.blood` (445): post-order intrinsic measure pass +
  height-for-width solver. Demo: `demos/p4_measure.craft` — nested box measures.
- **P4.3** `engine/place.blood` (634): pre-order placement (stack, scroll, box,
  overlay layers; justify). Demo: `demos/p4_place.craft` — placed rects dump.

## Phase 5 — Rasterizer

- **P5.1** `engine/scratch.blood` (661): raster scratch buffer, saturating
  geometry/clip helpers, span flattening. Demo: `demos/p5_scratch.craft`.
- **P5.2** `engine/text.blood` (540): plain+rich line rasterization (ASCII fast
  path, grapheme trimming, alignment insets). Demo: `demos/p5_text.craft` —
  aligned/truncated lines rendered to grid, dump.
- **P5.3** `engine/widgets.blood` (278): leaf control rasterizers (divider,
  button, badge, progress with eighths, input, scrollbar).
  Demo: `demos/p5_widgets.craft` — render every widget variant, dump.
- **P5.4** `engine/raster.blood` (649): node/child rasterization (borders,
  backgrounds, clipping, dispatch). Demo: `demos/p5_raster.craft` — small tree
  rasterized, ASCII dump of grid.
- **P5.5** `engine/surface.blood` (279): root/overlay paint entry, node bounds,
  canvas-layer helpers. Demo: `demos/p5_surface.craft` — root + overlay paint.
- **P5.6** `canvas.blood` (81): visible-rect queries, clipped paint helpers.
  Demo: `demos/p5_canvas.craft` — scroll/clip rect queries.

## Phase 6 — Input pipeline

- **P6.1** `terminal/input/escape.blood` (927): CSI/DCS/OSC sequence decoder.
  Demo: `demos/p6_escape.craft` — feed byte sequences, assert tokens/events.
- **P6.2** `terminal/input/stream.blood` (1322): stream assembler (partial
  sequences, bracketed paste, focus events, fragmentation).
  Demo: `demos/p6_stream.craft` — fragmented feeds reassemble.
- **P6.3** `terminal/input/replies.blood` (397) + `terminal/input.blood` (719):
  DA/DSR/capability replies + `Event`/`Key` model (mouse, kitty keyboard).
  Demo: `demos/p6_input.craft` — decode arrows/clicks/paste/replies.

## Phase 7 — Interaction

- **P7.1** `engine/hit.blood` (126): overlay-aware hit testing, scrollbar
  visibility. Demo: `demos/p7_hit.craft` — hit-test a placed tree.
- **P7.2** `engine/focus.blood` (679): FocusState, traversal, collapsed-focus
  sync, overlay traps. Demo: `demos/p7_focus.craft` — tab-cycle sequences.

## Phase 8 — View builder

- **P8.1** `view.blood` (792) part 1: `View<Msg>`, `Group`/`RichGroup`/
  `IdScope`, linear open/end protocol, Id scoping.
  Demo: `demos/p8_view1.craft` — nested groups, dump node tree.
  NOTE: Craft generics + no linear types — adapt the linear-proof design to
  runtime-checked close order; document deviation.
- **P8.2** `view.blood` part 2: container builders (row/col/box blocks),
  keyed/indexed variants, auto-Id rules. Demo: `demos/p8_view2.craft`.
- **P8.3** `leaves.blood` (360): leaf emitters (text + options) and event
  attachment. Demo: `demos/p8_leaves.craft` — leaves → node dump.

## Phase 9 — Runtime

- **P9.1** `engine/host.blood` (644): host I/O, flush state machine,
  resize/capability/ground sync, input buffering (Rx provenance).
  Demo: `demos/p9_host.craft` — headless host over scripted byte stream.
- **P9.2** `runtime.blood` (422): retained headless `Runtime<Msg>`, `Action`,
  `RunConfig`. Demo: `demos/p9_runtime.craft` — scripted update cycle.
- **P9.3** `engine/settle.blood` (909): focus/hover settling, render pass loop,
  layered canvas iteration, event routing, `run` loop.
  Demo: `demos/p9_settle.craft` — settle frames + routed events.
- **P9.4** `harness.blood` (563): `TestApp<Msg>` headless driver, captured
  screen + ANSI bytes, layout linting, golden diffs, virtual clock.
  Demo: `demos/p9_harness.craft` — harness runs a mini app, asserts screen.

## Phase 10 — Widgets

- **P10.1** `input.blood` (806): grapheme-aware single/multi-line text input on
  `doc.Document`, cached mirror, `View.input_box` builder.
  Demo: `demos/p10_input.craft` — type/edit/caret-move headlessly.
- **P10.2** `commands.blood` (156): `KeyChord` + command-palette fuzzy matching
  (on `packages/fuzzy`). Demo: `demos/p10_commands.craft`.
- **P10.3** `vlist.blood` (430): Fenwick-tree virtualized list (push/prepend
  amortized O(log N), seek/set_height). Demo: `demos/p10_vlist.craft` —
  push N, seek, assert row offsets.

## Phase 11 — Kit

- **P11.1** `kit/chrome.blood` (118): panel, card, status_bar, key_hints, tabs.
  Demo: `demos/p11_chrome.craft` — render each, dump screens.
- **P11.2** `kit/dialog.blood` (185): modal, confirm_dialog.
  Demo: `demos/p11_dialog.craft`.
- **P11.3** `kit/feedback.blood` (47): toast, spinner_glyph.
  Demo: `demos/p11_feedback.craft`.
- **P11.4** `kit/table.blood` (262): virtualized table (column specs, retained
  selection/scroll, key nav, row/header/cell builders, width resolution).
  Demo: `demos/p11_table.craft`.

## Phase 12 — Terminal deepening (parity with Blood pkg/terminal)

- **P12.1** `terminal/screen.blood` (611): screen model. Demo.
- **P12.2** `terminal/scroll.blood` (703) + `split_scrollback.blood` (230):
  scrollback + split. Demo.
- **P12.3** `terminal/encode.blood` (2092): full diff-based ANSI encoder
  (upgrade existing encode.craft; keep demo working). Demo: golden byte output.
- **P12.4** `terminal/color_caps.blood` (1717) + `caps_replies.blood` (927):
  capability detection/mapping + reply parsing. Demo.
- **P12.5** `terminal/wake.blood` (657): wake channel for poll-based hosts.
  Demo.
- **P12.6** `terminal/host.blood` (1463): full host (probes, alt screen,
  ground/capability sync, resize). Demo: real-terminal smoke run.

- **P12.7** per-cell diff encoder upgrade (tea parity item 6): refine the P12.3
  diff-based encoder from damage regions to per-cell granularity; runs after
  P12.6 and before the P12.D demo task.
- **P12.D** (done): `demo.craft` moved onto the full P12 stack — the P12.6 host
  (alt screen, cap probes / ground sync, TIOCGWINSZ resize reports, wake) and
  the P12.3/P12.7 per-cell diff encoder (`enc.diff`; scroll.craft rides inside
  `diff`); the demo's own full-frame encoder is gone, and the quit path writes
  one final full-repaint frame. Two pty-test assertions from the full-frame era
  were updated to the per-cell diff contract (unchanged cells are not
  re-emitted): `test_demo_p10d_pty.py` now checks the re-emitted title run +
  the palette hint line instead of the 'Command palette' contiguity, and
  `test_demo_p9d_pty.py` expects >= 2 readout emissions (initial + exit
  repaint) instead of >= 3.

## Phase 13 — Integration and test parity

- **P13.1** Full-app demo: rewrite `demo.craft` as a real tui-library app
  (View builder + runtime + input box + vlist + dialog) on the ported engine.
- **P13.2** Port key cases from `layout_tests.blood` (1890) as Craft tests.
- **P13.3** Port key cases from `runtime_tests.blood` (3361) + `focus_tests.blood` (850).
- **P13.4** Port key cases from `paint_tests.blood` (2805), `vlist_tests.blood`,
  `table_tests.blood`, `input_widget_tests.blood`.
- **P13.5** `win_console.blood` (1285): Windows-only — document skip decision
  (project targets POSIX); port only if user asks.

## Notes / deviations log

- P2.D (demo upgrade): demo.craft now draws via draw_box/draw_divider_h/put_str
  onto the P2.2 grid. Deviations: encode.craft has no PackedColor path; tokens
  `cm.ATTR_*` are Attr structs (not raw bits); grid `cell_text` allocates per
  cell (warm-frame zero-alloc deferred to P12 encode work).


(filled by agents as they work)

- P0 (done): `Grid.box` renamed `Grid.border` — `box` is a Craft builtin.
- P0 (done): fuzzy ported scalar (no SIMD), ASCII-only folding.
- P1.1 (done): style.blood completed. Box/Scroll/Overlay + conversions and
  Style.to_text/TextOptions.to_style completed. Border.to_term maps to a new
  minimal packages/terminal/src/border.craft (Border enum + BorderGlyphs table
  ported from pkg/terminal/cell.blood). Blood's or-pattern arm
  (Thick | LeftThick | SplitThick) written as separate match arms because
  or-patterns are buggy in craft 0.1.0. No Overlay.to_scroll exists in Blood.
  Demo: demos/p1_style.craft.
- P1.2 (done): tui theme.blood + color.blood ported to src/theme.craft.
  Deviations: (1) `std.sys.ColorDepth` has no Craft equivalent — a minimal
  `ColorDepth { Mono, C16, C256, Truecolor }` is defined in theme.craft.
  (2) Blood routes through `terminal.Color` + pack/unpack; this port keeps
  `PackedColor` end-to-end (same four lanes), so `pack_color` is the identity
  and no intermediate Color enum exists. (3) `terminal.Ground` is minimal
  (`follow` only): Blood's terminal-reported background (`rgb`, `tones`,
  `c256`, `Ground.heard` OKLCH stepping from color_caps.blood) is not ported —
  TODO(P12.4); `from_ground` implements the no-reply-yet behaviour (Base
  defaults on a following ground, C16/Mono collapse to default).
  (4) `terminal.Look` not ported; `Theme.from_ground` takes
  (mode, depth, ground) directly. (5) color.blood's `to_term_style` folded in
  as `theme.to_term_style`, returning a `style.Style` (PackedColor lanes need
  no unpacking). (6) `InkPen` reused from src/style.craft (ported in P1.1)
  rather than redefined. Demo: demos/p1_theme.craft (asserts pens at all four
  depths, prints SGR strings, PASS/exit 0).
- P1.3 (done): engine/packed.blood ported to src/engine/packed.craft. The
  16-byte `TuiStyle` (fg/bg/attr/border/gap/align/flags), all `BORDER_*` /
  `OVERLAY_*` / `ALIGN_*` / `JUSTIFY_*` / `SFLAG_*` discriminants, and the
  pack/unpack helpers. Deviations: (1) `id_mix`/`id_step` already live in
  src/id.craft (private), so they are NOT duplicated here. (2) `raw_to_term_style`
  returns a `style.Style` (no `terminal.Style`/`terminal.Attr` in this port;
  the lanes are already `PackedColor`). (3) Craft-side `unpack_cross`,
  `unpack_justify`, `unpack_anchor`, `unpack_insets` added so every packed
  field round-trips to its typed enum (Blood reads the nibbles inline). (4)
  Craft-side `TuiStyle.zero/from_pen/from_style/to_pen/to_style` bridge the
  packed word to the public `InkPen`/`Style` (Blood builds fields directly).
  (5) `@derive(Eq, Show, Copy)` became `derive_eq` + `derive_format` (value
  structs are Copy in Craft). Layout `size_of == 16, align_of == 4` verified
  at runtime in the demo (Craft guarantee: C field order + C layout rules,
  spec/language.md 14.3). NOT wired into lib.craft (engine-internal; later
  engine tasks consume it). Demo: demos/p1_packed.craft (round-trips every
  enum + all align x justify combos, insets, flags, pen lanes, size/align
  asserts; PASS / exit 0).
- P1.4 (done): engine/slab.blood ported to src/engine/slab.craft. Whole-cell
  retained-frame slabs `Decl`, `Laid`, plus `NodeKind`, `RichSpan`, `Hit`, the
  `SpanLink`/`CanvasSlot`/`InputSlot`/`ScrollSlot`/`OverlaySlot` records, the
  `NO_NODE`/`NO_MSG`/`FOCUS_*`/`MAX_TREE_DEPTH` constants, and `Decl.new/len/
  clear/find/node_pad_sides` + `Laid.new/clear/prepare` with Blood's clear-in-place
  reuse semantics (Craft `Vec.clear`/`String.clear` keep capacity, so warm frames
  do zero heap allocation — verified via the capacity API in the demo). Deviations:
  (1) `Laid.width_method: ui.tokens.WidthMethod` is deferred — the tokens
  `WidthMethod` enum lives in tokens/spec.blood (task P3.1, not yet ported); adding
  it here would invent a placeholder type. TODO(P3.1) markers left in the file.
  (2) Blood's growable `str` buffers (`Decl.text`, `Decl.link_text`) map to
  `str.String` (std/str.craft); offsets index the UTF-8 bytes via `as_bytes`.
  (3) Collection lengths/indices are Craft `usize` (`Vec.len` is usize); `Decl.len`
  keeps Blood's `u64` return shape, `find`/sentinels keep `u32`/`NO_NODE`.
  (4) `@derive(Eq, Show, Copy)` -> `derive_eq` (+ `derive_format` where every field
  has a Format impl; structs containing `Id` derive Eq only since `Id` has no Format).
  (5) `Decl.node_pad_sides` keeps Blood's out-of-bounds-means-zero contract; other
  index access uses Craft-safe `Vec.get`/`Vec.at`. NOT wired into lib.craft
  (engine-internal). Demo: demos/p1_slab.craft (push/clear/reuse cycles, index
  validity after clear, NO_NODE sentinel behavior, capacity retention across clear,
  probe-memo generation bump + wrap; PASS / exit 0).
- P2.1 (done): `terminal/cell.blood` (326) + `subcell.blood` (218) ported to
  `packages/terminal/src/cell.craft` + `subcell.craft`. cell.craft carries the
  cell/color/attribute/style vocabulary: `Color` (Default/Ansi/Palette/Rgb),
  `Attr` + `ATTR_*`, `Style`, the two-lane `Cell { a, b }` with
  `pack_cell_a`/`pack_cell_a_flags`/`pack_cell_b` and the `unpack_*` family,
  `blank_cell`, the `rect*` helpers, and `Border`/`BorderGlyphs`/`border_glyphs`.
  subcell.craft carries the sub-cell glyph model: `Glyphs` (Octant/Block/Ascii),
  `glyphs_named`/`glyphs_for`, the 256-entry `OCTANTS` table, `octant_char`/
  `octant_mask`, `braille_char`/`braille_mask`, `quadrant_char`,
  `ascii_dots_char`, `dots_char`, `eighth_v_char`/`eighth_h_char`.
  Deviations: (1) the `ui.tokens.CELL_*` lane shift/mask constants cell.blood
  reads are NOT in the ported `tokens` package, so the layout
  (`glyph:u32 | attr:u16@32 | width:2@48 | flags:14@50`) is restated as private
  constants in cell.craft; the per-glyph "pooled" flag is kept as bit 31 of the
  glyph field. (2) `Color`'s named-field variants become positional Craft
  variants (`Ansi(u8)` etc.). (3) `Border`/`Glyphs` are unit enums (Craft gives
  structural Eq automatically); `Color`/`Attr`/`Style`/`Cell`/`BorderGlyphs` get
  `derive_eq`, `Color` also `derive_hash` (no `derive_ord` — not needed here).
  (4) cell.blood's `GraphemePool` and `Grid` structs are the grid model (P2.2)
  and are intentionally NOT ported. (5) subcell.blood's `put_octant`/
  `put_braille`/`put_eighth_*` drawing primitives need a full `Grid` (clip
  stack, `glyphs` field, `tg_put_w1_in_clip`) — deferred to P2.2/P2.3; only the
  pure scalar/glyph model is ported. (6) `glyphs_for` takes two borrowed `str`
  args where empty means "absent" (Blood uses `Option<str>`), with a local
  octant-terminal matcher standing in for `term_kind_*` (color_caps, P12.4).
  RECONCILIATION with `grid.craft`: its inline simplified `Cell { ch, fg, bg,
  attr }` is NOT replaced — `demo.craft` + `encode.craft` depend on that shape,
  and the full Blood grid (which uses the two-lane `Cell`) is task P2.2. The
  new `cell.craft`/`subcell.craft` are added additively alongside; P2.2 should
  migrate `grid.craft` onto the two-lane model then. NOT wired into any lib
  (consumed by path, like the other terminal modules). Demo: demos/p2_cell.craft
  (cell/subcell round-trips, width + wide-char clamp, octant/braille/quadrant/
  eighth paths, Color/Attr/Style round-trips, rect + border glyphs; PASS / exit
  0). Regression: demo.craft builds (--os-binding posix), lib.craft stays 4/4.
- P2.2 (done): `terminal/grid.blood` (1203) ported to `packages/terminal/src/
  grid.craft` on the two-lane cell model (cell.craft/subcell.craft). SoA
  double-buffered storage (`front_a/b`, `next_a/b`), the `GraphemePool`
  (intern/dedup/`pool_str`/`compact_pool`/`maybe_compact_pool`), resize with
  overlap retention + wide-glyph-split blanking, clear-in-place `clear`, the
  per-row damage bitset (`mark_row_damaged`/`mark_all_damaged`/`has_damage`/
  `damaged_row_count`/`is_row_damaged`/`row_differs`/`commit`/`commit_row`/
  `settle_damage`/`invalidate`), `verify_damage`/`verify_invariants`, the
  scissor clip stack (`push_clip`/`pop_clip`/`reset_clips`/`clip_rect`), cursor
  (`set_cursor`/`hide_cursor`), cell access (`cell`/`front_cell`/`cell_width`/
  `cell_style`/`cell_text`/`write_cell_utf8`), the link flags field
  (`cell_link`/`set_link`/`link_slot`/`link_generation`), and `put_u64`.
  Backward compat kept as a facade over the two-lane storage: `Cell { ch, fg,
  bg, attr }`, `Grid.new/get/set/glyph/text/fill/border/clear`, public `w`/`h`
  (= Blood `cols`/`rows`) so `demo.craft`/`encode.craft` keep working.
  Deviations: (1) coords/dims are `u32` (Blood `u64`), clamped to GRID_MAX_DIM
  65535. (2) `clear()` blanks the whole `next` buffer (Blood's damage-gated
  per-row clear); generation/`painted` still ported for `mark_row_damaged`.
  (3) `resize()` reallocates lanes instead of Blood's four-way buffer-swap
  (`tg_reuse_u64_buf`); semantics match, zero-alloc warm path is `clear`/draw.
  (4) row hashes fold raw lanes (a pooled glyph hashes by its pooled id, not its
  cluster text) — Blood re-hashes pooled text so renumbering is invisible; the
  only consumer (scroll search) is P12.2, so this is inert here. (5) link URLs
  stored without OSC-8 hazard sanitization (`is_term_hazard`, P2.4). (6)
  `width_method` (tokens WidthMethod, P3.1) not a field; scroll `anchors`/
  `commit_hashed` omitted. (7) reader methods that touch the pool
  (`cell_text`/`write_cell_utf8`) take `self: ^Grid` (Craft cannot downgrade an
  exclusive borrow at a call site); pure-read accessors are `ref`. (8) clip
  slots are push/pop on a reserved Vec (32 pre-reserved) not fixed-slot
  overwrite. Dependent update: `demo.craft` resize is now `g.resize(cols, rows)`
  (was direct `g.w`/`g.h` field assignment, which no longer reallocates). Demo:
  demos/p2_grid.craft (build/resize/clear/iterate, pool intern+dedup+cell_text,
  damage settle/commit, clip stack, links, put_u64, compat facade; PASS / exit
  0). Regression: demo.craft builds (--os-binding posix), lib.craft 4/4,
  p2_cell.craft PASS.
- P2.3 (done): `terminal/draw.blood` (898) ported to
  `packages/terminal/src/draw.craft` on the P2.2 grid: `put_char`,
  `put_grapheme`, `put_str`, `put_str_range`, `put_str_clipped`,
  `put_str_signed`, `fill_rect`, `clear_rect`, `hline`, `vline`, `draw_box`,
  `draw_divider_h`, `draw_divider_v`, `put_lanes` (+ the ASCII fast path,
  plain-width-1 inline path, pooled-cluster path, wide-glyph split blanking,
  damage marking, and the `put_lanes` sentinel/stale normalization).
  grid.craft change: `next_a`/`next_b` made `pub` and `tg_sanitize_stale_cell`
  exported so draw.craft can reach lanes/pool sanitization (Blood's draw fns
  are namespace-internal). Deviations: (1) coords `u32` (grid convention);
  `put_str_signed` keeps Blood's `i64`. (2) `WidthMethod` (P3.1) is not
  ported and Grid has no `width_method`, so cluster segmentation is fixed to
  Blood's `Unicode` behaviour (whole cluster per piece); `next_cluster_piece`'s
  Wcwidth/NoZwj dispatch not ported. (3) `put_str_fit` needs
  `ui.tokens.fit_with` (P3.2) — not ported. (4) Unicode width/cluster tables
  (`std.text.char_width`, `std/unicode.blood`) unavailable: `scalar_width`,
  `cluster_width` and the cluster-boundary scan use representative range
  tables (combining marks, wide/CJK/emoji, regional indicators, Hangul
  fillers); drawing invariants do not depend on exact coverage. (5) Blood's
  4-wide/SIMD scan optimizations in `tg_put_ascii`/`put_lanes` are plain
  per-cell loops with identical semantics. (6) Blood's `put_char` is a free
  function here (the pre-P2.3 `Grid.put_char` compat method stays clip-less).
  Demo: demos/p2_draw.craft (boxes/lines/dividers, narrow+wide fills, ASCII/
  mixed/pooled strings, clip, clipped + signed strings, combining-mark
  grapheme, put_lanes incl. width-3 sentinel + stale-pool + clip-skip
  normalization, ASCII dumps, invariants; PASS / exit 0). Regression:
  demo.craft builds (--os-binding posix), lib.craft 4/4, p2_cell/p2_grid
  build+PASS.
- P2.4 (done): `terminal/sanitize.blood` (252) ported to
  `packages/terminal/src/sanitize.craft`. Public API: `is_term_hazard`,
  `has_term_hazard`, `push_visible`/`sanitize_visible`, `push_sanitized`/
  `sanitize`, and the bounded core `tsan_push_sanitized_bounded` with
  `TsanInvalid`/`TsanResult` (verified: the port's sanitize/push_sanitized/
  sanitize_visible match Blood's semantics on the sanitize_tests.blood cases).
  Deviations: (1) Blood's SIMD `tsan_skip_ascii`/`tsan_skip_visible_ascii`
  32-byte lanes are plain per-byte loops (identical semantics). (2) Blood's
  `ansi.is_control`/`ansi.sequence_end` (pkg/ansi/scan.blood, SWAR/SIMD) are
  ported as self-contained scalar helpers inside sanitize.craft (`is_control`,
  `sequence_end`, `scan_ctrl_end`, `string_end`, `string_hit`, `try_csi_end`,
  `string_pending_for`) covering the same grammar: ESC-introduced
  CSI/OSC/DCS/SOS/PM/APC/two-byte sequences plus UTF-8 C1; the full
  `strip_into` markup pipeline is out of scope (P12 encoder). (3) `std.bytes.
  Bytes` maps to `std.str.String`; the sub-sanitizer's `into_str_lossy` is a
  plain return (both sanitizers only emit valid UTF-8). (4) The bounded-core
  functions/enums (`tsan_push_sanitized_bounded`, `TsanInvalid`, `TsanResult`)
  are `pub` (Craft has no namespace-private) so the P12 encoder can reuse them;
  the encode/caps_replies call sites do not exist yet in this port and are left
  to P12. WIRED: `Grid.link_slot` (grid.craft) now sanitizes OSC-8 URLs via the
  new `push_clean_url`/`clean_url` (Blood's `osc8_url_clean`: drops invalid
  UTF-8 bytes and every `is_term_hazard` scalar, per-scalar not per-sequence),
  resolving the P2.2 deferral; a URL that sanitizes to empty gets slot 0.
  Deviation: Blood's `osc8_url_clean_into` backs up to the last valid lead byte
  before flushing to avoid a trapping `str` slice on a stray continuation byte;
  this port pushes byte-by-byte (`push_byte_range`), which never traps and
  matches on all realistic inputs. Demo: demos/p2_sanitize.craft (is_term_hazard
  coverage, clean fast path, OSC 52/8 BEL+ST+C1, CSI SGR/clear, DCS/SOS/PM/APC
  ESC+C1 forms, BiDi/isolate/separator drops, allow_newlines true/false CR/LF/
  tab, push_visible escaping, two-byte ESC, unterminated sequences, invalid
  UTF-8 -> U+FFFD, bounded-core Abort/ReplaceChar/Overflow; PASS / exit 0).
  Regression: demo.craft builds (--os-binding posix), lib.craft 4/4,
  p2_cell/p2_grid/p2_draw build+PASS.
- P3.1 (done): `tokens/spec.blood` (82) + `tokens/measure.blood` (181) ported
  to `packages/tokens/src/spec.craft` + `measure.craft`. spec.craft: the
  spacing/radius/border scales (SPACE_XS..SPACE_2XL, RADIUS_NONE..RADIUS_XL,
  BORDER_HAIRLINE/FOCUS) and the WCAG 2.1 helpers (relative_luminance,
  contrast_ratio, meets_aa/meets_aa_large/meets_aaa, with the private
  f64 linearize/luminance/contrast core so predicates evaluate in f64).
  measure.craft: `Trim`/`trim`/`trim_with` plus the width infrastructure
  measure.blood reads from text.blood: `WidthMethod`/`Cut` enums,
  `scalar_width`, `cluster_width_with`, `str_width_range_with`,
  `str_width_with`, `cluster_width_joined`, `ui_plain_w1_len`,
  `ui_ends_plain_cluster`, `ui_ascii_run_end`, `is_standalone_space(_end)`,
  `head_end_trimmed`, `tail_start`, `trim_front`, `joins_ellipsis`,
  `cluster_joins_following_ellipsis`. Deviations: (1) the task brief called
  spec.blood the "width-method" spec; upstream, spec.blood is the design-scale/
  WCAG module and `WidthMethod`/`Cut` live in text.blood (P3.2) — both enums
  are ported here (pub) because measure.blood depends on them; P3.2 should
  reuse these definitions (the TODO(P3.1) WidthMethod markers in
  src/engine/slab.craft and the P2.2 grid note can now consume
  `tokens/measure.craft`). (2) `std.text.char_width`/`std/unicode.blood`
  tables are unavailable, so `scalar_width` uses P2.3's representative range
  tables (combining marks, wide/CJK/emoji, RI, Hangul fillers; unlisted
  defaults to 1). (3) Grapheme clustering is a representative UAX#29 subset
  (Extend marks, VS, skin tones, ZWJ chains, RI pairs); Prepend/SpacingMark/
  Hangul-jamo/CR-LF classes are NOT modelled (P2.3 precedent), so
  `cluster_bounded` returns only the end offset (measure.blood never reads
  `.end`'s sibling `.width`); Blood's Prepend-based trim tests (text_tests
  `"\u{0600} abcd"` cases) are therefore NOT mirrored in the demo.
  (4) `std.text.decode_char_bounded` is a local lossy decoder with the same
  contract (len==0 past limit; U+FFFD over the consumed prefix). (5) The
  SSO-inline `from_scalar`+`concat` ellipsis-join probes build a small
  `std/str.String` instead. (6) `ui_ascii_run_end`'s SIMD lanes are a plain
  per-byte loop; `std.u64.saturating_add` is a local helper (Craft adds
  wrap); `@budget`/`@inline`/`@derive` have no Craft counterpart. Demo:
  demos/p3_spec_measure.craft (scale constants + ascending; luminance
  primaries/gray-segment/bit-23 masking; ratio 21/self-1/symmetry; AA/AAA
  threshold pairs incl. the f64 no-round-up cases; scalar widths; string/
  cluster widths for ASCII/CJK/Latin-1/marks/VS16/skin-tone/flags/ZWJ family
  under all four methods; tab widths + saturation; trim Right/Left/Middle,
  wide-straddle, space+mark, cols=0, reversed/clamped ranges, exact fits,
  trailing-space drop; PASS / exit 0). Regression: demo.craft builds
  (--os-binding posix), lib.craft stays 4/4, p2_cell/p2_grid/p2_draw/
  p2_sanitize build+PASS.
- P3.2 (done): `tokens/text.blood` (646) ported to
  `packages/tokens/src/text.craft`. Public API: `is_hidden_or_control`,
  `wrap_break`/`wrap_break_with`, `next_wrapped_line`/`next_wrapped_line_with`,
  `fit`/`fit_with`, and the `LineBreak`/`TextLine` records. The width/cluster/
  trim infrastructure (`WidthMethod`, `Cut`, `scalar_width`,
  `cluster_width_with`, `str_width_range_with`, `str_width_with`, `trim_with`)
  already lives in measure.craft (P3.1) and is reused, not redeclared; four of
  its helpers (`cluster_bounded`, `is_standalone_space`, `ui_ends_plain_cluster`,
  `ui_plain_w1_len`) were made `pub` so text.craft builds on them without
  duplication. text.craft adds the wrap/line-break core: `ui_plain_nonspace_len`,
  `finish_paragraph_cursor`, `spaces_end`/`spaces_end_capped`, `at_wrap_end`,
  `word_fits_alone`, `wrap_break_inner` (the multi-variable break loop), and a
  range-limited `find_byte_range` standing in for `std.bytes.find_byte`.
  Deviations: (1) `WidthMethod`/`Cut` are measure.craft's (P3.1), per that
  module's header. (2) `is_hidden_or_control` inlines bidi.blood's
  `bidi_is_isolate_formatter` (`U+2066..=U+2069`) since P3.5 is not ported; P3.5
  can refactor it out. (3) Blood's growable `str` returns map to owned
  `std/str.String`, so `fit_with`/`fit` return `String` (the ellipsis-built case
  cannot borrow). (4) Blood's `mut at: u64` out-parameter maps to `at: ^u64`
  (Craft has no `mut` value params). (5) Blood's multi-variable
  `loop (vars) { continue(...) / break val }` in `wrap_break_inner` is a
  `while true` loop with `var` locals and early `return`. (6) `@derive`/`@inline`/
  `@overflow(wrap)` have no Craft counterpart; `LineBreak`/`TextLine` get
  `derive_eq`+`derive_format`. Wired into `packages/tokens/src/lib.craft`
  (`use _text = include(./text.craft);`). Demo: demos/p3_text.craft (hidden/
  control filter over ASCII/C1/format/bidi/tag ranges + gaps; fit Right/Left/
  Middle incl. wide-straddle, combining-cluster, cols=0, empty; fit_with under
  Unicode vs Wcwidth on a ZWJ family; wrap_break cluster-atomic space+mark
  lines, cols=0 whole-cluster advance, bounds clamp, reversed range, leading-
  space cap, mark-at-cutoff; wrap_break_with per-method; next_wrapped_line bare
  CR / CRLF / word-wrap paragraph / cols=0 paragraph / explicit method; PASS /
  exit 0; mutation-checked). Regression: demo.craft builds (--os-binding
  posix), lib.craft stays 4/4, p3_spec_measure/p2_cell/p2_grid/p2_draw/
  p2_sanitize build+PASS.
- P3.3 (done): `tokens/rich_text.blood` (1612) PART 1 ported to
  `packages/tokens/src/rich_text.craft` — the span/attribute model only.
  Public API: `TEXT_FLAG_*`, `RICH_ELLIPSIS`; enums `TextOverflow`
  (`FadeEnd(u32)`), `TextDirection`, `TextWrap`, `TextAlign`, `AtomAlign`,
  `RichItem.Text/Atom`, `RichError`; structs `TextStyle`, `RichFontMetrics`,
  `TextSpan`, `InlineAtom`, `RichDoc`; `protocol RichMeasurer(M)` +
  `FixedMeasurer` (`new` / `measure_text` / `metrics`); `TextStyle.default` /
  `has_flag` / `is_italic` / `is_underline` / `is_strikethrough` /
  `is_tabular_nums` / `with_flag`; `RichFontMetrics.line_height` / `baseline`;
  `effective_text_metrics`, `measure_slice`; `RichDoc.new` / `clear` /
  `push_style` / `push_text` / `push_text_tagged` / `push_atom` / `validate`.
  Wired into `packages/tokens/src/lib.craft`
  (`use _rich_text = include(./rich_text.craft);`). `theme.craft` gained
  `derive.derive_eq(FontSlot)` so `TextStyle` can derive `Eq` (`FontSlot.App`
  carries a payload, so the compiler does not auto-provide it).
  Deviations: (1) Craft structs have no field defaults, so `TextStyle.default()`
  spells out every Blood default (size 896/64, `FontSlot.Ui`, weight 400,
  `Clip`/`Words`/`Start`/`Ltr`, no flags) and callers write full literals;
  Blood's `..s` spread in `with_flag` is a value copy plus one field write.
  (2) Blood's growable `str` `RichDoc.text` is an owned `std/str.String`
  (P1.4/P3.2 precedent); spans stay byte offsets, so there is no owned-borrow
  return into a caller buffer. (3) Blood's `mut d: RichDoc` in-out params are
  `self: ^RichDoc` methods. (4) Blood's named-field enum payloads are
  positional variants (`RichError.SpanOutOfBounds(u32, u32, u32)`, ...).
  (5) `Result<u16, RichError>` is `u16 or RichError`; `validate` is
  `void or RichError`. (6) `@derive(Copy, Eq, Hash, Show)` became
  `derive_eq` only — value structs are already Copy, `Hash` is unused by part
  1, and `Show` cannot be derived where a field has no `Format` (`Pt64`,
  `TokColor`). The four unit policy enums must NOT be `derive_eq`'d (E506).
  (7) Blood's `trait RichMeasurer` is a Craft `protocol RichMeasurer(M: type)`
  with `self: ref(M)` members plus an `implement RichMeasurer(FixedMeasurer)`
  block; generic consumers take `M: type` as a leading arg
  (`measure_slice(M, measurer, ...)`). (8) `std.text.char_count` /
  `is_char_boundary` are `std/utf8`; `std.i64.saturating_{add,sub,mul}` are
  local helpers (Craft arithmetic already wraps); `@inline` has no counterpart.
  (9) `priv fn validate_doc(doc)` is the method `RichDoc.validate`, `pub` so
  P3.4's `layout_rich` can call it as its pre-condition gate.
  DEFERRED to P3.4 (TODO markers at the bottom of the file): `PositionedRun`,
  `RichLine`, `RichLayout` (+ `new`/`clear`), `BreakKind`, `LayoutState`,
  `next_scalar_end`, `is_break_space`, `FitSide`, `fit_text_edge`,
  `next_line_break`, `append_text_run`, `append_atom_run`, `append_scratch_run`,
  `preview_pending_width`, `position_line`, `collect_trunc_edge`,
  `truncate_tail_runs`, `finish_line`, `reached_line_cap`,
  `place_text_anywhere`, `emit_pending_ws`, `flush_word`,
  `apply_final_line_overflow`, `resolve_fade_width`, `doc_is_rtl`,
  `cluster_packed_bidi`, `reorder_all_lines_rtl`, `layout_rich`. Part 1 needs
  no width/cluster tables, so nothing from measure.craft/text.craft is
  re-declared; the P3.4 seam note points new scalar work at those modules.
  Demo: demos/p3_rich1.craft (style defaults + all five flag predicates,
  `with_flag` accumulation and non-clobbering, `FadeEnd` payload extract, unit
  enum inequality; font line_height/baseline incl. negative clamping;
  `effective_text_metrics` auto / roomy / cramped half-leading; a 4-style doc
  with plain + styled + tagged + multi-byte spans and an inline atom, span
  byte offsets/tags/style slots, buffer concatenation, atom round-trip,
  attribute resolution off the stored styles, `InvalidStyle` rejection from
  both builders, `validate` on the intact doc, `clear` capacity retention;
  `SpanOutOfBounds` / `SpanNotCharBoundary` (start and end) / dangling-style
  `InvalidStyle` / atom-only doc; `FixedMeasurer` widths, letter-spacing gaps,
  empty and negative-advance cases, 3-byte scalar counting, `measure_slice`
  through the protocol, `metrics`, `RICH_ELLIPSIS`; PASS / exit 0).
  Regression: demo.craft builds (--os-binding posix), lib.craft stays 4/4,
  p3_text/p3_spec_measure/p2_cell/p2_grid/p2_draw/p2_sanitize build+PASS,
  p1_style/p1_theme/p1_packed/p1_slab still PASS.
- P3.4 (done): `tokens/rich_text.blood` (1612) PART 2 ported — the layout
  kernel. `rich_text.craft` now carries `PositionedRun`, `RichLine`,
  `RichLayout` (+ `new` / `clear`), the private `BreakKind` / `LayoutState` /
  `FitSide`, and the whole deferred list: `next_scalar_end`, `is_break_space`,
  `fit_text_edge`, `next_line_break`, `append_text_run`, `append_atom_run`,
  `append_scratch_run`, `preview_pending_width`, `position_line`,
  `collect_trunc_edge`, `truncate_tail_runs`, `finish_line`, `reached_line_cap`,
  `place_text_anywhere`, `emit_pending_ws`, `flush_word`,
  `apply_final_line_overflow`, `resolve_fade_width`, `doc_is_rtl`,
  `cluster_packed_bidi`, `reorder_all_lines_rtl`, and `layout_rich`.
  NEW MODULE `packages/tokens/src/bidi.craft`: the UAX #9 subset
  `rich_text.blood` reads from `bidi.blood` — the `BIDI_*` classes,
  `bidi_class`, `BidiCluster` (`new` / `push` / `finish`), `bidi_pack_class`,
  `bidi_is_isolate_formatter`, `bidi_resolve_implicit_from` (W1..W7 / N1..N2 /
  I1..I2 / L1 with the carried previous-strong class), and
  `bidi_reorder_by_levels` (the shared L2 traversal). **P3.5 should EXTEND this
  file, not add a second one**: still missing there is `BidiRun`,
  `bidi_resolve_implicit_in_place`, `bidi_reorder_runs_in_place`, and
  `bidi_coalesce_and_reorder`. Wired into `packages/tokens/src/lib.craft`
  (`use _bidi = include(./bidi.craft);`) alongside the existing `_rich_text`.
  `measure.craft` change: `decode_char_bounded` is now `pub` so the layout
  kernel decodes scalars through P3.1's decoder instead of carrying a second
  one (no semantic change).
  Deviations: (1) Blood's `mut out: RichLayout` / `mut st: LayoutState`
  in-out params are `^RichLayout` / `^LayoutState` exclusive borrows; Blood's
  `..run` / `..line` struct spreads are value copies plus field writes.
  (2) **The part-2 kernel helpers are `pub`, not private.** Craft gives a
  generic instantiation the *caller's* unit, so a unit-private helper reached
  from a generic function is an unresolved symbol at link time (this bit
  `sat_add_i64` / `imax` / `floor_char_boundary` / `next_scalar_end` first).
  They stay internal to the tokens package by convention.
  (3) `std.text.decode_char_bounded` / `cluster_bounded` are measure.craft's;
  `std.text.floor_char_boundary` and `std.text.is_whitespace` have no Craft
  stdlib equivalent and are local helpers in rich_text.craft.
  (4) Blood's `priv fn reverse_range` (bidi.blood) is the local
  `reverse_runs`; Blood's `std.mem.replace` swap of `scratch_bidi` / `runs` is
  the prelude `swap` on the two exclusive field borrows.
  (5) Or-patterns are buggy in craft 0.1.0, so Blood's
  `TextWrap.NoWrap | TextWrap.Anywhere` arm is two arms sharing
  `layout_fixed_wrap`, and its `Clip | FadeEnd | EllipsisEnd` arm is three
  arms sharing `clip_tail`. `clip_tail` returns whether Blood's early
  `return true` (keep the line's runs when the overflow was only vertical)
  applies — getting that wrong silently wiped the line's runs.
  (6) `RichLayout`'s `scratch_*` buffers are non-`pub` fields (module-private)
  so only `RichLayout.new` / `clear` and the kernel can reach them.
  (7) `@derive` / `@inline` have no Craft counterpart; `PositionedRun` and
  `RichLine` get `derive_eq`.
  Demo: demos/p3_rich2.craft (Words wrap at 320 into 3 lines with per-line
  y/baseline/width/run-ownership asserts; NoWrap+Clip prefix truncation;
  EllipsisEnd / EllipsisStart / EllipsisMiddle run shapes and widths; FadeEnd
  fade width incl. clamping to the limit and the no-overflow case; Anywhere
  scalar breaking; a baseline inline atom's x/y/width; `max_lines` capping with
  `apply_final_line_overflow`; `\n` and CRLF hard breaks; Center/End alignment
  slack; a 3-span doc keeping per-span style slots and x offsets; RTL reorder
  of a Hebrew+Latin line plus `Auto` direction resolving both ways; warm
  relayout capacity retention; `SpanOutOfBounds` and the empty-doc cases;
  PASS / exit 0).
  Regression: demo.craft builds (--os-binding posix), lib.craft stays 4/4,
  p3_rich1/p3_text/p3_spec_measure/p2_cell/p2_grid/p2_draw/p2_sanitize
  build+PASS.
- P3.5 (done): `tokens/bidi.blood` (630) full public surface landed in
  `packages/tokens/src/bidi.craft` (EXTENDED the P3.4 file, not a second
  one). Added: `BidiRun` (+ `derive_eq`, + associated `BidiRun.is_rtl(r)`),
  `bidi_resolve_implicit_in_place(levels, base_rtl)` (the sos-seeded wrapper
  over `bidi_resolve_implicit_from`), `bidi_reorder_runs_in_place` (direct
  L2 traversal over `Vec<BidiRun>`, zero-alloc), and
  `bidi_coalesce_and_reorder` (clear, append equal-level runs, L2-reorder).
  Kept the P3.4 helpers `rich_text.craft` consumes: `bidi_resolve_implicit_from`
  (cross-wrap strong-class carry) and `bidi_reorder_by_levels` (parallel
  levels) — `layout_rich`/`reorder_all_lines_rtl` call sites unchanged, and
  p3_rich2 still passes. Semantic audit vs `bidi.blood`: the resolver core
  (W1..W7/N1..N2/I1..I2/L1), the L2 traversal, and coalesce match line for
  line; no semantic fixes were needed, only the missing public names.
  Deviations: (1) Blood's by-value `mut levels: Vec<u8>` / `mut runs:
  Vec<BidiRun>` params are `^vec.Vec(..)` exclusive borrows (Craft has no
  mut value params). (2) Blood's private `BidiL2` protocol + `impl BidiL2
  for Vec<BidiRun>` collapse into the direct traversal in
  `bidi_reorder_runs_in_place` (no trait dispatch needed; same zero-alloc
  in-place semantics). (3) `BidiRun` derives `derive_eq` only (Blood also
  derives Hash/Show; unused here, value structs are already Copy).
  (4) `bidi_resolve_implicit_in_place` discards the resolver's returned
  strong class (Blood does the same with `let _ =`). Demo:
  demos/p3_bidi.craft — packs scalars via `bidi_class`/`bidi_pack_class`/
  `bidi_is_isolate_formatter` exactly like pkg/vt's `bidi_resolve_levels`,
  resolves with `bidi_resolve_implicit_in_place`, coalesces with
  `bidi_coalesce_and_reorder`, and asserts levels + run layout + visual
  column order against expectations derived from `pkg/vt/bidi_tests.blood`
  and `bidi.blood`: pure-ASCII LTR, pure-Hebrew RTL, "hi שלום!" LTR,
  "שלום hi"/"שלום 123" RTL, the nested "a ש 123 ם b" five-run L2 case,
  Arabic-Indic AN lines (incl. the even-level no-reversal case and "١+٢"
  ES-between-AN), W2/W3 (Arabic + "$12" EN->AN), W4 CS-join, W5 ET-bind,
  L1 trailing-whitespace reset, and override/isolate controls (RLO as
  transparent BN, trailing LRI L1-reset, LRI..PDI sequence, RTL isolate
  tail, non-resetting trailing ON); PASS / exit 0.
  Regression: demo.craft builds (--os-binding posix), lib.craft stays 4/4,
  p3_rich2 runs PASS, p3_rich1/p3_text/p3_spec_measure/p2_cell/p2_grid/
  p2_draw/p2_sanitize build+PASS.
- P3.6 (done): `engine/metrics.blood` (331) ported to `src/engine/metrics.craft`.
  Public API: probe memo `probe_key` / `probe_get` / `probe_put` (open-addressing
  u64->u64 table in `Laid.probe_keys/vals/gens` + `probe_gen`, generation-gated
  slots, on-demand growth to PROBE_INIT_CAP 256, capped at PROBE_MAX_CAP 262144
  with half-capacity insert dropping; the 0xFFFF_FFFF wrap re-zero is the
  P1.4 `laid_reset_probe_memo` in slab.craft), plus `layout_to_u16`,
  `clamp_axis`, `layout_insets`, `is_container`, `tui_is_printable_ascii`,
  `tui_rich_text_span`, `line_bounds`, `range_metrics`,
  `range_wrapped_height`, `text_metrics`, `wrapped_height`,
  `rich_wrapped_height`, `row_has_width_dependent_child`, `row_has_w_dep`,
  `lower_ascii`. Module-private: `probe_hash`, `probe_grow`, `text_bounds`,
  `span_range`, `has_w_dep_h`, `find_byte_in_range`. Deviations: (1) Blood's
  by-value `d: Decl` / `mut l: Laid` params are `&Decl` / `^Laid` borrows
  (Craft has no mut value params; these structs own Vecs so they are not Copy).
  (2) Blood's priv helpers `span_range` (measure.blood, P4.2) and
  `has_w_dep_h` (place.blood, P4.3) are local copies here, flagged in their
  doc comments; P4.2/P4.3 should converge on one definition. (3) The
  functions Blood kept priv that the demo exercises directly (probe_key/get/
  put, layout_*, is_container, range_*, text_metrics, wrapped_height,
  rich_wrapped_height, row_has_*) are pub — Craft visibility is per module,
  no package-internal tier; engine-internal by convention (P3.4 precedent).
  (4) `tui_is_printable_ascii` takes `str` not `[u8]` (no str->slice coercion;
  str indexes to u8 bytes anyway). (5) `std.simd.u8x32` scan and
  `std.bytes.find_byte` are scalar loops (`find_byte_in_range`). (6)
  `@inline`/`@overflow(wrap)` have no Craft counterpart. (7) NOT wired into
  lib.craft — engine-internal, consumed by path like packed/slab. Demo:
  demos/p3_metrics.craft (probe_key packing + bounds, hit/miss/overwrite,
  generation bump invalidation, 0xFFFF_FFFF wrap via Laid.clear with backing
  capacity retained (zero-alloc warm path), 300-key growth past PROBE_INIT_CAP,
  PROBE_MAX_CAP half-capacity insert drop, line_bounds CRLF/bare-CR/EOF cases,
  tui_is_printable_ascii bounds, range_metrics ASCII/CJK/multi-line/empty/
  clamped, range_wrapped_height width-0/word-split/hard-break/CJK-atomic,
  Decl-level text_metrics/wrapped_height/tui_rich_text_span contiguous+gapped/
  rich_wrapped_height/layout_insets border+pad and Divider/clamp_axis
  malformed bounds/layout_to_u16 saturation/is_container/row_has_* sibling
  walks; PASS / exit 0). Regression: demo.craft builds (--os-binding posix),
  lib.craft stays 4/4, p3_bidi/p3_rich2/p3_rich1/p3_text/p3_spec_measure
  build+PASS, p1_slab still PASS.
- P4.1 (done): `engine/flex.blood` (442) ported to `src/engine/flex.craft`.
  Public API: `main_fill_weight`, `give_remainders`, `tui_viol_step`,
  `solve_main_axis` (the Blood-`priv` solver bodies `solve_overflow` /
  `solve_fill_multi` and the remainder-heap internals stay module-private).
  Main-axis Fill largest-remainder distribution (binary heap over
  `Laid.rem_node`/`rem_val`/`rem_ord`, ties by declaration order), CSS
  flexbox min/max freeze (`tui_viol_step` positive/negative violation
  accumulators), proportional overflow scaling with a min-floor reservation
  pass, and the Fixed/Percent/Hug `main_fixed` sizing — all operating on the
  P1.4 `Decl`/`Laid` slabs. Deviations: (1) Blood's by-value `d: Decl` /
  `mut l: Laid` params become `&slab.Decl` / `^slab.Laid` (Craft has no `mut`
  value params; these structs own Vecs). (2) `std.u64.saturating_*` become
  module-private `sat_add`/`sat_mul`/`sat_sub` (Craft arithmetic wraps).
  (3) **DEVIATION (deferred to P4.2/P4.3):** Blood's horizontal `Hug` branch
  probes width-dependent children via `row_child_height` + `width_for_height`
  (measure.blood/place.blood) and its vertical `Hug` arm calls
  `col_auto_height`; those passes are not ported yet, so `main_fixed` falls
  back to the measured `pref_w`/`pref_h` clamped to `[min,max]` — identical to
  Blood whenever the child's width is height-independent. TODO(P4.2) markers
  flag the slots; `inner_cross`/`parent_align`/`depth` are threaded through so
  the probe path slots in without a signature change. (4) `@inline` has no
  Craft counterpart; Blood `loop`/`for..in` become `while true`/counted
  `while`; `.to_u64()` on u16 fields becomes `as u64`. (5) NOT wired into
  lib.craft — engine-internal, consumed by path like packed/slab/metrics.
  Demo: demos/p4_flex.craft (equal + weighted Fill largest-remainder with
  tie-break, CSS min-freeze [8,2] and max-freeze [3,7], mixed Fixed+gap+Fill,
  Percent, horizontal + vertical Hug, proportional overflow scaling with
  remainder tie-break, overflow with reserved floors, overflow starving a
  fill, overflow min-floor freeze, gap shrink to 0, overlay skip, sole-Fill
  max cap and min-wins, FillWeight(0)->1, direct give_remainders heap + fast
  path + no-ops, direct tui_viol_step cap/saturate/silent, direct
  main_fill_weight axis selection; PASS / exit 0). Regression: demo.craft
  builds (--os-binding posix), lib.craft stays 4/4, p3_metrics/p3_rich2/
  p1_slab/p1_packed build+PASS.
- P4.2 (done): `engine/measure.blood` (445) ported to `src/engine/measure.craft`.
  Public API: `layout_measure` (post-order intrinsic pass; writes `pref_w`/
  `pref_h`/`base_pref_w`, queues nested `Overlay` children into `Laid.ov_stack`,
  flags `w_dep_h` and resolves height-capped width via `width_for_height`),
  `height_for_width` (height-for-width solver: wrapped Text/RichText line
  counts through auto-height Box/Row/Col/Scroll, Row cross-height re-probe
  loop bounded by `reprobe_budget`), `width_for_height` (width-for-height dual:
  active vertical scrollbar widths through Scroll/Box/Row/Col/Overlay), and the
  supporting resolvers `pref_height_for_width`, `child_height_for_width`,
  `col_auto_height`, `row_child_uses_wrapped_h`, `row_child_height`,
  `cross_span_opt`, `cross_span_with_pref`, `cross_align_offset`,
  `resolve_child_axis`, `resolve_node_w`, `resolve_node_h`, `reverse_u32`,
  plus the pulled-forward scroll cluster `scroll_bar_enabled`,
  `scroll_has_definite_h`, `scroll_child_h`, `scroll_measure_h`,
  `scroll_needs_bar`, `scroll_bar_extra_w`, `scroll_w_expands`,
  `layout_base_pref_w`, `height_cap`, `child_width_for_height`,
  `resolve_fitted_size`, `reverse_u32`. Deviations: (1) Blood's by-value
  `Decl`/`mut Laid` params are `&Decl`/`^Laid` (P4.1 precedent); read-only
  helpers take `&Laid` and call sites reborrow with `&*l`. (2) The priv
  helpers `span_range`/`has_w_dep_h`/`text_bounds` converge on the single
  definitions in metrics.craft (made `pub` in P4.2 — the P3.6 convergence
  note), and `Laid.width_method` lands in slab.craft fulfilling the
  TODO(P3.1) (default `.Unicode`, Blood's slab.blood default). (3) The
  scroll/`width_for_height` cluster is pulled forward from place.blood
  (P4.3)/hit.blood (P7.1) so the measure pass is 1:1 with Blood; it is
  `pub` for P4.3 to migrate into place.craft or reuse from here. (4)
  DEVIATION: flex.craft's TODO(P4.2) probe slots stay deferred — Craft
  rejects import cycles (E202) and measure.craft includes flex.craft for
  `solve_main_axis`, so `main_fixed` cannot call back into the measure
  pass until a later task breaks the cycle; the fallback stays identical
  to Blood whenever the child's size is height-independent. (5)
  Or-pattern arms are split (Divider/DividerV, Spacer/Canvas, Col/Overlay,
  Fill/FillWeight); the five container kinds share the module-private
  `container_measure_axes` helper. (6) `std.u64.saturating_sub` -> private
  `sat_sub`; `std.num.min/max` -> if/else. (7) NOT wired into lib.craft —
  engine-internal, consumed by path like packed/slab/metrics/flex. Demo:
  demos/p4_measure.craft (text intrinsic + Fixed override + min/max clamp;
  Col/Row/Box aggregation + gap; border/pad chrome + Divider/Progress/
  Spacer/Button/Badge/Input single+multiline+targeted-line; hfw text at
  widths 0/4/5/10/12 + no-wrap + border + depth guard; hfw Box child
  resolution + Col cross clamp + Row overflow scaling + no-dependent-child
  early return; Scroll width_for_height scrollbar column (10+1) under
  height cap with base_pref_w retention + w_dep_h flag + probe memo hit;
  Overlay ov_stack queueing + deferred measure + reverse_u32; RichText
  contiguous/gapped/wrapped; direct resolve_child_axis/resolve_node_w/h/
  cross_align_offset/height_cap/layout_base_pref_w/scroll_w_expands/
  scroll_has_definite_h/col_auto_height/row_child_height/cross_span_opt
  units; PASS / exit 0). Regression: demo.craft builds (--os-binding
  posix), lib.craft stays 4/4, p4_flex/p3_metrics/p1_slab build+PASS.
- P4.D (done): demo.craft upgraded onto the P4 engine layout. The hand-positioned
  `panel_rect` / `paint` / `paint_count` drawing is gone; each frame the demo
  re-declares a small `Decl` tree and runs `place.layout`, then paints only the
  rectangles the pass wrote into `Laid`. Tree shape (8 nodes, fixed):
  `root Box fill/fill` (the viewport) > `card Col Fixed(40)/Fixed(9)` with
  `BORDER_ROUNDED` > `title Text`, `rule Divider`, `count RichText`, and
  `hints Col` (`JUSTIFY_END`) holding the two `Text` key hints. Per frame:
  `decl.clear()` + rebuild -> `place.layout(&decl, cols, rows, ^laid)`, which
  runs `Laid.prepare`, the post-order measure pass (P4.2) over every root and
  the pre-order placement pass (P4.3), whose `place_stack` calls the P4.1
  `solve_main_axis`. `paint_node` recurses the tree and turns each node into
  cells with the P2.3 primitives: `draw_box` for a bordered container,
  `draw_divider_h` for the rule, `put_str_clipped` for a `Text`, and
  `put_str` per span for the `RichText`.
  Deviations / notes: (1) the one-column inner margin moved from the card to
  the leaf rows, so the `Divider` still spans the card's whole inner width and
  its tees land on the frame exactly as before; the leaf text boxes come out at
  the same 36 cells as P3.D's hand-computed `avail`. (2) P3.D's `tokens/text`
  `fit`-with-ellipsis truncation is replaced by `draw.put_str_clipped` against
  the placed text box — the rect now *is* the clip, and the call is
  allocation-free per frame. (3) The count readout moved from a `RichDoc` to a
  `RichText` node: two `RichSpan`s over one slice of `Decl.text`, each carrying
  its own colour lane, with the SGR mask in the parallel `Decl.span_attr` (so
  `RichSpan` stays 16 bytes). Span widths still come from
  `tokens/measure.str_width_with`. (4) The card is `Fixed`-sized inside a
  fill-sized root, which is what reproduces P3.D's "shrink to the terminal"
  behaviour through `resolve_node_w`/`resolve_node_h` instead of a manual `min`.
  (5) **Port bug fixed in `src/engine/place.craft`** (see the note below): the
  `place_stack` cross-axis probe passed `horizontal_parent = true` unconditionally.
  Verification: `craft build --os-binding posix examples/tui/demo.craft` exit 0;
  `printf 'q' | ./demo` exit 0 (headless message); rendered under a pty at
  80x24 / 20x6 / 5x3 — card shrinks with the viewport, title on row 1, rule with
  tees on the frame on row 2, `Count: N` on row 3, both hints pushed to the last
  two content rows by `JUSTIFY_END`, rounded frame closed; counter logic
  unchanged (`+`/`=`/up-arrow increment, `-`/down-arrow decrement clamped at 0,
  `q`/`Q`/Esc/Ctrl-C quit, alt-screen + cursor restored on exit).
- **BUGFIX (found by P4.D) — `src/engine/place.craft`, `place_stack`:** the
  cross-axis probe called `meas.cross_span_with_pref(..., true, true)`,
  hard-coding `horizontal_parent`. Blood's `place.blood:89` passes `horizontal`.
  With the constant `true`, a vertical `Col` resolved its children's *width*
  from their *height* sizing and preferred width, so every `Col` child came out
  hug-width instead of filling the cross axis (a `Fill`-width `Text` in a
  `Fixed(40)` card measured 17 cells, not 38). One-word fix to `horizontal`;
  `Row` layout is unchanged, and the P4.3 demo's `Col` cases all use hug-width
  children so they were insensitive to it (p4_place/p4_measure/p4_flex still
  build and PASS).

- P4.D fix (kept, outside demo-only scope): `place.craft` `place_stack` passed
  `horizontal_parent = true` unconditionally; corrected to Blood's `horizontal`
  (place.blood:89). Vertical `Col`s were resolving child widths from height
  sizing (Fill-width children came out hug-width). Verified by the P4.D agent;
  P4 demos insensitive but the fix matches Blood exactly.
- P5.1 (done): `engine/scratch.blood` (661) ported to `src/engine/scratch.craft`
  — the rasterizer scratch model. Public API: saturating geometry/clip helpers
  (`has_visible_area`, `shifted_clip`, `clipped_area`, plus internal
  `sat_add`/`sat_add_u64`/`neg_mag`/`add_ok`/`imax`/`imin`),
  `spans_sorted_disjoint`, the reusable `PaintScratch` workspace
  (`PaintScratch.new` / `PaintScratch.clear`), the O(M log M) sweep-line
  flattener `flatten_spans_into_scratch` (declaration-order precedence: later
  non-zero fg/bg wins, attr bits OR'd across active spans via per-bit refcounts
  and fg/bg max-heaps), `flatten_spans_append`, and the style resolver `span_at`
  (sorted-disjoint fast path or flattened-run path). Deviations: (1) Blood's
  by-value `mut sc: PaintScratch` / `mut out: Vec(..)` in-out params are
  `^PaintScratch` / `^vec.Vec(..)` exclusive borrows (Craft has no `mut` value
  params); read-only `Decl`/span/attr params are `&..`. (2) `std.i64.MAX`/`MIN`
  become `I64_MAX`/`I64_MIN` constants (`I64_MIN = -I64_MAX - 1` to avoid an
  overflowing literal); `std.num.min/max<i64>` become local `imin`/`imax`; Craft
  integer arithmetic wraps (no signed-overflow UB), matching Blood's machine-i64,
  so the saturating helpers are written identically to the source. (3)
  `PaintScratch`'s sweep buffers are `pub` fields (Craft visibility is per-module
  with no package-internal tier; P3.4/P3.6 precedent) — engine-internal by
  convention. (4) `@inline(always)` has no Craft counterpart. (5) DEFERRED to
  P5.2/P5.4: the grid-drawing entry points `put_range`, `put_scrolled`,
  `put_scrolled_spans`, `paint_skip_cols`, `next_draw_piece`, and the private
  `ScrolledSpanSpec` — they need `terminal.Grid` + `terminal.put_str_range`/
  `put_char` + `terminal.next_cluster_piece` with a per-grid `width_method`, which
  the ported two-lane grid does not expose yet (cluster segmentation fixed to
  Blood's `Unicode`; see grid.craft). The self-contained scratch model, geometry,
  and flattening are the P5.1 deliverable. NOT wired into lib.craft —
  engine-internal, consumed by path like packed/slab/metrics/flex/measure/place.
  Demo: demos/p5_scratch.craft (geometry/clip: has_visible_area inside/disjoint/
  zero-width/empty-clip/left-overlap, shifted_clip clamp + outside-empty,
  clipped_area viewport clamp/interior/outside; spans_sorted_disjoint true +
  overlap; flatten single span (run bounds + style), warm-frame reuse (clear
  empties runs but retains run/event capacity, re-flatten same result with no
  realloc), overlapping-span sweep (A=[0,4)fg=1, B=[2,6)fg=2 over [0,6) -> runs
  [0,2)fg=1 + [2,6)fg=2), span_at over sorted-disjoint spans (rel=0/3/4/past-end)
  and over flattened sweep runs (run0/run1/past-end), empty/sentinel states
  (lo==hi, out-of-range span, empty span list -> no runs), flatten_spans_append
  (count + appended span/attr runs); PASS / exit 0). Regression: demo.craft builds
  (--os-binding posix), lib.craft stays 4/4, p1_slab/p4_place/p4_measure build
  and run.
- P5.2 (done): `engine/text.blood` (540) ported to `src/engine/text.craft` —
  the engine's plain + rich text line rasterization. Public API:
  `ELLIPSIS`, `cell_style`, `align_offset`, `needs_align`, `ascii_run_end`,
  `trim_line`, `paint_line`, `text_low_sel_attr`, `paint_text`,
  `rich_span_style`, `rich_style_at`, `rich_span_link_range`, `RichLinkCache`
  (+ `RichLinkCache.empty`), `stamp_rich_link`, `RichSpanRun`, `RichLineRect`,
  `put_rich_range`, `paint_rich_line`, `paint_rich`.
  ALSO LANDED (the P5.1 deferral): `scratch.put_range` + its private
  `paint_skip_cols` helper and `scratch.grid_width_method()` in
  `src/engine/scratch.craft` — Blood keeps them there and `text.craft` is their
  first consumer. `put_scrolled` / `put_scrolled_spans` / `next_draw_piece` /
  `ScrolledSpanSpec` stay deferred to P5.3/P5.4 (only widgets/raster use them).
  Deviations: (1) **width method.** Blood reads `g.width_method` off the grid
  for every wrap/width query; the ported two-lane grid has no such field and
  fixes cluster segmentation to Blood's `Unicode` behaviour (P2.2/P2.3). Both
  modules resolve `scratch.grid_width_method()` (one definition) instead of
  threading a parameter Blood does not have; P12 can swap the constant for a
  real per-grid method. (2) **Style type.** Blood's `terminal.Style` is this
  port's `terminal.cell.Style` (`fg`/`bg`/`attr`), but `packed.raw_to_term_style`
  returns the *public* `style.Style`, which `draw.put_str_range` cannot take —
  so `text.cell_style(fg, bg, attr)` is the packed-lane -> cell-style bridge
  (`cell.unpack_color` + the `Attr` wrapper) that every `paint_*` uses.
  (3) `paint_skip_cols` steps whole grapheme clusters under every method:
  Blood's `terminal.next_cluster_piece` (the `Wcwidth`/`NoZwj` piece split) is
  not ported; the `(next_byte, skipped, last_nonzero_start)` triple is unchanged
  for the whole-cluster path. (4) `scratch.put_range` widens the ported
  `draw.put_str_range`'s `u32` end column back to Blood's signed `i64`
  (`cap_u32` clamps the `u64` cell count for the `u32` draw API). (5) Blood's
  by-value `mut g: terminal.Grid` / `mut cache: RichLinkCache` in-out params are
  `^grid.Grid` / `^RichLinkCache` exclusive borrows; read-only `Decl`/`Theme`
  are `&..`; `d.text` (a growable `str`) is slab's `std/str.String` read via
  `.as_str()`. (6) `TuiStyle.cut` yields the public `style.Cut` while the tokens
  trim wants `measure.Cut`, so `cut_of` bridges the two mirrors of that enum
  (packed.craft keeps returning `style.Cut` — p1_packed asserts on it).
  (7) `std.text.Char(0x2026)` is the bare `u32` `ELLIPSIS`; `std.u64.MAX` and
  `std.num.min<i64>` are the literal / local `imin_i64`; the `std.simd.u8x32`
  lane scan in `ascii_run_end` is a scalar loop with identical semantics.
  (8) `@derive(Copy)` / `@inline` have no Craft counterpart; `RichLinkCache` /
  `RichSpanRun` / `RichLineRect` fields are `pub` (per-module visibility, no
  package-internal tier — P3.4/P3.6/P5.1 precedent). (9) Craft cannot resolve an
  enum-typed `pub const` across units (E399), which is why
  `scratch.grid_width_method()` is a function and not a constant.
  NOT wired into lib.craft — engine-internal, consumed by path like
  packed/slab/metrics/flex/measure/place/scratch. Demo:
  demos/p5_engine_text.craft (ascii_run_end plain/space/newline/lead-byte/mark/
  lim-clamp/empty; align_offset centre/right/start/overflow + needs_align;
  trim_line fast path / ellipsis head / reversed range; paint_text single line +
  fg lane + nothing past the text, hard-broken lines, inner_h row clip, centre
  and right alignment insets, Cut.Right U+2026 truncation, SFLAG_WRAP over three
  words; paint_rich per-span fg lanes + per-span attr from `span_attr`, wrapped
  contiguous spans falling back to the node fg, single-span ellipsis taking the
  span style, gapped spans drawn end to end, OSC 8 link stamping over the run
  (and stopping at its end), unlinked spans stamping nothing; rich_span_style /
  rich_style_at / rich_span_link_range units; text_low_sel_attr off / truecolor /
  mono bold+reverse; scissor-rect clipping of rows and of the run's right edge;
  wide (double-cell) U+754C placement in a plain run and across two rich spans
  (2-cell width, width-0 continuation cell, the following scalar shifted by it),
  and the right-edge straddle case where the trim stops before a wide glyph;
  PASS / exit 0). Regression: demo.craft builds (--os-binding posix) and runs
  headless exit 0, lib.craft stays 4/4, p5_scratch/p4_place/p4_measure/p4_flex/
  p3_metrics/p3_bidi/p3_rich2/p3_rich1/p3_text/p3_spec_measure/p2_cell/p2_grid/
  p2_draw/p2_sanitize/p1_style/p1_theme/p1_packed/p1_slab all build + PASS.
- P5.3 (done): `engine/widgets.blood` (278) ported to `src/engine/widgets.craft`
  — the leaf-control rasterizers (divider, button, badge, progress, input,
  scrollbar). Public API: `RawRect`, `WidgetPaint` (both defined in Blood's
  raster.blood/P5.4 but consumed here first; P5.4 should reuse, not re-declare),
  `paint_divider`, `paint_button`, `paint_badge`, `paint_progress`,
  `paint_input`, `paint_scrollbar`, plus the private `eighth_glyph` /
  `primary_contrast_fg` / `border_of` / `sat_sub` / `imin` helpers.
  ALSO LANDED (the P5.1/P5.2 deferrals, whose only consumers are these
  widgets): `scratch.craft` gains `ScrolledSpanSpec`, `put_scrolled`,
  `put_scrolled_spans`, `next_draw_piece` (private), and a private
  `cell_style_of` lane-bridge; `sat_add_u64` became `pub` for the scrollbar
  track maths. NEW `src/engine/hit.craft`: `tui_scroll_has_bar` pulled forward
  from hit.blood (P7.1) because `paint_scrollbar` gates on it — the P4.2
  pull-forward pattern; P7.1 should EXTEND that file (like P3.5 did with
  bidi.craft), not redefine it. `packages/terminal/src/grid.craft` gains three
  additive accessors the widgets need: `Grid.glyph_mode()` /
  `Grid.set_glyph_mode()` (the `glyphs` field was private; the widgets branch
  on `Glyphs.Ascii`) and `Grid.cursor()` (so the demo can assert
  `paint_input`'s hardware-cursor placement). Deviations: (1) `WidgetPaint` /
  `RawRect` live in widgets.craft instead of raster.blood (P5.4 not yet
  ported; noted for P5.4). (2) `next_draw_piece` steps whole grapheme
  clusters: Blood's `terminal.next_cluster_piece` piece-split under
  `Wcwidth`/`NoZwj` is not ported and the grid fixes segmentation to
  `Unicode` (P2.2/P2.3 precedent, same fallback as `paint_skip_cols`), so one
  piece == one cluster; identical behaviour under the fixed method.
  (3) `scratch.craft` cannot import `text.craft` (it includes scratch — E202
  cycle), so `put_scrolled_spans` carries a private duplicate of the
  lane->cell-style bridge that `text.cell_style` provides. (4) `border_of`
  bridges `packed.border_kind`'s minimal `border.craft` `Border` (P1.1) to
  the draw API's `cell.craft` `Border` (P2.1) — same four variants.
  (5) Blood's by-value `mut g: terminal.Grid` / `d: Decl` / `l: Laid` /
  `sc: PaintScratch` params are `^grid.Grid` / `&slab.Decl` / `&slab.Laid` /
  `^PaintScratch`-or-`&PaintScratch` borrows; `g.cols`/`g.rows` are the
  ported grid's `g.w`/`g.h`. (6) Blood's `priv` helpers are `pub` where the
  demo asserts on them (Craft has no namespace-private; P3.6/P5.1 precedent).
  (7) NOT wired into lib.craft — engine-internal, consumed by path like
  packed/slab/metrics/flex/measure/place/scratch/text. Demo:
  demos/p5_widgets.craft (composed 40x20 screen — Col of divider + button +
  badge + progress + focused input + scroll-with-scrollbar over five text
  lines — run through `place.layout`, every composed rect/inner/content_h/
  scroll_bar state asserted against hand-computed values, then every widget
  rasterized and its glyphs/fg lanes/attr bits asserted: divider U+2500 rule
  in border colour, button centred "Save" with theme-text fg, badge "NEW",
  progress 500/1000 = 6 full blocks + 6 light shade in accent/faint, input
  "hello" + hardware cursor parked at (2,6), scrollbar thumb U+2588 x3 /
  track U+2502 x3 in the right column; offset-2 scrollbar thumb shift;
  ASCII fallbacks ('-'/'#'/'|'); 125/1000 eighth-block partial (U+258C);
  disabled button (faint+DIM), primary button (contrast fg + BOLD), active
  mono button (BOLD+UNDERLINE+REVERSE); placeholder input (faint fg/attrs);
  multiline input with scroll_y=1; sorted-disjoint and overlapping rich-span
  inputs (sweep-line precedence); `put_scrolled` skip + wide-glyph lead pad;
  `tui_scroll_has_bar` true/false/disabled cases; full UTF-8 dump of the
  composed screen; PASS / exit 0). Regression: demo.craft builds
  (--os-binding posix) and lib.craft stays 4/4; p5_engine_text/p5_scratch/
  p4_place build+PASS; full demo sweep 20/20 build+PASS.
- P5.4 (done): `engine/raster.blood` (649) ported to `src/engine/raster.craft`
  — node/child rasterization (borders, backgrounds, clipping, dispatch).
  Public API: `paint_node` + `NodePaint` (the per-node raster pass; `pub` for
  the demo and the P5.5 surface entry) and `clips_children` (SFLAG_CLIP or
  Scroll/Input/Overlay kind). Module-private: `paint_children` (bg-clean fast
  path + axis/disjointness bookkeeping), `scroll_slot`, `apply_scroll`,
  `ov_line`, `clear_partial_bg`, `clear_surface`, `draw_clipped_border`,
  `draw_border`, `paint_leaf`, and the `PaintAxis`/`ChildPaintPass`/
  `PartialBg`/`SurfaceSpec`/`BorderSpec`/`LeafSpec` records. ALSO LANDED
  (additive visibility/pull-forward in existing engine modules): scratch.craft
  `sat_add`/`add_ok` became `pub` (the P5.3 `sat_add_u64` precedent); hit.craft
  gained `tui_scroll_content_w` pulled forward from hit.blood (P7.1 extends
  that file rather than redefining it); widgets.craft `border_of`/
  `primary_contrast_fg` became `pub` so the rasterizer's border-contrast path
  reuses them. `RawRect`/`WidgetPaint` are reused from widgets.craft (the P5.3
  hand-off note), not re-declared. Deviations: (1) Blood's by-value
  `mut g: terminal.Grid` / `mut sc: PaintScratch` in-out params are
  `^grid.Grid` / `^scratch.PaintScratch` exclusive borrows; read-only
  `Decl`/`Laid` are `&..`; `theme: tui.Theme` stays a value param. (2) Blood's
  `terminal.Style` draw style is this port's `terminal.cell.Style`; the
  packed-lane bridge is `text.craft`'s `cell_style` (P5.2 precedent) —
  `packed.raw_to_term_style` returns the public `style.Style`, which the grid
  cannot consume. (3) Blood's `g.cols`/`g.rows` are the ported grid's
  `g.w`/`g.h`; `g.glyphs is .Ascii` reads go through `Grid.glyph_mode()`.
  (4) Blood's `tui.Axis` is `style.craft`'s `Axis`; its private `PaintAxis`
  (Stack/Row/Col) stays module-private. (5) Or-patterns are buggy in craft
  0.1.0, so Blood's `kind is .Divider | .DividerV` tests and the multi-variant
  match arms are written as `||`/if-else chains. (6) `std.i64.MAX` is a local
  `I64_MAX`; `std.num.min/max<i64>` are local `imin`/`imax`. (7) `@derive(Copy)`
  /`@inline` have no Craft counterpart (value structs are already Copy).
  (8) NOT wired into lib.craft — engine-internal, consumed by path like
  packed/slab/metrics/flex/measure/place/scratch/text/widgets. Demo:
  demos/p5_raster.craft (clips_children truth table; a viewport-root + fixed
  12x5 rounded card tree through the real measure+place driver — border
  corners/edges, hello/divider/ok glyphs, border/text fg lanes, bg fill lane,
  untouched outside, clip-stack restore, contained return; SFLAG_CLIP child
  truncation vs the no-flag control; scroll offset_y shifting a child; overlay
  skipped as a child / painted direct at depth 0 / skipped at depth>0; bg
  inheritance to a child with no bg; button leaf dispatch; full UTF-8 dump;
  PASS / exit 0). Regression: demo.craft builds (--os-binding posix), lib.craft
  stays 4/4, p5_widgets/p5_engine_text/p5_scratch build+PASS.
- P5.5 (done): `engine/surface.blood` (279) ported to `src/engine/surface.craft`
  — root/overlay paint entry points, node bounds, canvas-layer helpers.
  Public API: `paint_base_with_scratch` / `paint_base` (root background + every
  non-overlay root node, cursor/clip stack cleared first, one repaint on a
  mid-frame link-table rollover), `paint_overlay_node` (single overlay incl.
  backdrop dim), `paint_overlays_with_scratch` / `paint_overlays` (all declared
  overlays in order), `paint_with_scratch` / `paint` (base + overlays),
  `canvas_owner_overlay` (nearest enclosing Overlay or NO_NODE), `node_bounds`
  ((inner origin, visible rect, visible inner) via the clipping/Scroll ancestor
  walk), `node_visible_inner_rect`, `active_canvas_range` (half-open slice of
  `d.canvases`). Module-private: `paint_base_once`, `dim_color`, `dim_backdrop`
  (RGB channels scaled by (255-alpha)/255; DIM attr bit OR'd into lane a for
  non-RGB-fg cells; changed rows marked damaged), `paint_overlay_node_with_scratch`,
  `collect_ancestor_chain`, `box_contains`. ALSO LANDED (additive visibility):
  raster.craft `apply_scroll` became `pub` (P5.5 `node_bounds` consumes it;
  P3.6/P5.1 per-module-visibility precedent, engine-internal by convention).
  Deviations: (1) Blood's by-value `d: Decl` / `l: Laid` / `theme: tui.Theme` /
  `mut g: terminal.Grid` / `mut sc: PaintScratch` params are `&slab.Decl` /
  `&slab.Laid` / `theme.Theme` / `^grid.Grid` / `^scratch.PaintScratch` (Craft
  has no `mut` value params; P5.4 precedent). (2) Blood's `g.cols`/`g.rows` are
  the ported grid's `g.w`/`g.h`. (3) The base-fill clear goes through
  `text.craft`'s `cell_style` lane bridge (P5.2 precedent): Blood's
  `raw_to_term_style(0, base, 0)` is `etext.cell_style(0, t.base.raw, 0)` for
  `draw.clear_rect`; `theme.base.is_default()` selects it vs `grid.clear()`.
  (4) Blood's private `box_contains` (hit.blood) is a local copy in
  surface.craft — P7.1 extends hit.craft and should converge on one definition.
  (5) `ui.tokens.CELL_ATTR_SHIFT` is restated as a local `CELL_ATTR_SHIFT: u64
  = 32` (cell.craft/draw.craft precedent; the tokens package carries no lane
  shifts). (6) Blood's `mut chain: [u32; 128]` in-out param is a `^[128]u32`
  exclusive borrow; Craft arrays zero-init on declaration, so the `[0u32; 128]`
  literal is dropped. (7) NOT wired into lib.craft — engine-internal, consumed
  by path like packed/slab/metrics/flex/measure/place/scratch/text/widgets/
  raster. Demo: demos/p5_surface.craft (viewport root + rounded 12x5 card with
  hello/divider/ok + centered 7x3 MODAL overlay through the real measure+place
  driver; one-pass `paint` with alpha 0 asserting card/modal rounded corners,
  edges, rails, glyphs, ansi bg lanes, untouched surroundings, hidden cursor;
  two-pass `paint_base`+`paint_overlays`; backdrop alpha 128 over hand-seeded
  cells asserting rgb(255,0,0)->rgb(127,0,0), (128,64,32)->(64,32,16), DIM bit
  OR'd into non-RGB-fg lane a, RGB-fg cell keeps attr 0, modal repaints
  undimmed; `node_bounds`/`node_visible_inner_rect` for hello (plain), modal
  text (overlay-clipped), root (full viewport), out-of-range node (zeroed),
  and a hand-laid scroll tree with offset_y=1 (t0 clipped out: origin y=-1,
  zero rects; t1 lands at y=0); `canvas_owner_overlay` (overlay-owned /
  base / self); `active_canvas_range` (unfiltered / selected / out-of-bounds);
  warm `paint_with_scratch` reuse; full UTF-8 dump; PASS / exit 0).
  Regression: demo.craft builds (--os-binding posix), lib.craft stays 4/4,
  p5_raster/p5_widgets/p5_engine_text/p5_scratch build+PASS.
- P5.6 (done): `tui/canvas.blood` (81) ported to `src/engine/canvas.craft`.
  NOTE ON THE SOURCE PATH: the task brief said `engine/canvas.blood` (593
  lines); upstream the file is `refs/blood/pkg/tui/canvas.blood` (81 lines) —
  a sibling of `engine/surface.blood`, in namespace `tui`, not `tui.engine`.
  Everything it reads (`active_canvas_range`, `node_bounds`) is P5.5's
  `surface.craft`, so it lands as a sibling engine module.
  Public API: `node_visible_rect`, `canvas_area`, `canvas_area_by_tag`,
  `canvas_origin`, `paint_canvas`, `paint_each_canvas`, plus the two protocols
  the paint entries need (`CanvasPainter(V)` / `CanvasWalker(V)`).
  Deviations: (1) Blood's by-value `d: tui.engine.Decl` / `l: tui.engine.Laid`
  params are `&slab.Decl` / `&slab.Laid` and `mut g: terminal.Grid` is
  `^grid.Grid` (P5.4/P5.5 precedent). (2) Blood's `slot.node.to_u64()` is
  `slot.node as u64` (the ported `CanvasSlot.node` is already `u32`).
  (3) `vis.is_empty()` is `area.Area.is_empty(vis)`. (4) **The callback params
  are protocols, not closures**: Craft closures need explicit capture lists and
  storage annotations and nothing in this port uses them, so `paint_canvas` /
  `paint_each_canvas` take a visitor `ref(V)` constrained by `CanvasPainter` /
  `CanvasWalker` — the same shape as the `RichMeasurer` protocol seam in
  rich_text.craft. Implementors write `fn T.method(self: ref(T), ...)`, alias
  it in `implement canvas.CanvasPainter(T) { const method = T.method; }`, and
  call `canvas.paint_canvas(T, &d, &l, id, ^g, &t)`. Because the protocol hands
  out `ref(V)`, visitors are pure — their effect is observable only in the grid
  cells (the P5.6 demo asserts exactly that). (5) Blood's
  `defer { terminal.pop_clip(mut g) }` is an explicit `g.pop_clip()` after the
  visitor call: neither entry returns between push and pop, so the clip stack
  stays balanced without `defer` (and `defer` is block-scoped in Craft anyway).
  (6) `g` is re-borrowed (`^g`) at each visitor call so the enclosing function
  can still pop the clip afterwards. (7) `@inline` has no Craft counterpart.
  (8) NOT wired into lib.craft — engine-internal, consumed by path like
  packed/slab/metrics/flex/measure/place/scratch/text/widgets/raster/surface.
  Demo: demos/p5_canvas.craft (frame A: 20x10 viewport + 12x6 panel + 12x2
  strip, both declared as canvas slots with their own Id/tag; frame B: 10x6
  viewport + 8x3 Scroll + two 4x1 rows with a recorded 1-row scroll offset.
  `canvas_area` / `canvas_area_by_tag` / `node_visible_rect` / `canvas_origin`
  plain, unknown-id, unknown-tag, `active_canvas_slot`-filtered and scrolled
  cases incl. the negative origin `(0,-1)` and the empty-rect `None`; then
  `paint_canvas` bracketing the panel and drawing a fill + top rule + left rule
  + "canvas" text, asserting every cell inside the clip and the untouched cells
  outside it (col 12, the strip row, the far corner) plus the restored clip
  rect; `paint_each_canvas` over both canvases where each visitor *changes the
  clipping state* (pushes a 4x2 band clip, marks it, pops) and the band marker
  vs the tag glyph vs the other canvas are all asserted; and a scrolled-out
  canvas painting nothing). PASS / exit 0.
  Regression: demo.craft builds (--os-binding posix), lib.craft stays 4/4,
  p5_surface/p5_raster/p5_widgets/p5_scratch/p5_engine_text build+PASS.

- P5.D (phase-5 demo): demo.craft routes all drawing through the P5 render
  stack — Decl tree + place.layout per frame, then surface.paint_with_scratch
  driving the P5.4 node rasterizer (borders/backgrounds/clips) and the P5.2/
  P5.3 text/widget rasterizers; the hand-rolled painter and unused draw/meas/
  met/area imports removed. Retained PaintScratch keeps warm frames alloc-free.
  Note: canvas.craft (P5.6) deliberately unused — its layered-canvas API has
  nothing to layer in this single-tree demo; surface entry is the driver.
  Counter logic, headless path and push_frame encoder unchanged.

- Ground rule (added after P5.D): terminal-interaction verification uses
  pty-based tests via `examples/tui/tests/pty_harness.py` (reference:
  `examples/tui/tests/test_demo_pty.py`); headless pipe runs are a supplement
  only. See CONVENTIONS.md "PTY-based tests".
- P6.1 (done): `terminal/input/escape.blood` (927) ported to
  `packages/terminal/src/escape.craft` — the CSI/SS3/ESC escape decoder.
  Public API: `decode(input, final, form, trusted_report, opts)` (one event
  from the buffer front), `decode_all(...)` (loop into a `Vec(Event)`),
  `describe(ev)` (canonical rendering for tests), plus the model: `Event`
  (None/Key/Mouse/Paste/Focus/Mode/KittyFlags/Background/DeviceAttrs/Unknown/
  Resize/Frames), `InputForm` (+`input_form_base()`), `Options`
  (+`options_base()`), `TiPiece`, `Span`, `RawProtocol`, `KeyBind`, the
  `ev_types`/`ev_at_us_key`/`ev_binding` matchers, and constants (`TI_CSI_MAX`,
  `KEY_PRESS`/`KEY_RELEASE`, `MOUSE_*`, `PASTE_START/END`, `MAX_TERM_COLS/ROWS`).
  KEY_*/MOD_* reused from `tokens/src/keys.craft`. Covers CSI/SS3 cursor+function
  +tilde keys with modifiers, SGR 1006 + X10 mouse, Kitty keys, focus I/O, CPR/F3,
  resize (`CSI 48;..t`, `CSI =..t`), frames (`CSI =n;m w`), bracketed-paste
  delimiters (`CSI 200~` -> empty `Paste`, `CSI 201~` -> Unknown), plain UTF-8 +
  C0/DEL controls, `ESC x` Alt+key, Alt+Escape, Linux-console `ESC [[A..E`.
  ALSO LANDED (P6.1-local): OSC/DCS/APC/PM/SOS control strings (`ESC ]`/`P`/`_`/
  `^`/`X`) framed as one `Event.Unknown` span (`frame_control_string`), so the
  module is a complete CSI/DCS/OSC/ESC decoder; decoding recognised reply
  *payloads* (OSC 10/11/4 colour, DCS XTGETTCAP/XTVERSION) is P6.3 (replies.blood).
  Deviations: (1) the streaming paste assembler (`ti_paste`/`ti_stream_paste*`/
  `ti_find_paste_*`/the `Decoder` state machine) is NOT ported — PORT-PLAN assigns
  "bracketed paste" assembly to P6.2 (stream.blood); only the paste *markers*
  (in `ti_escape`) are here. (2) `std.bytes.Span` -> local `Span { off, len }`
  (u32, clamped to `TI_SPAN_MAX`). (3) Blood's named-field enum payloads ->
  positional Craft variants. (4) `Event.types`/`at_us_key`/`binding` -> free
  functions `ev_types`/`ev_at_us_key`/`ev_binding`. (5) `Option<u32>` ->
  `Option(u32)`; `mut` out-params -> `^T` borrows. (6) `@derive(Copy)`/`@inline`
  have no counterpart; `std.bytes.find_byte*` scans are local scalar loops.
  NOT wired into a lib (the terminal package has no lib.craft; modules are
  consumed by path like sanitize/host/grid). Demo: demos/p6_escape.craft (plain
  text + UTF-8, C0/DEL controls, CSI/SS3 keys, SGR unknown, SGR-1006
  press/release/wheel, X10 mouse, paste delimiters, OSC BEL+ST, DCS, APC,
  truncated/lone-ESC/Alt+Esc, pending (final=false) cases, invalid byte, Kitty
  key, DA1, KittyFlags, focus in/out, frames, resize, decode_all streams,
  ev_types; PASS / exit 0). Regression: demo.craft builds (--os-binding posix),
  lib.craft stays 4/4, p2_sanitize/p5_canvas/p2_draw build. NOTE: sibling P6.1
  agents raced on these files (one wrote a paste-machine-including escape.craft
  without OSC/DCS framing, plus a broken WIP demo); this version was restored
  and verified last. The parent should de-duplicate P6.1 agents.

- P6.1 race note: two P6.1 agents were briefly dispatched concurrently
  (port-p6-escape-e90a1dd0 + port-p6-escape-35163859); the straggler was
  killed and the reporter's verified pair kept (escape.craft 1477 lines with
  OSC/DCS/APC/PM/SOS framing; paste assembly stays in P6.2 per plan). The
  pty-driven end-to-end check required by CONVENTIONS.md is deferred into the
  P6.2 task prompt (stream assembler feeds from a real fd path).
- P6.2 (done): `terminal/input/stream.blood` (1322) reassembling core ported to
  `packages/terminal/src/stream.craft`. Public API: `Stream` struct +
  `Stream.new` / `Stream.with_options` / `feed` / `next(final)` / `pending` /
  `in_paste_mode` / `last_paste`, `pub form: InputForm`, and `PASTE_MAX_BYTES`.
  The stream buffers partial sequences across reads and feeds the P6.1 decoder
  (`escape.craft`); the bracketed-paste *opener* (`CSI 200 ~`, surfaced by the
  decoder as an empty `Event.Paste`) is consumed and the payload accumulated
  until the closer (`CSI 201 ~`) or an ETX abort, then emitted as one
  `Event.Paste` (or `Event.Unknown` on ETX/overflow), mirroring Blood's bounded
  `ti_paste`. `ti_form` geometry tracking is ported (mode 1016 pixels, Kitty
  flags, DA, mouse held-buttons, resize cell-pixel size). Consumed by path like
  its siblings (the terminal package has no lib.craft). Deviations: (1) NO
  clock/deadline layer — Blood disambiguates a lone ESC, cuts stalled CSI
  prefixes and expires pastes via a monotonic `now` + `esc_timeout_ns` /
  `REPLY_TIMEOUT_NS` / `PASTE_TIMEOUT_NS`; this port is feed-driven, with
  `next(final=true)` as the explicit flush stand-in (reassembly semantics do not
  depend on timing and Craft has no portable monotonic clock here). (2) Not
  ported (clock/disambiguation or host-integration): deferred-CSI cut, ESC
  recovery window, key-hold tiers, Kitty associated-text queue, streaming-paste
  host-report interleaving. (3) `Event.Paste`'s span indexes the internal buffer,
  so the completed payload is also exposed via `last_paste()`. (4) Buffer is
  cleared once fully drained rather than Blood's offset-preserving compaction.
  (5) `pixels_source` bookkeeping (a Decoder field, not in `InputForm`) omitted.
  GOTCHA found while porting: passing a `text.String` to a function BY VALUE
  moves/transfers its buffer, so reusing the argument afterwards reads freed
  memory (Craft did not catch it) — demo helpers take the buffer as a borrowed
  `str` instead. Demo: demos/p6_stream.craft (atomic vs 2-byte vs byte-at-a-time
  reassembly of CSI/SS3/tilde keys, split OSC BEL+ST, bracketed paste incl. a
  split closer and an ESC-in-payload, focus in/out, split UTF-8, a mixed stream,
  and a fragmented-vs-atomic equality check; PASS / exit 0). PTY end-to-end:
  demos/p6_stream_reader.craft (reads stdin through assembler+decoder, prints
  one line per event, quits on 'q') driven by tests/test_p6_stream_pty.py under
  pty_harness.run_pty with byte-at-a-time CSI + a split paste; asserts the
  reassembled `KEY:`/`PASTE:` lines (PTY TEST PASS). Regression: demo.craft
  builds (--os-binding posix), lib.craft stays 4/4, p6_escape/p2_sanitize/
  p5_canvas build+PASS.

- P6.3 (done): `terminal/input/replies.blood` (397) + the reply-facing half of
  `terminal/input.blood` (719) ported. NEW `packages/terminal/src/replies.craft`
  (reply recognition + decoding) and `packages/terminal/src/input.craft` (key/
  modifier vocabulary re-export + probe writers). `escape.craft` gained the
  reply `Event` variants (`Foreground(u32)`, `Palette(u8,u32)`, `Truecolor`,
  `TermVersion(TermKind,u16,u16,u16)`), the `TermKind` enum + `term_kind_name`,
  and `describe` arms. `stream.craft` gained `last_is_cpr` (Blood
  `Decoder.last_is_cpr`) and upgrades a framed-but-unrecognised control string
  to a decoded reply via `replies.decode_reply`.

  **replies.craft public API:** `ReplyKind` (Rgb/Tc/Unsupported/Version/
  UnknownDcs/Foreground/Background/Palette/UnknownOsc/UnknownSt),
  `reply_protocol`, `reply_prefix`, `classify`, `decode_reply(input, start,
  end, max_bytes) -> Option(Event)`. Decodes OSC 10/11/4 colour reports
  (`rgb:R/G/B` and `#` hex 3/6/9/12 digits), DCS XTGETTCAP (1+r524742 RGB,
  1+r5463 Tc) and DCS XTVERSION (`>|`), plus the ETX-abort -> Ctrl+C path.
  **input.craft** re-exports `KEY_*`/`MOD_*` (from `tokens/keys.craft`), the
  key-kind/mouse/paste constants and size caps (from `escape.craft`), and adds
  `HostOptions`/`host_options_base`, `write_probe`, `write_probe_options`,
  `write_kitty_keyboard`.

  **DA/DSR:** DA1 (`CSI ? .. c` -> `Event.DeviceAttrs`), the Kitty flags reply
  (`CSI ? u` -> `Event.KittyFlags`), DECRQM (`CSI ? .. $ y` -> `Event.Mode`)
  and the CPR/DSR report (`CSI row;col R`, flagged via `Stream.last_is_cpr`)
  are decoded by the P6.1 escape decoder itself; replies.craft completes the
  pipeline with the OSC/DCS capability replies the decoder frames as Unknown.
  `escape.craft` gained the reply `Event` variants (`Foreground(u32)`,
  `Palette(u8,u32)`, `Truecolor`, `TermVersion(TermKind,u16,u16,u16)`), the
  `TermKind` enum + `term_kind_name`, and `describe` arms; `stream.craft`
  gained `last_is_cpr` and upgrades a framed-but-unrecognised control string
  to a decoded reply via `replies.decode_reply`.

  Deviations: (1) No Decoder state machine — Blood's `ti_lead`/
  `ti_scan_string_payload`/`ti_string` incrementally scan a persistent buffer
  with `REPLY_TIMEOUT_NS` deadlines, overflow discards, deferred ETX and paste
  interplay; this port is feed-driven like P6.2, so `decode_reply` takes an
  already-framed `[start, end)` control string and decodes in one pass (the
  `max_bytes` cap stands in for `ti_string_limit`; strings at/past it stay
  Unknown, matching Blood's overflow). (2) ETX aborts emit the Ctrl+C key
  (`ti_string_etx` -> `ti_control(3)`); Blood's deferred-ETX-past-`TI_SPAN_MAX`
  path has no counterpart (no persistent decoder to defer into). (3)
  `cap_is_clean_text` uses a local UTF-8 scanner (sanitize.craft's `tsan_decode`
  is private) with the same hazard predicate (`is_term_hazard`). (4)
  `cap_parse_xtversion_clean` keeps Blood's parse shape but returns only what
  `Event.TermVersion` carries (kind + version triple); the name/version spans
  P12.4's Caps applier wants are dropped (noted). (5) `TermKind` lives in
  `escape.craft`, not `color_caps.blood` (P12.4): Craft gives a cross-module
  type no visibility the declaring unit lacks, and `replies.craft` includes
  `escape.craft`, so the kind cannot live in `replies.craft` without an include
  cycle; P12.4 should converge it with the full `Kind` surface. (5) Blood's
  named-field payloads are positional Craft variants; `mut` in-out params are
  `^T` borrows; multi-variable `loop (vars) { continue }` are `while` loops
  with locals. (6) `write_probe*` grow a `std/str.String` where Blood grows
  `std.bytes.Bytes`; `HostOptions` carries only the probe fields (`probes`,
  `kitty`) — Blood's `mouse`/`inline` belong to the host layer (P9/P12).
  (7) Blood's `$$` string escape becomes a literal `$` byte in the DECRQM
  request. (8) `ti_lead`'s wait/key disambiguation for partial input stays in
  escape.craft's framing (an unterminated control string decodes to
  `Event.None` until more bytes or `final` arrive), so `decode_reply` only
  ever sees complete frames.

  Demo: demos/p6_input.craft (arrows/function keys with modifiers, SGR + X10
  mouse press/release/drag/wheel/ctrl + pixel-form DEC 1016 mouse, bracketed
  paste, focus, DA1, DSR/CPR `last_is_cpr`, Kitty flags, Kitty
  press/release/shifted-text keys, DECRQM, resize, frames, plain text + UTF-8
  + Ctrl+C + Alt+key, OSC 10/11/4 in `rgb:` and `#hex` forms, XTGETTCAP
  RGB/Tc (valid + empty + malformed), XTVERSION (kitty / Windows Terminal /
  tmux next- / foot / WezTerm nightly), unsupported DCS, ETX abort, malformed
  OSC, over-cap control string, a reply interrupting a key prefix, and the
  input.craft probe writers; PASS / exit 0). PTY end-to-end:
  demos/p6_input_reader.craft (reads stdin through stream+decoder+replies,
  prints one `EV:`/`PASTE:` line per event with a `#cpr` marker) driven by
  tests/test_p6_input_pty.py under pty_harness.run_pty with
  arrows/click/paste/DA1/DSR/Kitty-flags/OSC-10/OSC-11/OSC-4/XTGETTCAP/
  XTVERSION bytes; asserts the decoded event lines (PTY TEST PASS).
  Regression: demo.craft builds (--os-binding posix) + headless exit 0,
  lib.craft stays 4/4, p6_stream/p6_escape/p5_canvas build+PASS,
  test_p6_stream_pty PTY PASS.
- P7.1 (done): `engine/hit.blood` (126) ported to `src/engine/hit.craft`.
  Public API: `hit_test(d, l, col, row) -> Option(Hit)` (overlay-first reverse
  iteration with backdrop modal blocking, then non-overlay roots in reverse,
  stale-length guard), `tui_scroll_has_bar(d, l, idx, inner_w, inner_h)`,
  `tui_scroll_content_w(...)`. Private: `box_contains`, `hit_node` (scroll
  inner-box gate + slot-offset query shift + MAX_TREE_DEPTH cap). Deviations:
  (1) Blood's by-value `d: Decl` / `l: Laid` params are `&slab.Decl` /
  `&slab.Laid` borrows (hit testing is read-only; Craft has no `mut` value
  params). (2) Blood's private `scroll_bar_enabled` is REUSED from
  measure.craft — P4.2 already pulled it forward there explicitly citing
  hit.blood; no second definition. (3) Blood's `scroll_slot` is a local
  private copy mirroring raster.craft's (P3.6 local-copy precedent; raster's
  stays private). (4) `SCROLL_BAR_AUTO/ON` imported from place.craft (single
  source). (5) `Option<Hit>` is `Option(slab.Hit)`; `is .Some(hv)` probes are
  match arms. (6) Not wired into lib.craft — engine-internal, consumed by
  path like packed/slab/metrics. Demo: demos/p7_hit.craft (base tree: scroll
  child hit + local coords, scroll-self hit, box/text hits below the scroll,
  overlay precedence over an overlapping scroll point, overlay-node self hit,
  far-outside None; has_bar/content_w incl. zero-dimension cases; modal
  backdrop: child + self hits inside, everything outside blocked to None;
  scrollbar-off scroll keeps full content width and the recorded slot offset
  shifts the child query; stale Laid length mismatch -> None; PASS / exit 0).
  Regression: demo.craft builds (--os-binding posix), lib.craft stays 4/4,
  p5_widgets/p6_input/p5_canvas build+PASS.
- P7.2 (done): `engine/focus.blood` (679) ported to `src/engine/focus.craft`.
  Public API (names match Blood): `FocusState` (pub `current`/`hovered`/`saved`/
  `trap_ids`/`in_trap`; the `layout_*` cache fields are module-private per the
  RichLayout precedent, so `FocusState.new` is the only constructor),
  `FocusState.new`/`clear_hover`/`sync`/`sync_with_layout`/`next`/`prev`/`set`,
  `is_laid_overlay`, `active_trap`, `active_trap_in_layout`, `is_focusable`,
  `tui_node_is_collapsed`, `sync_collapsed_focus`, `in_focus_scope`,
  `decl_fingerprint`. Module-private: `has_focus_identity`, `uses_inner_bounds`,
  `is_collapsed_in_layout`, `has_layout_size`, `tui_node_is_scroll_clipped`,
  `next_root`, `focus_child`, `layer_depth`, `focus_advance`, `focus_start`,
  `first_focusable`, `find_trap_id`, `sync_traps_with`, `sizing_bits`,
  `kind_bits`, `focus_in_sorted`, `focus_layout_matches`,
  `effective_trap_with`, `is_focusable_with`, `focus_step`, `FocusDir`, `fnv_mix`,
  `imax`/`imin`, FNV basis/prime. Reuses (no re-declaration): `measure`'s
  `scroll_bar_enabled` chain via `hit.tui_scroll_content_w`, `raster.clips_children`,
  `surface.node_visible_inner_rect` + `collect_ancestor_chain`,
  `canvas.node_visible_rect`. ALSO LANDED (additive visibility): `surface.craft`
  `collect_ancestor_chain` made `pub` for `tui_node_is_scroll_clipped` (P5.5
  precedent, engine-internal by convention). Deviations: (1) Blood's by-value
  `d: Decl`/`l: Laid` are `&slab.Decl`/`&slab.Laid`; `sync_collapsed_focus(mut d)`
  is `d: ^slab.Decl` (it writes `focus_flags`). (2) Blood's `sync_traps_with`
  `is_laid: u32 -> bool` callback becomes a `check_laid: bool` param (Craft
  closures need explicit capture lists): `true` applies the
  `l.rect.len() < d.len() || is_laid_overlay(l, still)` membership test, `false`
  treats every discovered overlay as laid (Blood's `{_ => true}`); `sync` has no
  `Laid` so it passes a `Laid.new(0)` placeholder that is never read. (3) Blood's
  multi-variable `loop (vars) { continue/break }` traversals are `while true` +
  `var` locals + early returns. (4) `d.text.hash()` is `hash.hash_str` over the
  same bytes (any deterministic 64-bit digest serves the fingerprint's
  invalidation contract); `std/hash`'s FNV basis/prime are private there, so the
  standard FNV-1a constants are restated locally. (5) `std.num.max/min<i64>` are
  local `imax`/`imin`; Craft integer arithmetic wraps (matches `wrapping_mul`).
  (6) Or-patterns are buggy in craft 0.1.0, so `kind is .Button | .Input` is
  `== Button || == Input`. NOT wired into lib.craft — engine-internal, consumed
  by path like packed/slab/metrics/flex/measure/place/scratch/text/widgets/raster/
  surface/hit. Demo: demos/p7_focus.craft (cycle: next/prev wrap + disabled skip
  + set semantics + clear_hover; trap: trapping overlay cycles inside, out-of-
  scope rejects, close restores saved focus, stack unwinds to empty; stacked:
  two traps unwind/restore one level at a time + saved-focus fallback when the
  restored node is now disabled; collapsed: zero-size node skipped, scroll-
  clipped focus kept across sync_with_layout, sync_collapsed_focus marks/clears
  FOCUS_COLLAPSED; r22: tab/prev keep scroll-clipped focus when nothing visible
  remains, set rejects a layout-collapsed node until a no-layout sync clears the
  cache; fingerprint: decl_fingerprint ignores transient focus bits and
  invalidates on size/text change, active_trap_in_layout + is_laid_overlay;
  PASS / exit 0). Regression: demo.craft builds (--os-binding posix), lib.craft
  stays 4/4, p7_hit/p5_widgets/p6_input/p5_surface/p5_canvas build+PASS.
- P8.1 (done): `view.blood` (792) PART 1 ported to `src/view.craft` — the
  frame-builder core. Public API: `View(M)` (generic over the message type),
  `View.new` / `View.reset` / `finish_build`, the `ViewErr` diagnostic enum +
  `ViewErr.name`, the open/close tokens `Group` / `RichGroup` / `IdScope` (with
  `Group.node_index` / `RichGroup.node_index`), `ScopeKind` / `ScopeFrame`, the
  container openers `open_box` / `open_box_keyed` / `open_row` /
  `open_row_keyed` / `open_col` / `open_col_keyed` / `open_scroll` /
  `open_overlay` and their `end`, the `Id`-scope stack `push_key` /
  `push_index` / `pop_scope`, `set_hover_chain` / `is_hovered`, `width` /
  `height` / `now` / `color_depth`, `swap_theme` / `restore_theme`,
  `scope_id` / `child_id`-style accessors, `is_focused`, `last_id` /
  `last_node_index` / `scope_hovered`, and the leaf-side helpers part 1 owns
  (`view_push_node`, `view_push_text`, `view_push_text_node`,
  `view_text_flags`, `view_flush_input_spans`). Wired into
  `examples/tui/src/lib.craft` (`use view = include(./view.craft);`) with a
  smoke test.
  **The linear-type adaptation (the headline P8.1 deviation).** Blood declares
  `Group`, `RichGroup`, and `IdScope` as `linear` structs consumed by
  `View.end(move g)` / `View.pop_scope(move tok)`, so the compiler proves
  "opened exactly once, closed LIFO, never across a frame boundary". Craft has
  no linear types and no move-only values, so the tokens stay ordinary value
  structs and the three obligations are re-established at runtime instead:
  (1) `View.open_*` records the frame `gen`, and `View.end` / `pop_scope` /
  `end_rich` reject a token from another frame with `ViewErr.StaleFrame`;
  (2) `View.open_*` records the `Id`-stack depth, and `View.end` re-checks it
  (`ViewErr.ScopeDepth`); (3) `View.end` compares the token's node against the
  top of the open stack, so an out-of-order or replayed close is
  `ViewErr.NotInnermost` — a replayed token always fails here because node
  indices are strictly increasing within a frame and are never recycled.
  Blood's `require_lifo` / `require_frame_gen` / `require_scope_depth` /
  `require_closed` / `require_rich_ok` proofs therefore become *reported*
  `ViewErr` values rather than compile-time obligations: a rejected call leaves
  the builder state untouched, so well-formed code can ignore the result (the
  runtime equivalent of Blood's proof) while a mis-nested tree is diagnosable
  instead of a trap.
  Other deviations: (a) `View.width` / `View.height` are `pub` but not
  `self`-mutating here — the port keeps the `reads_viewport` flag as a plain
  field write; (b) `theme` / `hovered` / `mouse_col` / `mouse_row` stay public
  *fields* rather than Blood's paired field+accessor, because a same-named
  method would collide with the field; (c) `View.with_theme` becomes
  `swap_theme` + `restore_theme` around a `defer` block — a Craft closure
  cannot capture a generic `View(M)` the way Blood's `(mut View<Msg>) -> ()`
  does; (d) Blood's `Group.close` / `RichGroup.close` destructuring helpers
  have no Craft counterpart, so the token fields stay module-private and the
  node index is read through `Group.node_index`; (e) `std.bytes.Bytes` (the
  sanitize staging buffer) maps to `std/str.String`; (f) the part-2 kernel
  helpers are `pub` per the P3.4 precedent — Craft gives a generic
  instantiation the *caller's* unit, so a unit-private helper reached from a
  generic `View(M)` method is an unresolved symbol at link time (this bit
  `container_frame` / `pure_frame` / `view_push_node` first). They stay
  internal to the `tui` package by convention.
  NOT ported here (later phases): the trailing-closure block forms
  (`v.row(b) { ... }`, `v.keyed`, `v.indexed`) and the keyed/indexed sibling
  helpers are P8.2; the leaf emitters and event attachment are P8.3.
  Demo: demos/p8_view1.craft (col > {row > {box, box}, scroll > box} nesting
  with the parent/first-child/last-child/next-sibling chains asserted and the
  tree dumped; out-of-order close rejected `NotInnermost` then accepted once
  the inner group closes; replayed token rejected; `push_key` / `push_index`
  nesting with an out-of-order pop rejected `ScopeDepth` and a replayed pop
  rejected; a cross-`reset` token rejected `StaleFrame`; an unclosed container
  reported `Unclosed` by `finish_build`; PASS / exit 0). Regression:
  demo.craft builds (--os-binding posix) and runs, lib.craft 5/5, p7_focus /
  p7_hit / p6_input build and PASS.
- P8.2 (done): `view.blood` part 2 ported onto `src/view.craft` -- container
  block builders, keyed/indexed variants, and the auto-`Id` rules. Public API
  added (all `pub`; part-1 API untouched): the trailing-block forms
  `View.box_block`, `View.box_keyed`, `View.row`, `View.row_keyed`, `View.col`,
  `View.col_keyed`, `View.scroll`, `View.overlay`, `View.keyed`, `View.indexed`,
  each taking a body callback `body: (^View(M)) -> void` that opens the
  container/scope, invokes the body with the mutably-borrowed view, then closes it
  and returns the close's `ViewErr`. Wired into `src/lib.craft` with a new smoke
  test.
  Deviations: (1) Blood's `@inline` trailing-closure blocks become methods taking
  a body callback, because Craft has no trailing closures and a closure cannot
  capture a generic `View(M)` (the P8.1 `with_theme` note). The callback is a plain
  function pointer, so the body must be a named function or a capture-free closure
  -- it receives the view as its only argument and cannot close over surrounding
  locals; stateful bodies must thread state through the view or arguments. (2)
  Blood's `View.box` block form is exposed as `View.box_block` because `box` is a
  Craft builtin and a method named `box` fails to lower (`E600-slice`), the same
  collision that renamed `Grid.box` to `Grid.border`; every other block form keeps
  its Blood name. (3) The auto-`Id` rules are unchanged from part 1 (in
  `view_open_container`): an unkeyed `focusable`/hover-background container consumes
  a per-scope ordinal auto-`Id` while staying transparent to descendant scopes; a
  keyed container owns its own scope. The block forms route through the same
  openers. NOT ported here: the `View.rich` block form (a RichText leaf emitter
  belongs to P8.3). Demo: demos/p8_view2.craft (col{row{box,box},box} via block
  forms with parent/first-child/sibling chains asserted; keyed col carries its child
  id and a nested keyed box resolves under it; focusable boxes take auto-ids 0/1
  while a plain box gets none; `keyed`/`indexed` scope blocks isolate descendant
  keys; an unkeyed col is transparent so its keyed child resolves under root;
  `scroll`/`overlay` block forms open the right kinds; PASS / exit 0). Regression:
  demo.craft builds (--os-binding posix), lib.craft 6/6 (new part-2 test), p8_view1
  / p7_focus / p6_input build and run.
- P8.3 (done): `leaves.blood` (360) ported to `src/leaves.craft` — the leaf
  emitters and event attachment on top of the P8.1/P8.2 builder. Public API (all
  `pub`; every Blood leaf emitter is present): `text`, `text_with_suffix`,
  `text_untrusted`, `span`, `link_span`, `spacer`, `divider`, `button`, `badge`,
  `progress`, `canvas`, `input_box`, `input_span`, plus the `*_options()`
  default constructors (`text_options`, `divider_options`, `button_options`,
  `progress_options`, `canvas_options`, `input_options`) that reproduce Blood's
  field defaults, and the `LeafSpec` / `leaf_spec()` / `push_leaf` node-spec
  trio that stands in for Blood's private `NodeSpec`. `src/view.craft` gained
  seven `pub` fields this layer needs (`open`,
  `last_input_slot`, `pending_input_spans`, `pending_spans_ordered`,
  `pending_spans_prev_end`, `pending_input_attrs`, `sanitize_buf`) — additive
  only, no signature changed. Wired into `src/lib.craft`
  (`use leaves = include(./leaves.craft);`) with a new smoke test.
  Deviations: (1) **No methods.** Blood declares every emitter as a
  `View<Msg>` method; Craft only allows `fn Ident.name(...)` for a type in the
  *same* unit, and `View` lives in view.craft, so each emitter is a generic
  free function `fn name(M: type, v: ^View(M), ...)` in Blood's argument order
  (`leaves.text(Msg, ^v, s, opts)`). `craft check` rejects a method on an
  imported type (E200 "has no method"), so this is forced, not a style choice.
  (2) **No default parameters.** Craft has none, so Blood's `options: X = X {}`
  defaults become the `*_options()` constructors above; callers pass them
  explicitly. (3) **`require_rich_ok` becomes a guard.** Blood traps when
  `span`/`link_span` runs outside an open `RichText` leaf; here the call is
  ignored and the builder is left untouched (the P8.1 "report, don't corrupt"
  rule) — a span outside a leaf can no longer be attributed to the wrong node.
  (4) **`view_push_utf8_chunks` is not ported.** Blood's 23-byte SSO chunking
  exists to keep `std.text.push_utf8` inline; `text_untrusted` appends the
  sanitized buffer with one `std/str.String.push_str`, which has the same
  zero-allocation warm-frame property through `View.sanitize_buf`.
  (5) **`canvas` / `input_box` return the node index** (Blood returns `void`
  and callers re-derive it from `last_id()`); additive convenience, the `Id`
  and slot wiring is unchanged. (6) Blood's `View.text` family keeps its name
  `text` (not `text_leaf`), so `leaves.text(...)` reads like Blood's
  `v.text(...)`. Demo: demos/p8_leaves.craft (plain/suffixed/untrusted text
  leaves with wrap+cut+align flags packed and hazard bytes stripped; a rich
  leaf with three spans, one OSC 8 linked and one empty-url span left
  unlinked; spacer, horizontal + vertical dividers, enabled/disabled/primary
  buttons, badge, permille clamped to 1000, canvas slot + tag, input box with
  cursor column and two staged `input_span` ranges flushed by `finish_build`;
  `on_click`/`on_hover` message indices and an overlay backdrop message; a
  nested `col { text, row { button, badge }, divider }` tree with parent /
  first-child / next-sibling / last-child chains asserted; PASS / exit 0).
  Regression: demo.craft builds (--os-binding posix) and runs, lib.craft 7/7
  (new leaves test), p8_view1 / p8_view2 / p7_focus build and run.
- P9.1 (done): `engine/host.blood` (644) ported to `src/engine/hostloop.craft`
  — the host loop: host I/O abstraction, flush state machine, resize/capability/
  ground sync, input buffering with Rx provenance. FILENAME: `hostloop.craft`,
  not `host.craft` — the Craft build cache keys artifacts by base file name
  (`build/<name>.o`) and `packages/terminal/src/host.craft` already owns that
  base; two `host.craft` modules in one cache tree link stale objects
  (verified: alternating p9/demo builds failed until the artifact was cleared,
  and thrashed again on rebuild). Demos alias the module `host`. NOT wired
  into lib.craft — engine-internal, consumed by path like the other engine
  modules. Public API: `Host` (the host-loop state — Blood's `Runtime<Msg>`
  host-facing subset; P9.2's Runtime should embed or absorb it), `Host.new`,
  `HostMeta` (Blood's private `HostState`, kept as `Host.host`), `Caps`,
  `Modes` (+`hear`), `Winsize`/`winsize_cells`, `RxChunkKind`/`RxChunk`,
  `step_bytes`/`step_host_bytes`/`feed_bytes`/`drain_final`/`compact_rx`,
  `resize_runtime`/`apply_resize_event`/`host_resize`/`apply_wait_resize`/
  `note_host_size`, `apply_caps`/`apply_background`/`note_background`/
  `host_set_ground_follow`/`host_set_custom_palette`/`host_mark_meta_dirty`,
  `encode_frame`/`flush_next`/`flush_mark_written`/`clear_flush_state`,
  `flush`/`clear_host_progress` (over the new `HostSink` protocol — the
  headless demo's in-memory sink is the P5.6-CanvasPainter-shaped seam),
  `write_title`/`write_progress`/`write_cursor_shape` + `ProgressState`/
  `CursorShape`/`FlushAction`, `resolve_inline_rows`, `left_ns`/`add_ns`/
  `min_deadline`/`deadline_due`, `META_*`/`WAIT_*` constants. ADDITIVE change
  to `packages/terminal/src/stream.craft`: `Stream.next_host_report` (trusted
  decode, Blood `decode_host_report`) and `Stream.next_bounded` (per-chunk
  decode window; `next`/`next_inner` refactored around a window parameter,
  public behaviour unchanged).
  Deviations: (1) Blood's `now_ns` clock parameters are dropped (P6.2's
  feed-driven stream has no clock); `drain_final` (final=true) stands in for
  the timeout flush. (2) Trusted-report flushing: Blood's `decode_host_report`
  silently drops an open control string before a trusted report; the port's
  stream reports it as `Event.Unknown` (no silent-flush mode). (3) Chunk
  decode bounds: Blood decodes each data chunk within `[0, chunk.end)`; the
  port approximates via `next_bounded` windows measured from the stream front
  (`total - start_pending + cs`), preserving raw/report separation, merge/
  dedupe rules, and HostSize ordering. (4) `rx` is a shadow `text.String`
  log rebuilt on compaction (Blood compacts its byte buffer in place);
  zero-alloc warm paths are P12 territory. (5) `reset_hover` on out-of-range
  resize: hover state is settle.blood's (P9.3); mouse cols/rows kept, reset
  TODO. (6) `terminal.diff` (P12.3) is not ported — `encode_frame` renders
  through the simple full-frame `encode.craft`; the diff encoder's state
  reduces to `inline_on`/`inline_area`/`rows_clamped` fields + dirty flags
  (`note_resume`/`encoder_forget` are no-ops on a stateless encoder).
  (7) `Ground.heard` OKLCH stepping (P12.4) unported: an rgb report keeps the
  current ground, a none report sets `follow`, rebuilds via `from_ground`
  (theme.craft P1.2 note). (8) `Modes.hear` is minimal (kitty flags byte).
  (9) `poll_host`/`open_host` need the P12.5 wake channel and the real TTY
  host (P12.6); the resize side (`apply_wait_resize`) and the deadline
  helpers are ported. (10) Or-patterns split; by-value `mut rt` params are
  `^Host` (P5.4 precedent); `derive` not needed (no payload-enum equality).
  Demo: demos/p9_host.craft — headless host over a scripted byte stream:
  keys, in-band resize (`CSI 48;r;c t`) with dedup/0x0/clamp, trusted resize
  reports (`CSI =48;..t`), DA1, OSC 11 dark/light (ground follow + custom
  palette), `apply_caps` (C256 theme rebuild, bce snapshot, kitty clearing),
  the render path (Decl -> place.layout -> surface.paint -> encode_frame)
  with flush assertions (whole-frame write, idempotent repeat, OSC 2 title
  in-frame + host-side tail, DECSCUSR prefix-skip, OSC 9;4 progress + hide),
  the inline Grow(8)->Write->Shrink(4) dance, Rx provenance (raw fast path,
  Report chunks, boundary preservation across a pending unterminated OSC,
  same-kind merge, HostSize queueing via `apply_wait_resize` with undecoded
  input pending, pixel geometry into `stream.form`), and the deadline
  helpers; PASS / exit 0. No pty test required: the module is byte-level by
  design (the task's demo is a scripted headless stream; CONVENTIONS'
  byte-level-module exception applies; the real-TTY path arrives with P12.6).
  Regression: demo.craft builds (--os-binding posix), lib.craft stays 7/7,
  p8_leaves/p8_view2/p7_focus/p6_stream/p6_input build+PASS, p6 stream/input
  pty tests + demo pty test PASS.
- P9.2 (done): `runtime.blood` (422) ported to `src/runtime.craft` — the
  retained headless `Runtime<Msg>` plus the headless message queue / update
  cycle. Public API: `Action` (None/Redraw/Quit), `RunConfig` (+ `RunConfig.new`
  for Blood's field defaults), `CycleReport`, `Runtime(M)` (embeds the P9.1
  `hostloop.Host` as `.host`, plus `view`/`laid`/`focus`/`queue`/`hover_chain`/
  `prev_hover_chain`/`last_hover_msg_id`/`last_hover_owner_id`/`focused_win`),
  `Runtime.new`, and the runtime.blood method surface: `resize`, `set_mode`,
  `set_ground_follow`, `set_theme`, `theme`, `hovered_id`, `hovered_contains`,
  `hit_node_at`, `hit_chain_contains`, `clear_hover`, `node_rect`,
  `node_inner_rect`, `node_rect_at`, `find_node`, `node_count`, `node_id`,
  `node_kind`, `node_parent`, `node_click_msg`, `node_has_hover_msg`,
  `clear_focus`, `msg_at`, `set_title`, `set_progress`, `set_cursor_shape`,
  `mark_dirty`, `is_dirty`, `last_len`, `capture_row`, `capture_text`,
  `clear_hover`; plus the queue/cycle additions `enqueue`, `queue_len`, the
  `render` and `cycle` free functions and `CycleReport`. Wired into
  `src/lib.craft` (`use runtime = include(./runtime.craft);`) with a smoke test
  (lib stays 8/8). Deviations: (1) Blood's by-value `mut rt: Runtime<Msg>`
  in-out params are `self: ^Runtime(M)` methods / `rt: ^Runtime(M)` params
  (no mut value params; P5.4 precedent). (2) The message queue is a
  `vec.Vec(M)` drained FIFO by `cycle`, the headless stand-in for Blood's
  `std.sync.Channel<Msg>` `rx_ch`; `cycle` mirrors `drain_rx_batch` + the
  render-if-dirty step of `run`, and the full event-routing loop
  (`route_event` -> `msg_idx` -> `on`/`on_event`, settle passes, flush) stays
  P9.3 (settle.blood). (2) `render` is a single draw->layout->paint->encode
  pass; Blood's `RENDER_PASSES` settle loop, focus/hover settling and
  `sync_layout_focus` hover re-hit are P9.3. (3) `terminal.Encoder` /
  `look_from_caps` / `encoder_follow` are stateless in this port, so `set_mode`
  's encoder re-look and `Runtime.new`'s encoder setup reduce to the Host's
  `applied`/`inline_on`/`inline_area` fields. (4) `ground.heard` OKLCH stepping
  (P12.4) is not ported: the ported `th.Ground` carries no `rgb`, so `set_mode`
  keeps the ground and rebuilds via `Theme.from_ground`. (5) `caps.width_method`
  -> view/laid propagation is dropped (the ported `hl.Caps` carries no
  width_method; P2.2/P5.2/P9.1), so view/laid keep their default `.Unicode`.
  (6) `Runtime.out`/`rx` are `text.String` grown on demand (no eager
  `INIT_OUT_CAP` preallocation); `last_len` reports `Host.out.len()`. (7)
  `canvas: CanvasScratch` (settle.blood's layered-canvas bucket sort) is deferred
  to P9.3; the P5.6 canvas.craft paint protocols are the seam. (8) `capture_row`/
  `capture_text` return an owned `text.String` where Blood returns a growable
  `str` (P3.2 precedent). (9) `msg_at` carries a `where Copy(M)` bound standing
  in for Blood's `Msg: Clone` + `Vec.get`. (10) `mouse_col`/`mouse_row` live on
  the embedded `Host` as `i32` (Blood's Runtime had `i16`). (11) The two-type-
  param `protocol` seam Blood uses for draw/on callbacks is not used: a
  two-param protocol with a member call inside a generic function fails to
  lower (E600-slice), so `cycle`/`render` take plain function-pointer callbacks
  (`(^A, ^View(M)) -> void`, `(^A, M) -> Action`) — the P8.2 body-callback
  pattern, verified to lower. Demo: demos/p9_runtime.craft (alt-screen vs inline
  RunConfig + terminal clamping + mouse/kitty mode flags; scripted Inc/Dec/Reset
  cycles asserting counter state transitions and the painted grid via
  capture_row/capture_text; Quit stopping the cycle; node queries
  (node_count/find_node/node_kind/node_id/node_rect/hit_node_at/last_len);
  OSC 2 title + OSC 9;4 progress + DECSCUSR cursor metadata in the encoded
  frame; resize; set_mode/set_theme; clear_hover/clear_focus/hovered_id/msg_at;
  PASS / exit 0). Regression: demo.craft builds (--os-binding posix), lib.craft
  stays 8/8 (new runtime smoke test), p9_host build+PASS, p8_leaves/p7_focus
  build.
- P9.3 (done): `engine/settle.blood` (909) ported to `src/engine/settle.craft`
  — focus/hover settling, the `RENDER_PASSES` render loop, layered canvas
  iteration, event routing, and the headless `run` loop. Public API:
  `RENDER_PASSES`/`SETTLE_RETRY_MS`/`MAX_RX_BATCH`, `CanvasScratch` +
  `canvas_scratch_new`, `settle_view`, `render`, `commit`, `CanvasAfter`
  protocol, `paint_with_canvas`, `render_with_canvas`, `route_event`,
  `dispatch_events`, `drain_rx_batch`, `run` (plus the pub helper predicates
  the monomorphized generics need to link: `patch_focus_flags`,
  `chains_equal`, `can_activate`, `node_collapsed`, `walk_clickable`,
  `backdrop_msg`, `hover_msg_id`, `hover_owner_id`, `single_canvas_clip`,
  `has_overlay_canvas`, `bucket_canvases`, `u16_clamp`, `i16_clamp`,
  `is_ctrl_c`). Deviations: (1) `mut rt: Runtime<Msg>` in-out params are
  `rt: ^Runtime(M)` (P9.2 precedent). (2) `view/laid.width_method` propagation
  dropped — the ported `Caps` carries no `width_method` (P9.2 note 5).
  (3) `take_resumed` keeps the `Event.Resize` consumption path but has no latch
  source (the port's stream produces no SIGCONT resume markers). (4)
  `Event.Mode/Truecolor/TermVersion/KittyFlags/DeviceAttrs` are decoded but
  produce no capability change — the port's `Caps` has no reply-driven
  `apply_event` until P12.4. (5) `run` is a headless single pass over a
  scripted, pre-decoded event vector plus the queued messages (drain rx batch
  -> render-if-dirty -> dispatch with per-event settling -> render); the live
  host loop (open/poll/close, wake channel, `WAIT_*` deadlines, tick pacing,
  `SETTLE_RETRY_MS` re-arm, flush) arrives with P12.5/P12.6. `drain_rx_batch`
  drops Blood's `more_rx` (it only paces the live re-poll). (6) `CanvasScratch`
  is caller-owned (P9.2 deferred the `Runtime.canvas` field), so plain `render`
  does not clear `link_retry`. (7) The canvas `after_paint` callback is the
  `CanvasAfter` protocol, not a function pointer: a fn-ptr argument ties its
  borrow region to the pointer's liveness, which conflicts with the runtime
  re-borrows the canvas walk needs each iteration, while protocol-call borrows
  stay bounded by the call (P5.6 `CanvasWalker` shape). For the same reason
  `dispatch_events` borrows app state through two bindings (`app_msg`/`app_evt`)
  and `settle_view` splits each pass into a straight-line `settle_pass`. (8)
  `on_event` does not receive Blood's uncompacted `rx` view (the port's `rx` is
  a shadow log, P9.1 deviation 4; passing it would tie a `Host.rx` borrow to
  the callback's live region). (9) `u16_from_u32` saturation inlined as
  `u16_clamp`; `mouse_col/row` are `i32` on the Host (P9.2 note 10) with the
  32767 clamp kept. (10) `defer { canvas_iter_leave }` becomes an explicit call
  (nothing between clip push and pop returns). (11) Small helper predicates are
  `pub`: non-generic helpers called only from monomorphized generic bodies are
  not emitted by the current build's reachability pass, so `pub` keeps the
  instances linkable. Demo: demos/p9_settle.craft — scripted input sequences
  through settle: multi-pass settle from a stale focus id (two draw passes,
  focus lands on the first focusable, `FOCUS_ACTIVE` moved), Tab/Shift-Tab/Enter
  routing, hover move/dedupe/leave + click focus + empty-space miss, overlay
  backdrop click, trap-scope rejection of an outside click + inside-focus +
  Tab-wrap, layered canvas walk (base + overlay-owned canvas, clip rects
  verified, clip stack balanced), single-canvas non-layered path, and the
  headless `run` loop (queued-message drain, Tab+Enter dispatch, Ctrl-C quit);
  PASS / exit 0. Also fixed a P8.3 bug surfaced by the demo:
  `leaves.on_backdrop_click` recorded `backdrop_msg_idx` without pushing the
  message (Blood pushes it), leaving the index one past the message table. No
  pty test required: the demo is a scripted headless sequence (no terminal fd
  I/O), the CONVENTIONS byte-level/headless exception. Regression: demo.craft
  builds (--os-binding posix), lib.craft stays 8/8, p9_runtime/p9_host/
  p8_leaves/p7_focus build+PASS.

- Ground rule (added after P9.D): every bash command an agent runs MUST carry a
  finite timeout (tool timeout param or `timeout N` wrapper), and every test
  (craft build/run/test, pty tests) MUST run under a timeout so hangs/deadlocks
  cannot block progress. A timed-out command is a failed step, not "still
  running". See CONVENTIONS.md "Bounded execution (mandatory)".
- P10.1 (done): `input.blood` (806) ported to `examples/tui/src/input.craft`.
  Public API: `KeyEvent` (+ `KeyEvent.new` / `KeyEvent.key`), `InputAction`,
  `EditKind`, `InputEdit`, `TextInputState` (+ `single_line` / `multiline` /
  `set_width_method` / `width_method_of` / `with_history_limit` /
  `set_history_limit` / `with_text` / `set_text` / `rev` / `undo_len` /
  `redo_len` / `take_last_edit` / `replace_range` / `text` / `is_empty` /
  `line_count` / `caret` / `is_multiline` / `clear` / `insert` / `paste` /
  `cursor_coords` / `handle_key` / `sync_scroll` / `sync_scroll_with` /
  `scroll_offset_x` / `scroll_offset_y`), `sync_scroll_at`, `saturate_u32`,
  `TextInputOptions` (+ `default` / `resolved_attributes` / `equal`), and the
  two builders `text_input` / `text_input_themed`. The cached mirror
  (`sync_cache` keyed on `Document.rev`) is ported as-is: every read path goes
  through it, so an unchanged document copies no text.
  ALSO LANDED: `packages/doc/src/doc.craft` `next_grapheme` / `prev_grapheme`
  became `pub` (input.craft steps clusters with the same model the document
  snaps to, so caret movement and grapheme snapping cannot disagree), and
  `src/view.craft` gained an additive `View.child_id(key)` (Blood's
  `v.child_id(key)`), which `text_input_themed` reads focus through.
  **BUGFIX (found by P10.1) — `packages/doc/src/doc.craft`, `prev_grapheme`.**
  The slow path initialised its candidate to `0` and then only advanced while
  `next_grapheme(p) < end`, so for any text whose last cluster *starts* at a
  character boundary it returned `0` instead of that cluster's start
  (`prev_grapheme("e"+U+0301+"x", 4)` gave `0`, not `3`; the same for
  `"é"+"ab"`). Since `backspace`/`kill_word`/`prev_word` all key off it, a
  single Backspace would have deleted the whole prefix. The fix walks the
  cluster boundaries from the start of the text and returns the last one
  strictly below `end`. Verified by probe (`3` / `0` / `2` / `1` cases) and by
  the demo's grapheme and word cases; `snap` (the only other caller) walks
  forward from the returned boundary either way, so its results are unchanged
  and it does less work.
  Deviations: (1) **No functional `with_*`.** Blood's `with_text(move s, text)`
  and `with_history_limit(move s, limit)` take the state by value and return
  the moved-out copy; a Craft struct that owns heap buffers cannot round-trip
  by value (a passed `text.String` transfers its buffer — the P6.2 gotcha), so
  both mutate in place through `self: ^TextInputState`. (2) **Owned text
  returns.** `TextInputState.text()` returns an owned `std/str.String` where
  Blood returns a growable `str` (P3.2 precedent); `set_text` / `insert` /
  `paste` / `replace_range` *borrow* their argument as `str` and copy into the
  document, so callers keep their buffers. (3) **Caret cluster width.**
  `sync_scroll_at` parks the caret width behind `terminal.next_cluster_piece`
  in Blood; that piece splitter is not ported and the two-lane grid fixes
  cluster segmentation to `Unicode` (P2.2/P5.2 precedent), so the width comes
  straight from the cluster bound instead — same cells, one call. (4) **The
  builders are generic free functions**, `text_input(M, v, key, state,
  placeholder, options)` and `text_input_themed(...)`, because Craft only
  allows `fn Ident.name(...)` for a type declared in the *same* unit and
  `View` lives in view.craft (the P8.3 leaf-emitter precedent). They return
  the `Input` node index where Blood returns `void` (the P8.3
  `canvas`/`input_box` additive convenience). (5) `View.input_box` itself
  stays in `src/leaves.craft` (P8.3): moving it into view.craft would create
  an include cycle (leaves.craft includes view.craft), and its `InputSlot` /
  `LeafSpec` wiring is already there and demoed by `p8_leaves`. The additive
  view.craft piece P10.1 needed is `View.child_id`. (6) `sync_scroll_at`,
  `saturate_u32` and `View.child_id` are `pub` where Blood keeps them private:
  Craft gives a generic instantiation the *caller's* unit, so a unit-private
  helper reached from the generic `text_input` will not link (P3.4/P8.1
  precedent). (7) `@derive(Eq, Show, Copy)` became `derive_eq` on `KeyEvent`
  and `InputEdit`; the unit enums `InputAction` / `EditKind` get structural
  equality for free and are NOT derived (E506). (8) Blood's `impl Eq for
  TextInputOptions` becomes `TextInputOptions.equal(a, b)` (the style.craft
  `InputOptions.equal` shape). (9) Or-patterns are buggy in craft 0.1.0, so
  Blood's combined modifier tests are written as explicit masks
  (`ENTER_MOD_MASK = KEY_MOD_MASK & ~(SHIFT|ALT)`,
  `ARROW_MOD_MASK = KEY_MOD_MASK & ~(ALT|CTRL)`). (10) NOT wired into
  `demo.craft` — the P10.D phase-boundary demo task adds the in-app input box.
  Demo: demos/p10_input.craft — insertion/deletion/caret movement, grapheme
  edits (combining acute + a ZWJ family deleted as one cluster), Ctrl+W/A/E/K/
  U/J/Y/Z/Shift+Z, multi-line up/down with goal-column retention and clamping,
  the kill-to-terminator rule, undo/redo lengths and caret placement, the
  committed `InputEdit` deltas (Replace/Undo, consume-once, cleared by
  `set_text`), `replace_range` incl. mid-cluster expansion and the refused
  no-op, the single-line newline policy (LF→space, CR dropped, CRLF→one space)
  vs multi-line preservation, paste sanitization (CSI stripped, CRLF→LF on a
  multi-line paste), caret `(col,row)` for a wide scalar and per-line columns,
  horizontal and vertical viewport following, key gating (Escape/release/Ctrl-C/
  surrogates/C1/private-use/unhandled Kitty modifiers/Enter submit-vs-break),
  and the `View` builders (Input node, slot fields, placeholder path, themed
  border colours unfocused vs focused, explicit colour override); PASS / exit 0.
  No pty test: the module consumes already-decoded `KeyEvent` values and the
  demo is fully headless (the CONVENTIONS byte-level/headless exception, as for
  the p1–p9 widget demos); the real keystroke path arrives with P10.D.
  Regression: demo.craft builds (--os-binding posix) and runs headless exit 0,
  lib.craft 10/10 (two new input tests), all 37 demos build+PASS including
  p9_settle/p9_runtime/p8_leaves.
- P10.2 (done): `commands.blood` (156) ported to `src/commands.craft`. Public
  API: `KeyChord` (+ `derive_eq`), `chord(code, mods)`, `matches_chord_fields`
  (the exact Blood `matches_chord` body over `code`/`mods`/`kind`/`key`),
  `matches_chord(c, ev: esc.Event)` (Blood's event-shaped entry), `CommandSpec`,
  `fuzzy_score(query, target)`, and `filter_commands(cmds, query, out)`. Wired
  into `src/lib.craft` (`use commands = include(./commands.craft);`) with a
  chord/palette smoke test. Deviations: (1) Blood's `matches_chord` reads the
  four fields straight off a `terminal.Event`; Craft has no `mut` value params
  and the event is a tagged enum, so the matching logic lives in
  `matches_chord_fields` (the 1:1 body) and `matches_chord` is a thin extractor
  over `esc.Event.Key` (returning false for any other variant, as Blood does for
  non-`.Key`). (2) The field-level core is exposed publicly (not `priv` as in
  Blood) so the P10.1 `input.KeyEvent` — which carries no unshifted `key` — and
  the demo can drive chord resolution without building a full `esc.Event`; it is
  the same code Blood's `matches_chord` runs. (3) `tui.engine.KEY_MOD_MASK`
  (0x3f) and `tui.engine.lower_ascii` are re-spelled locally as `KEY_MOD_MASK`
  and `lower_ascii` so the module stays free of the heavier engine/packed
  dependency; both are identical to Blood's. (4) `filter_commands` takes the
  output vector as an exclusive borrow (`^vec.Vec(u64)`, Blood's `mut out`) and
  the command list as a shared borrow (`&vec.Vec(CommandSpec)`); Craft has no
  `mut` value params. (5) `score_one`/`command_try_score`/`sort_matches` stay
  module-private (`fn`, not `pub`), matching Blood's `priv`. (6) The `pkg/fuzzy`
  port's `Matcher` carries no scratch buffer, so `score_one` copies the
  query/target into owned byte vectors (`bytes_of`) for the `[]u8` scorer — the
  same pattern the fuzzy tests use; scoring is unchanged. (7) `CommandSpec` gets
  no `derive_eq` (the palette never compares specs); `KeyChord` does derive
  `Eq`. Demo: demos/p10_commands.craft — chord resolution (unmodified case
  sensitivity, Kitty `Shift+K` vs legacy `'K'`, `Ctrl`/`Alt` fall back to the
  event `key`, release never matches, lock bits ignored, non-key event never
  matches), a fed key sequence resolved through a chord table (Ctrl+N / 'x' /
  Ctrl+Q / Ctrl+S / Ctrl+N-release -> 102 / -1 / 100 / 101 / -1), and palette
  matching (empty query keeps all in order, no-match is empty, single title
  match, three equal "File"-group ties stay in declaration order, a title match
  outranks a group match) plus `fuzzy_score` sanity (empty=0, non-subsequence=
  None, case-insensitive); PASS / exit 0. No pty test: the module consumes
  decoded key fields and the demo is fully headless (the CONVENTIONS
  byte-level/headless exception, as for the p1–p10 widget demos). Regression:
  demo.craft builds (--os-binding posix), lib.craft 11/11 (one new commands
  test), p10_input/p9_settle/p8_leaves build and p10_input still PASSes.

- Scope updates (user-directed): P10.D expanded to include an editable input
  box (grapheme-aware text field from P10.1) alongside the command palette and
  virtual list. P11.D redefined as the full widget showcase demo: every ported
  widget/kit component (buttons, input boxes, vlist rows, tables, dialogs,
  palette, scrollbars, overlays) instantiated in one keyboard-navigable app.
- P10.3 (done): `vlist.blood` (430) ported to `src/vlist.craft`. Public API:
  `Seek` / `VisibleRange` records (+ `derive_eq`), `VList` (private fields,
  mirroring Blood's `priv` layout) with `VList.new(cap)`, `clear`, `len`,
  `total_rows`, `offset`, `is_following_tail`, `set_follow_tail(on, vh)`,
  `height(row)`, `top(row)`, `push(h)`, `prepend(h)`, `pop()`,
  `truncate(new_len)`, `set_height(row, h)`, `seek(y)`, `scroll_to(y, vh)`,
  `scroll_by(dy, vh)`, `visible_range(vh, overscan)` — the exact Fenwick-tree
  virtualized list (amortized O(log N) push/prepend with capacity doubling and
  front-slack recentering, worst-case O(log N) seek/set_height). Wired into
  `src/lib.craft` (`use vlist = include(./vlist.craft);`) with a row-offset
  smoke test. Deviations: (1) Blood's `mut l: VList` in-out params are
  `self: ^VList` methods and its by-value read params are `self: ref(VList)`
  (Craft has no `mut` value params; `VList` owns two `Vec`s so it is not Copy).
  (2) Craft cannot downgrade an exclusive borrow at a call site (`^T` to `ref`
  is E300), and the offset helper is needed from both `^self` mutators and
  `ref(self)` readers, so `effective_offset` takes its three read fields
  (`follow_tail`, `offset_y`, `total`) plus `vh` by value instead of the list;
  same body as Blood's. (3) `std.num.clamp` is the module-private `clamp_i64`,
  and every `.saturating_add` is `sat_add_i64` (Craft arithmetic wraps; the
  Fenwick accumulators keep Blood's saturating policy). (3) `derive_eq` on
  `Seek`/`VisibleRange` only — Blood's `Show` derive has no demo consumer (the
  demo formats fields via `io.println`), matching the P10.2 `KeyChord`
  precedent. (5) The `@budget(max_heap_allocs: 0)` warm-read probe has no
  Craft counterpart; the demo re-runs the read accumulator twice and asserts
  determinism instead (the read path allocates nothing by construction — only
  `Vec.get` reads). Demo: demos/p10_vlist.craft — push 10000 rows against a
  brute-force binary-search oracle (heights/tops/seeks at every prefix plus a
  y sweep over [-5, total+5]), 300 prepends with offset/len/total tracking and
  negative-prepend clamping, set_height anchoring above/below the viewport and
  the row-0 shrink clamp, tail-follow pin/push/scroll disengage-re-pin,
  zero-height and empty-list edges, visible_range overscan + boundary +
  zero-viewport cases, pop/truncate with offset clamping, exact-i64 overflow
  rejections for push/prepend/set_height, a 10002-row mostly-zero list
  (visible_range skips zero-height rows), and deterministic warm reads +
  clear; PASS / exit 0. No pty test: the module is pure integer state and the
  demo is fully headless (the CONVENTIONS byte-level/headless exception, as
  for the p1-p10 widget demos). Regression: demo.craft builds (--os-binding
  posix), lib.craft 12/12 (one new vlist test), p10_commands/p10_input/
  p9_settle build and p10_commands/p10_input/p9_settle still PASS.
- P11.1 (done): `kit/chrome.blood` (118) ported to `src/kit/chrome.craft` (new
  `src/kit/` subdir). Public API mirrors Blood's: `KeyHint` / `TabItem` structs,
  `emit_title`, `resolve_panel_box`, `resolve_card_box`, `panel`, `card`,
  `status_bar`, `key_hints`, `tabs`. Each composes the P8 `View<Msg>` builder
  (src/view.craft) and leaf emitters (src/leaves.craft): `panel`/`card` open a
  keyed `Col` (`open_col_keyed`) sized by the resolved box, `status_bar`/
  `key_hints`/`tabs` open a keyed `Row` (`open_row_keyed`) and emit their
  children inline. Wired into `src/lib.craft` (`use chrome = include(./kit/chrome.craft);`)
  with a new smoke test. Deviations: (1) Blood marks the container widgets
  `@inline` with a trailing-closure body; Craft has no trailing closures and a
  closure cannot capture a generic `View(M)` (the P8.1 note), so `panel`/`card`
  take a named `body: (^View(M)) -> void` callback and open/run/close the
  container themselves, returning the close's `ViewErr` (the `View` block-form
  shape); Blood's `defer v.end(move g)` becomes that explicit close. (2)
  `status_bar`/`key_hints`/`tabs` port the inline-children case directly (open
  the keyed row, emit the same children, close) — no callback, since their
  bodies are fixed. (3) Blood's `Box { .., ..layout }` struct spread has no
  Craft counterpart, so `resolve_panel_box`/`resolve_card_box` copy the passed
  box and overwrite the resolved fields (background/border/border_color/padding)
  in place; semantics match Blood's conditional defaults exactly. (4) Blood's
  `View.text(v, s, foreground:, attributes:, bold:)` named-arg form maps to
  `leaves.text(M, v, s, TextOptions{..})`; the `v.rich { .. }` block maps to
  `open_rich` + `leaves.span` + `end_rich`; `v.theme()` is the `View.theme`
  field. (5) `key_hints`/`tabs` take their item lists as shared borrows
  (`&vec.Vec(KeyHint)` / `&vec.Vec(TabItem)`) rather than Blood's by-value
  `Vec` (no ownership transfer needed). (6) `tabs` keeps Blood's `active: u64`.
  No `box`-named symbol (builtin collision avoided). Demo: demos/p11_chrome.craft
  — renders panel (titled), card, status_bar (segments), key_hints (2 hints),
  tabs (3 items, active=1), dumps each node tree, and asserts kinds/ids/text/
  packed styles (base/raised/sunken/selected backgrounds, rounded card border,
  x(1) padding, gap 1/2, bold/underline bits, rich-span accent/quiet fg) against
  hand-computed dark-truecolor values; PASS / exit 0. No pty test: the demo is
  fully headless (the CONVENTIONS byte-level/headless exception, as for the
  p1-p10 widget demos). Regression: demo.craft builds (--os-binding posix),
  lib.craft 13/13 (one new chrome test), p10_vlist/p10_commands/p9_settle build
  and p10_vlist/p10_commands/p9_settle still PASS.
- P11.2 (done): `kit/dialog.blood` (185) ported to `src/kit/dialog.craft`.
  Public API mirrors Blood's: `ConfirmOptions` (+ `confirm_options()` defaults
  constructor), `resolve_modal_overlay`, `dialog_label_widths`, `sat_add_u64`,
  `modal`, and `confirm_dialog`. Each composes the P11.1 chrome layer
  (`chrome.emit_title`), the P8 `View<Msg>` builder (`src/view.craft`), and the
  leaf emitters (`src/leaves.craft`); hug-width sizing additionally reads the
  tokens measurement helpers (`packages/tokens/src/measure.craft`) and the
  engine line scanner (`src/engine/metrics.craft`, Blood's `tui.engine.line_bounds`).
  Wired into `src/lib.craft` (`use dialog = include(./kit/dialog.craft);`) with a
  new smoke test. Deviations: (1) Blood marks `modal` `@inline` with a
  trailing-closure body; Craft has no trailing closures and a closure cannot
  capture a generic `View(M)` (the P8.1 note), so `modal` takes a named
  `body: (^View(M)) -> void` callback, opens the overlay, emits the title, runs
  the body, and closes it, returning the close's `ViewErr` (the P11.1
  `panel`/`card` shape); Blood's `defer v.end(move g)` becomes that explicit
  close. (2) Blood's `options: X = X {}` default parameters become constructors:
  `confirm_options()` for `ConfirmOptions` and a new additive
  `sty.Overlay.default()` (in `src/style.craft`, mirroring Blood's `Overlay {}`
  field defaults incl. `backdrop`/`trap_focus` true) for `modal`'s overlay.
  (3) Blood's `Overlay { background, border, border_color, padding, ..overlay }`
  struct spread has no Craft counterpart, so `resolve_modal_overlay` copies the
  passed overlay and overwrites the resolved fields in place (the P11.1
  `resolve_panel_box` pattern); semantics match Blood's conditional defaults
  exactly. (4) Blood's `dialog_label_widths` is `priv`; Craft has no
  package-private tier and the generic `confirm_dialog` must reach it (and the
  `std.u64.saturating_add` helper), so both are `pub` and stay internal to the
  tui package by convention (the P3.4/P3.6 precedent). (5) Or-patterns are
  buggy in craft 0.1.0, so Blood's `.Hug | .Fill | .FillWeight(_)` height arms
  are written as separate arms. (6) Blood's `@inline` on `modal` has no Craft
  counterpart. Demo: demos/p11_dialog.craft — `resolve_modal_overlay` defaults
  + explicit-field survival; `modal` (overlay bg/rounded border/focus border/
  x(1) padding, overlay+backdrop flags, focus trap, hug width, title bold,
  divider fg); `confirm_dialog` roomy 80x24 (Fixed(44) width, hug height,
  xy(1,1) padding, gap 1, clipped fill-width prompt box, fill-width wrapping
  prompt text, fill-width min-height-1 gap-2 justify-end actions row, hug
  x(1)-padding buttons, ok primary, cancel-then-ok message order + msg_idx,
  nested Id scoping); hug-width 24; hug-overflow shedding to exact widths;
  stacked-actions Col at 3x8; N/Y fallback labels at 2x8; budget-sharing branch
  at 11 wide; Percent(50)+Fixed(6) height; dumps each tree, PASS / exit 0. No
  pty test: the demo is fully headless (the CONVENTIONS byte-level/headless
  exception, as for the p1-p11 widget demos). Regression: demo.craft builds
  (--os-binding posix) and runs headless exit 0, lib.craft 14/14 (one new
  dialog test), p11_chrome/p10_vlist/p10_commands build and still PASS.

- P11.3 (done): `kit/feedback.blood` (47) ported to `src/kit/feedback.craft`.
  Public API mirrors Blood's: `ToastKind`, `SpinnerStyle`, `spinner_glyph`, and
  `toast`, plus the three helpers Blood kept `priv` (`toast_pen`,
  `ASCII_SPINNER`, `BRAILLE_SPINNER`) and `spinner_glyph_braille` for the
  default style. `toast` composes the P8 `View<Msg>` builder (src/view.craft)
  and the hazard-stripping leaf emitter (`src/leaves.craft` `text_untrusted`),
  opening a keyed `Row` sized `Fill` x `Fixed(1)` on `th.raised` with
  `Insets.x(1)` padding. Wired into `src/lib.craft`
  (`use feedback = include(./kit/feedback.craft);`) with a new smoke test.
  Deviations: (1) Blood's `@derive(std.Eq, std.Show, Copy)` on the two unit
  enums is dropped — Craft value enums are already Copy and the compiler
  supplies structural `Eq` for unit enums (deriving it is E506); nothing
  formats these two, so no `Show`/`Format` impl either (the demo prints their
  cases through local name helpers). (2) Blood's default argument
  `style: SpinnerStyle = SpinnerStyle.Braille` has no Craft equivalent, so
  `spinner_glyph_braille(frame)` reproduces the default next to the explicit
  two-argument `spinner_glyph(frame, style)` (the P11.2 `confirm_options()`
  precedent). (3) `toast_pen` and the two glyph tables are `pub`: Craft has no
  package-private tier and a unit-private helper reached from a generic
  instantiation does not link (P3.4 precedent); they stay internal to the tui
  package by convention. (4) Blood's `toast` opens a `row_keyed` block whose
  body is the trailing closure; Craft has no trailing closures, so `toast`
  opens the keyed row, emits the same `text_untrusted` child inline, and
  closes it, returning the close's `ViewErr` (the P11.1 `status_bar` /
  `key_hints` / `tabs` shape). Blood returns nothing; callers that do not care
  discard the status. (5) The `priv const [str; N]` tables are `[N]str` arrays
  (Craft's `[N]T` array syntax, `.len` field, `a[i]` indexing). No `box`-named
  symbol (builtin collision avoided). Demo: demos/p11_feedback.craft —
  braille/ascii frame sequences over 12 and 6 frames against the hand-computed
  strings, the Braille default matching the explicit form for every frame,
  mod-10 / mod-4 wrap at frame 1_000_000_007, table lengths; `toast_pen`
  mapping all four severities to `link`/`ok`/`warn`/`danger`; the Info toast
  tree (`Row { Text }`, keyed id under the root scope, `Fill` x `Fixed(1)`,
  raised background, x(1) padding, gap 0, link ink on raised, bold bit, leaf
  text and slice bounds, `finish_build`); every severity's ink + attribute
  mask on its leaf; a hostile `saved` ESC `[31m` `!` message stripped to
  `saved!` with no surviving ESC; and two toasts stacked in a `Col` (5 nodes,
  per-toast keyed ids, concatenated leaf text); dumps each tree, PASS /
  exit 0. No pty test: the demo is fully headless (the CONVENTIONS
  byte-level/headless exception, as for the p1-p11 widget demos). Regression:
  demo.craft builds (--os-binding posix), lib.craft 15/15 (one new feedback
  test), p11_dialog/p11_chrome/p10_vlist build and still PASS.
- P11.4 (done): `kit/table.blood` (262) ported to `src/kit/table.craft`.
  Public API mirrors Blood's: `TableCol` (+ `table_col` defaults constructor),
  `TableSort` (+ `table_sort`), `TableState` with `new` / `clamp` / `select` /
  `move_by` / `toggle_sort` / `visible_bounds` / `handle_key`, the width
  resolvers `table_resolve_widths` / `table_resolve_widths_with`, and the
  declaration builders `table_header` / `table_row` / `table_cell`. Deviations:
  (1) Blood's field defaults (`TableCol.align = .Start`, `TableCol.sortable =
  true`, `TableSort.desc = true`) have no Craft counterpart, so `table_col` and
  `table_sort` constructors reproduce them (the P11.2 `confirm_options()`
  precedent); fields stay public for the rest. (2) Blood's `mut st: TableState`
  in-out params are `self: ^TableState` methods and read-only params are
  `self: ref(TableState)`; Craft has no `mut` value params. (3) Blood's
  by-value `Vec<TableCol>` / `Vec<Vec<str>>` params are shared borrows
  (`&vec.Vec(TableCol)` / `&vec.Vec(vec.Vec(str))`); the nested `Vec(Vec(str))`
  is read through `get_ref` because `Vec` is not `Copy` (the P11.1
  `key_hints` / `tabs` precedent). (4) Blood's `priv` helpers (`active_sort`,
  `header_justify`, `cell_width`) cannot stay private: Craft has no
  package-private tier and a unit-private helper reached from a generic
  instantiation does not link (P3.4 precedent); all three are `pub` and stay
  internal to the tui package by convention (the P11.1/P11.2/P11.3 precedent).
  (5) Blood's `@inline` `table_row` with a trailing-closure body becomes a named
  `body: (^View(M)) -> void` callback that opens the keyed row, runs the body,
  and closes it, returning the close's `ViewErr` (the P11.1 `panel` / P11.2
  `modal` shape); `table_header` opens its keyed row, emits the same children
  inline, and closes it (the P11.1 `status_bar` shape). Blood returns nothing
  from either; the returned `ViewErr` is the builder's close status. (6)
  Blood's `mut v: View<Msg>` in-out params are `v: ^View(M)` mutable-borrow
  params (the P11.1 precedent). (7) Blood's `terminal.Event` is Craft's
  `esc.Event`, matched through the P10.2 `commands.matches_chord` (release
  events never match, Kitty Shift cross-matches, Ctrl falls back to the
  unshifted `key`). (8) Blood's `std.u64.saturating_add` / `std.num.min` become
  module helpers (Craft arithmetic wraps); `move_by` computes the negative
  delta's magnitude without negating `i64` minimum (the extreme-delta case of
  `table_tests.blood`). No `box`-named symbol (builtin collision avoided).
  Wired into `src/lib.craft` (`use table = include(./kit/table.craft);`, plus
  `esc` for the key-event type) with two new smoke tests (17/17). Demo:
  demos/p11_table.craft — clamp/select/move_by retention, toggle_sort bounds +
  sortable gates + direction flips, visible_bounds viewport math (empty, zero
  view, pages, offset-past-end clamp), full handle_key navigation (arrows/vim
  keys, PageUp/Down + Ctrl+U/D, Home/End + g/G, Kitty Shift+G, release/None/
  unknown rejection, Shift rejection for k/j and Ctrl chords, i64-min page
  steps, u64-max view rows, view_rows == 0 paging by 1, raw-code Ctrl fallback,
  associated-text rejection), `table_resolve_widths` / `_with` on the ZWJ
  family (Unicode 2 vs Wcwidth 8; sorted-column arrow widths 4 vs 10), and the
  full declaration tree (header + 3 rows x 2 cells: 18 nodes, raised header
  band, quiet/accent inks, bold bits, focus/selection flags, cell widths,
  right-align text flags, keyed/index-scoped ids) plus the ascending-arrow and
  unsortable-sort-column variants; dumps each tree, PASS / exit 0. No pty test:
  the demo is fully headless (the CONVENTIONS byte-level/headless exception, as
  for the p1-p11 widget demos). Regression: demo.craft builds (--os-binding
  posix) and runs headless exit 0, lib.craft 17/17 (two new table tests),
  p11_dialog/p11_chrome/p10_vlist/p11_feedback build and still PASS.
- P12.1 (done): `terminal/screen.blood` (611) ported to
  `packages/terminal/src/screen.craft`, scoped to the parts whose dependencies
  exist in the tree. Public API: `Spot` (+ `derive_eq`), `Drawn`, `Screen`
  (pub fields grid/out/cols/rows/trows/inline/dirty/drawn/focused/inband/
  esc_due/fresh/hover/ground), `Screen.new/stale/fit/present/wait_deadline`,
  cell access (cell/front_cell/cell_width/cell_style/cell_text/put_char),
  scissor (clip_rect/push_clip/pop_clip/reset_clips), and damage
  (has_damage/is_row_damaged/settle_damage/commit/mark_all_damaged/invalidate)
  — the last two groups delegate to the P2.2 grid. The screen wraps grid.craft
  and produces frames with the existing full-frame encode.craft. Deviations:
  (1) Look/Caps/Ground/Modes are not ported yet, so the packed look key Blood
  computes via look_key is supplied by the caller as an opaque `look: u64`
  (Screen.stale/present), and hover/ground are plain Screen fields standing in
  for Look.hover/Look.ground. (2) present uses the full-frame encoder instead
  of Blood's incremental diff (P12.3) and commits the grid afterwards
  (front := next) so the damage bitset reflects only new changes; the "produce
  this frame's bytes when stale" semantics are preserved. (3) Host.show/
  sc_heard/sc_resized/sc_ground/sc_sync_caps_in/sc_apply_caps, palette handling,
  and the input decoder (read_event/keys_from_start/keys_from_host) are deferred
  to P12.4/P12.6 (host/caps/stream not yet wired to a screen); the
  resize/resume bookkeeping they drive is reduced to the grid-resize + dirty +
  drawn reset that Screen.fit performs. (4) Coordinates/dims are u32 clamped to
  grid.GRID_MAX_DIM (grid convention); out is a std/str.String (the ported
  encoder's buffer) rather than std.bytes.Bytes. (5) sc_apply_term_size's
  encoder rows_clamped flag and inline inline_area reservation ride with the
  P12.3 encoder. Not wired into any lib (consumed by path, like the other
  terminal modules). Demo: demos/p12_screen.craft — construction/clean-damage
  invariants, put_char + compat-facade cell writes and read-back (cell_text/
  cell_width, out-of-bounds blank), damage mark/settle/commit, scissor
  push/pop, first present writes a frame starting ESC [, same stamp returns 0,
  a rev change and a hover change each force a repaint, fit resizes + clears
  drawn, wait_deadline esc_due/deadline precedence, and an invalidate/commit
  damage round-trip; PASS / exit 0. Regression: demo.craft builds
  (--os-binding posix), lib.craft stays 17/17, p11_table/p11_dialog/p6_stream/
  showcase build.
- P12.2 (done): `terminal/scroll.blood` (703) + `terminal/split_scrollback.blood`
  (230) ported to `packages/terminal/src/scroll.craft` + `split.craft`.
  scroll.craft is the scroll-DETECTION half of Blood's diff encoder (the
  ncurses-hashmap idea): `scroll_if_cheaper(g, e, out, scratch, changed)` is
  the per-frame entry a diff encoder calls with the `settle_damage` count —
  under 3 changed rows (or `hard_scroll` off, or < 3 rows) it does nothing;
  else `ts_odds` hashes the changed rows and reads the odds (a changed row
  whose hash `front` held exactly once; a run of >= 3 consecutive changed
  rows), `ts_shift` names the shift of the longest run of rows that moved
  together, `ts_find` (Kadane) or `ts_find_one` (fused one-line-up/one-line-
  down cell search) finds the band, `ts_pays` prices it against the repaint it
  replaces, and `ts_write_scroll` emits the edge LF/RI or DECSTBM+SU/SD scroll
  while `ts_shift_front` shifts `front`, marks the band damaged and leaves the
  scrolled-in lines unknown. Supporting cast: the cost model
  (`ts_cost`/`ts_cost_slices`/`ts_pair_delta`/`ts_fresh_cost`/`ts_matches`/
  `ts_matches_3`/`ts_rough_row`/`ts_rough_pays`/`ts_blank_tail`), the hash
  index (`ts_probe`/`ts_index_front`), `ts_keep_hashes`, and the model types
  `Band`/`Shift`/`Odds`/`TsRough`/`ScrollStats`/`ScrollEncoder` (+`new`)/
  `ScrollScratch` (+`ts_scratch`) and the cost constants (`TS_SCROLL_COST`/
  `TS_UNHASHED_GAIN`/`TS_EDGE_SCROLL_COST`/`TS_SGR_COST`/`TS_SAMPLE`).
  split.craft ports split_scrollback.blood: `RowEnd`, `SplitScrollback`
  (+`new`/`reset`/`render_offset`/`render_offset_for_viewport`/
  `note_viewport_scroll`/`note_newline`/`publish_row`/`publish_columns`/
  `publish_snapshot_rows`), `SPLIT_FOOTER_BOTTOM_ROW` and the transition
  writers `write_split_scroll_down`/`write_split_linefeeds_at_bottom`/
  `write_split_clear_line`/`write_split_clear_row`/
  `write_split_viewport_scroll`.
  grid.craft ADDITIVE change (no API break): the `front_a`/`front_b`/
  `front_hashes` fields and `row_hash` became `pub` (scroll.craft needs them;
  P2.3 made `next_a`/`next_b` pub for the same reason).
  Deviations: (1) Blood's `Encoder` (encode.blood) is not ported until P12.3,
  so scroll.craft carries `ScrollEncoder`/`ScrollStats` holding exactly the
  fields the scroll path reads/writes (`lf`, `rows_clamped`, `hard_scroll`,
  `rep`, `pos_known`, scroll stats) with Blood's Encoder field defaults; P12.3
  should fold them into the real encoder. (2) Blood stores the search scratch
  on the grid (`g.anchors`); the ported grid omits it (P2.2), so the scratch
  is an explicit `ScrollScratch` built by `ts_scratch(rows)` and passed to the
  search functions — same buffers, same semantics. (3) Blood's
  `std.bytes.Bytes` out buffers are `std/str.String` frame buffers (screen.craft
  precedent); `out.resize(len + n, 10)` becomes n `push_byte(10)` calls. (4)
  Blood's `td_move` cursor-move optimizer is not ported; the edge-scroll path
  emits a direct CUP (`ts_move`) — same landing point, not necessarily minimal
  bytes. (5) `ts_odds` walks the damage bitset row by row (`is_row_damaged`)
  instead of word by word; equivalent because damage bits are bounded by the
  row count. (6) Blood's slice-length guards are vacuous for in-range rows (a
  row slice is exactly one row of the `cols * rows` lanes) and are dropped;
  the port indexes lanes directly and relies on Craft's bounds trapping. (7)
  Blood's by-value `mut g: Grid`/`mut e`/`mut out` params are `^Grid`/
  `^ScrollEncoder`/`^text.String` (no mut value params); read-only params are
  `^` too because Craft cannot downgrade an exclusive borrow at a call site
  (P2.2 precedent). (7) Blood's multi-variable `loop (vars)` traversals are
  `while` loops with locals; `ts_kadane`'s in-out params are inlined into
  `ts_find_one`. (8) `RowEnd` is top-level (`split.RowEnd`) — Craft enums are
  not nested; it is a unit enum, so structural Eq is automatic (no derive).
  (9) Blood's field defaults have no Craft counterpart: `SplitScrollback.new()`
  reproduces the zeroed state and `ScrollEncoder.new()` reproduces Blood's
  Encoder defaults (lf/hard_scroll true, rep/rows_clamped/pos_known false).
  (10) `@overflow(wrap)`/`@inline`/`@derive` have no Craft counterpart; Craft
  arithmetic already wraps. Neither module is wired into a lib (the terminal
  package has no lib.craft; consumed by path like its siblings).
  Demo: demos/p12_scroll.craft — A1 whole-screen up-scroll via the edge LF path
  (CUP row 4 + LF, front shifted, band damaged, stats 1/1/1); A2 partial band
  via DECSTBM+SU+margin reset (12 bytes, header row untouched, pos unknown);
  A3 no hash names a shift (duplicated-hash history) -> the cell search
  (ts_find_one) scrolls by cells; A4 < 3 changed rows -> no search; A5
  hard_scroll off -> no search; A6 dot picture (every row changed in place) ->
  the rough estimate refuses the search; A7 down-scroll via the edge RI path
  (CUP row 1 + ESC M, 2 bytes, front shifted down); B1-B36 the split state
  machine (publish/wrap arithmetic, snapshot rows with and without a final
  newline, zero-row/zero-column no-ops, viewport trims, u32 saturation, render
  offsets for two views sharing one trimmed history, and all five transition
  writers incl. the 65535 clamp); PASS / exit 0.
  Regression: demo.craft builds (--os-binding posix) and runs headless exit 0,
  lib.craft stays 17/17, p12_screen/p11_table/showcase/p2_grid/p5_raster
  build (+ p12_screen/p2_grid run PASS).
- P12.3 (done): `terminal/encode.blood` (2092) frame-diff core ported into
  `packages/terminal/src/encode.craft` (the full-frame `encode`/`push_u32`
  stay for screen.craft/hostloop.craft and the demo's compat color
  convention). New public API: `Encoder` (sync/rep/bce/lf/hard_scroll/
  rows_clamped/explicit_cursor_pos/explicit_width/stats/depth/has_frame/
  pen_known/pen_attr/pen_b/pos_known/col/row/cursor_known/cursor_shown/
  osc8/pen_link/emit_link_ids/inline/area + the P12.2 `ScrollEncoder` and
  `ScrollScratch` it embeds), `new_encoder`, `diff` (settle_damage -> sync
  bracket -> scroll_if_cheaper -> per-row diff -> link close -> cursor
  finish -> commit), `encoder_forget`, `encoder_inline`, `inline_area`,
  `encoder_on_mode`, `Encoder.note_resume`, `redraw`, `frame_capacity`,
  `write_sgr`, `write_private_mode`, `CursorShape`/`write_cursor_shape`,
  `ColorDepth` (local Mono/C16/C256/Truecolor), `write_link_open`/
  `write_link_close`, `write_explicit_width`, `EncoderStats` (all 35 byte
  counters) + `stats_accounted`. Inside a row: changed-cell scan over the
  front/next lanes, the text fast path (runs under the cursor in the pen's
  style), the non-ASCII glyph fast path, and `td_cell` (move -> SGR ->
  glyph/REP/ECH/EL); blank-tail EL, run pricing (print vs ECH vs REP), the
  cursor-move search (CUP/LF/CUU/CUD/VPA/CUF/CUB/BS/CR/CHA/print-through,
  `TmAcross`), SGR delta-vs-reset race (temp-String resolution), OSC 66
  explicit-width wrapping (kitty-placeholder aware, bounded sanitizer),
  OSC 8 link open/close, and DEC 2026 sync bracketing. grid.craft ADDITIVE:
  `Grid.link_count`/`Grid.link_url` (the link table stays private).
  scroll.craft ADDITIVE: `ScrollEncoder.col/row` recorded by `ts_move` so
  the embedding `Encoder` resumes cursor tracking after a scroll.
  Deviations: (1) no palette/capability integration (`pal_*`,
  `color_cache`, `td_color_nearest`, `palette_slot`) — color_caps.blood is
  P12.4; depth still applies: Mono drops colors, C16/C256 quantize RGB to
  the nearest ANSI-16/xterm-256 (Blood quantizes against the terminal's
  configured palette), Truecolor passes RGB. (2) `encoder_follow` (Look)
  not ported — Look does not exist yet; callers set depth/osc8/bce directly
  and `redraw` on a depth change. (3) Host-side OSC writers (9/99
  notifications, 7501 program status, 7577 resume, 52 clipboard, 2/0/22
  titles/pointer, 11/12 cursor colors, 9;4 progress) and mux passthrough
  are not part of the frame diff; deferred to P12.4/P12.6. (4) The scroll
  scratch lives on the `Encoder` (the grid omits Blood's `g.anchors`), and
  `diff` commits with the grid's `commit` (re-hashing damaged rows) instead
  of Blood's `commit_hashed` fast path — same state, one hash pass per row.
  (5) `std.bytes.Bytes` -> `std/str.String` frame buffers (screen.craft
  precedent); the SGR delta-vs-reset race uses a temporary String instead
  of Blood's in-place `copy_within`. (6) `td_encode_rows` walks rows via
  `is_row_damaged` instead of scanning the damage bitset words (equivalent;
  the bitset is bounded by the row count). (7) `@inline`/`@derive` have no
  Craft counterpart. Demo: demos/p12_encode.craft — golden-byte frames:
  S1 first frame (home CUP, SGR reset form, text run, fg delta, bold-on
  reset race `0;1` beats delta `1;39`) + stats accounting; S2 damage patch
  via print-through move + fg delta; S3 blank-tail EL; S4 Grid.clear +
  repaint; S5 style change on an existing cell (fg delta; bold-off reset
  race); S6 hardware cursor show/LF+print-through move/CUF+CUU/BS hide +
  frame counts; S7 REP run (`z` + `CSI 5 b`); S8 ECH run (`CSI 5 X` when
  fewer bytes than printing); a no-change frame that only hides the cursor;
  `stats_accounted == bytes` invariant; PASS / exit 0. Scroll-band
  integration stays covered by p12_scroll.craft (P12.2). Regression:
  demo.craft builds (--os-binding posix), runs headless exit 0 (unchanged
  non-tty message), lib.craft stays 17/17, p12_scroll/p12_screen build +
  PASS, showcase builds, test_demo_pty/test_showcase_pty/test_demo_p9d_pty
  PASS.
- P12.4b (done): `terminal/color_caps.blood` ported to
  `packages/terminal/src/color_caps.craft` (module pre-existing from the
  first P12.4 attempt; this pass fixed a real port bug and added the demo).
  Bug fixed: `push_u64` double-added the ASCII offset (`48 + buf[i]` where
  `buf` already held `'0'+digit`), corrupting every numeric field it wrote —
  XTGETTCAP probe ids, palette slot numbers, OSC 104 resets. Demo
  `demos/p12_color_caps.craft`: env/term-name -> `Caps` mapping (depth,
  glyphs, osc8/osc52, rep, bce, mux, notify, width_method, identity
  mismatch, tmux/zellij/screen/mux quirks, remote snapshot), probe writers
  (`write_caps_probe*`, extended batch), scripted queries answered through
  `caps_replies.apply_reply_raw` (XTVERSION/DA1/DECRPM -> image protocol,
  explicit-width CPR pairs, `apply_term_width` gating), width-method
  selection, OKLab palette quantizer, OSC 11 ground + stamp, OSC 4/104 wire
  writers; PASS / exit 0. Note: XTVERSION of a Kitty identity infers
  `kitty_graphics` (caps_replies identity sync), so Auto image protocol
  resolves to Kitty even when sixel was also answered. Regression:
  demo.craft builds (--os-binding posix), lib.craft 17/17, p12_caps_replies
  /p12_encode build + PASS, showcase builds.

- P12.6 (done): `terminal/host.blood` (1463) ported to
  `packages/terminal/src/host.craft` (additive: the existing raw-mode/tty
  surface — `is_tty`/`write_str`/`clear`/`read`/`Term` — is unchanged, so
  demo.craft/showcase.craft/p6 readers keep working). New public API:
  `Winsize` (+`winsize_cells`), `HostOptions` (+`host_options_base`),
  `HOST_MIN_READ_BUF`/`HOST_READ_SHORT_BUF`/`HOST_READ_FOREVER`, `Host`
  (`open`/`open_options`/`open_fds`/`close`/`is_tty`/`write`/`size`/`read`/
  `last_read_was_report`/`waker`/`apply_reply`; pub fields `in_fd`/`out_fd`/
  `active`/`status`/`opts`/`caps`/`ground`/`last_size`/`inline_rows`).
  Entry: raw mode -> alt screen + cursor hide + focus + bracketed paste +
  mouse (Blood's `host_enter_modes` wire order, minus DEC 2048) -> capability
  probe batch (`write_caps_probe_options`) -> TIOCGWINSZ size probe -> wake
  channel. `Host.read` waits on the wake channel + input fd in <=25 ms slices,
  polls TIOCGWINSZ each slice (Blood's SIGWINCH replaced by polling; 2048 not
  requested), emits Blood's synthetic `CSI = 48 ; rows ; cols ; height ;
  width t` report (`HOST_READ_SHORT_BUF` = -2 on a too-small buffer), and
  feeds every byte through an internal reply stream so
  `caps_replies.apply_event` updates `Host.caps` and OSC 11 updates
  `Host.ground` automatically. `Host.close` writes the inverse sequences
  (Blood's on/off pairs, incl. the cursor-hide step's `?2026l`/OSC-8/SGR
  reset preamble) and restores termios. Inline mode reserves rows with
  Blood's on/off sequences (no SIGCONT replay slot). Deviations: relative-ms
  timeouts instead of absolute-ns deadlines; no Windows/`term_exit`
  crash-snapshot path (explicit inverse writes); kitty/pixel-mouse/theme
  negotiation (`Modes`/`Host.apply`) not ported — replies are recorded in
  `caps` (`kitty_keyboard_queried`, `sgr_pixels`, `color_scheme_updates`)
  but never pushed; cursor-shape/colour/progress OSC setters, clipboard
  (OSC 52), `set_in_paste`/`sync_input_deadline`/`set_inline_rows` and the
  step clock not ported (no cleanup-slot registry); failed entry probe
  writes do not abort (Blood aborts). Demo: demos/p12_host.craft — pty
  smoke run: alt-screen enter/leave bytes, capability probes on the wire,
  frames, a mid-run TIOCSWINSZ resize answered by the synthetic report
  ("RESIZE 100x30"), clean close; headless (no tty) run exits 0. Harness:
  pty_harness gained `run_pty_timeline` (scheduled writes/resizes).
  Regression: demo.craft builds (--os-binding posix) + headless exit 0,
  lib.craft 17/17, p12_wake/p12_color_caps PASS, showcase builds +
  showcase/demo/p6_input/p6_stream pty tests PASS.

- P12.7 (done): per-cell diff encoder upgrade (tea parity item 6). The P12.3
  encoder selected work by damage regions (the per-row damage bitset); the
  upgrade makes selection content-based, cell by cell, the granularity tea's
  renderer uses. `encode.craft` `td_encode_rows` no longer consults
  `is_row_damaged`: it walks every row through `Grid.row_differs` (a pure
  front/next lane comparison) and `td_encode_row` then finds changed cells
  with `lane_differs` — so what gets drawn depends only on content, never on
  how the content was produced: a row changed outside the damage-marking
  write API (raw lane writes) is still encoded, and a row the scroll path
  moved back into agreement is skipped without a damage-bit consultation
  (this subsumes Blood's post-scroll `row_differs` filter, so the
  `scrolled` flag and the `scrolls_before` bookkeeping are gone). Run
  splitting (`td_run`, the REP/ECH/print pricing in `td_cell`) and the
  cursor-move search (`td_move`/`td_move_known`/`td_through_cost`, the
  text fast path, the blank-tail EL) were already per-cell and are
  unchanged. `diff` now counts changed rows content-based (a `row_differs`
  scan) for the DEC 2026 sync bracket and the scroll search's row budget —
  Blood gates both on the damage bitset; content-based keeps the bracket
  balanced with what the per-cell encoder actually draws (a raw-lane-write
  frame has no damage bit but does draw). `settle_damage` still runs for
  its bit-pruning side effect (the scroll search reads those bits).
  grid.craft ADDITIVE: `Grid.commit_per_cell` — commits by content (every
  row whose `next` differs from `front` advances `front`, then all damage
  bits clear), so the encoder's model of the terminal stays exact even for
  writes that bypassed the damage-marking API; for grids kept through the
  normal write API it is identical to `commit`. Public API: no encoder
  surface changed (`diff`/`Encoder`/stats keep their signatures); the only
  addition is `Grid.commit_per_cell`. Deviations from Blood: (1) Blood's
  `td_encode_rows` is damage-bitset driven; the port drops the region gate
  (that IS the upgrade) and keeps Blood's per-cell drawing machinery —
  same bytes on well-formed grids (p12_encode goldens unchanged), strictly
  more coverage on grids mutated outside the write API. (2) The sync-bracket
  and scroll row-budget counts are content-based, not
  `settle_damage`-based (Blood's are damage-based); equal on well-formed
  grids. (3) `diff` commits with `commit_per_cell` instead of Blood's
  `commit_hashed` fast path (the ported grid has none); one hash pass per
  changed row. Demo: demos/p12_celldiff.craft — golden-byte tests of the
  per-cell granularity: C1 single-cell edit (CUB + glyph, `stats.cells`
  +1, nothing else touched); C2 sparse changes across three rows (row 0
  untouched, CUP + glyph + LF + print-through + glyph, cells +2); C3 full
  clears (clear + identical repaint emits 0 bytes and counts as skipped;
  clear alone erases with CUP + EL per row); C4 raw lane mutation that
  bypasses the damage bitset is still encoded (the decisive per-cell proof:
  a damage-region encoder would miss it; damage bit verified clear before
  the frame); C5 run splitting (REP run first frame, changed-run repriced
  print-vs-REP second frame); plus the `stats_accounted == bytes`
  invariant; PASS / exit 0. Regression: demo.craft builds
  (--os-binding posix) + headless exit 0, lib.craft stays 17/17,
  p12_encode/p12_screen/p12_scroll/p2_grid/p2_draw/p12_color_caps build +
  PASS, p12_host/showcase build.

- P13.5 (done): `win_console.blood` (1285) skip documented — Windows-only console backend; this port targets POSIX (host.craft POSIX path + pty-driven tests cover the terminal surface). Port only if Windows support is requested.

## Phase 14 — tea parity extensions (post-Phase 13)

Features surveyed from `../claw/plugins/tea/` that the Blood port lacks.
Sequenced after Phase 13; item 6 stays optional and last.

- **P14.1** checkbox + radio/radio_group + paginator widgets (tea parity).
- **P14.2** tree widget on the vlist/Fenwick substrate (tea parity).
- **P14.3** markdown -> rich spans renderer (tea parity).
- **P14.4** filepicker widget (tea parity).
- **P14.5** headless snapshot test mode: golden frame output without a pty
  (tea parity; complements the pty-driven tests).
- **P14.6** OPTIONAL, LAST: embedded PTY terminal (libvterm-style) + image
  display (kitty/sixel graphics emission) — stretch goals.

- P14.1 (done): tea form widgets ported to `src/kit/forms.craft` from the Claw
  `tea` plugin (`../claw/plugins/tea/tea_checkbox.c`, `tea_radio.c`,
  `tea_radio_group.c`, `tea_paginator.c` — 567 lines of C). Public API:
  `Checkbox`/`checkbox`/`Checkbox.toggle`/`Checkbox.handle`/`checkbox_row`,
  `Radio`/`radio`/`radio_value`/`Radio.select`/`Radio.handle`/`radio_row`,
  `RadioGroup`/`RadioGroup.new`/`clamp`/`move_by`/`goto`/`value`/`label`/
  `handle_move`/`handle_select`/`radio_group_row`, and `Paginator`/`paginator`/
  `pages`/`clamp`/`set_total`/`goto`/`next`/`prev`/`items_on_page`/`fraction`/
  `text`/`handle`/`paginator_row`, plus the `write_u64`/`mark_pen`/
  `cursor_pen`/`checkbox_mark`/`radio_mark`/`radio_options_copy` helpers.
  Deviations from tea:
  (1) tea's components are C structs driven by a `props` value map whose
  handlers return a `TeaCmd *` message. Craft has neither, so each widget is a
  `pub struct` with public fields and plain methods; the tea message payload
  *is* the return value (`Checkbox.handle` -> whether it flipped,
  `RadioGroup.handle_select` -> the tea `radio_selected` index), which a Craft
  caller folds into its own `Msg`.
  (2) tea emits raw SGR bytes per glyph; the Craft builders emit theme pens
  through `leaves.text` (accent when focused, ok when checked, quiet otherwise),
  matching the src/kit precedent instead of hard-coding colours. tea's checkbox
  and single-radio ink is `mark_pen` (focused wins); its `rg_view` accents only
  the cursor row, so the group builder uses `cursor_pen` (`on && focused`).
  (3) tea's paginator paints one styled dot per page (or `n/N` under
  `arabic`). A Craft declaration is a node tree, so `paginator_row` emits one
  text leaf: `"page x of y"`, or tea's `"x/N"` when `arabic` is set. tea also
  emits nothing at all for a single-page paginator; the Craft builder keeps the
  keyed row and omits only the label leaf, so the tree shape stays stable.
  (4) tea's C state uses `int` page/index fields with negative-value clamping
  (`if (sel < 0) sel = 0`, `if (total < 0) total = 0`). Craft's `u64` has no
  negative space, so those lower clamps are structurally unreachable and are
  replaced by `Paginator.prev` guarding `page > 0`.
  (5) tea's `strdup`ed label/value strings are borrowed `str` fields here (the
  src/kit precedent), and `RadioGroup.new` copies the caller's option list
  because `vec.Vec` has no `clone`.
  Semantics kept exactly: the disabled gates in `cb_update`/`radio_update`/
  `rg_update`; `rg_init`'s two-placeholder fallback and its clamp of `sel` into
  `0..n - 1` (so an out-of-range `selected` lands on the LAST option); non-
  wrapping up/down stepping with the `k`/`j` aliases; `pages = ceil(total /
  per_page)` floored at 1 with `perPage < 1` raised to 1; and `itemsOnPage`'s
  clamped remainder. Demo: `demos/p14_forms.craft` (170 assertions over state,
  key routing, and the declaration trees; PASS / exit 0). lib.craft grows five
  smoke tests (22/22).
- P14.2 (done): tea tree ported to `src/kit/tree.craft` from the Claw `tea`
  plugin (`../claw/plugins/tea/tea_tree.c` — 78 lines of C). Public API:
  `TreeNode`/`tree_node`, `Tree`/`tree`, `TreeMsg`, `NO_PARENT`, `Tree.clear`,
  `Tree.add`, `Tree.add_node`, `Tree.viewport_rows`, `Tree.rebuild`,
  `Tree.set_size`, `Tree.node_at`, `Tree.cursor_node`, `Tree.selected_node`,
  `Tree.label_at`, `Tree.cursor_label`, `Tree.row_count`, `Tree.window`,
  `Tree.move_to`, `Tree.move`, `Tree.goto_first`, `Tree.goto_last`,
  `Tree.select`, `Tree.expand`, `Tree.collapse`, `Tree.toggle`, `Tree.open`,
  `Tree.close`, `Tree.activate`, `Tree.handle_key`, `tree_row_text`,
  `tree_pen`, `tree_rows`. Deviations from tea:
  (1) tea's tree is a C struct over a `props` value map returning `TeaCmd *`;
  Craft widgets are pub structs with plain methods (P14.1 precedent), and the
  message slot becomes the `TreeMsg` enum a caller folds into its own `Msg`.
  (2) Enter *activates* (`TreeMsg.Activated(node)`, committing `selected`)
  instead of tea's toggle-in-place; `toggle`/`open`/`close` keep tea's
  semantics for callers that want them.
  (3) Flattened rows ride `vlist.VList` (one height-1 Fenwick row per visible
  node) so the viewport window comes from `visible_range`/`seek` (P10.3
  substrate); tea rebuilds one flat `Vis` array per key. Rebuild stays
  O(visible) per key, like tea's.
  (4) Node model is `{label, depth, parent, expanded, focusable, children}`
  over a `u64`-id forest (`add(parent, label)`, `NO_PARENT` for top level);
  tea's single-root TeaValue tree is the one-top-level-node case. Labels are
  borrowed `str` fields (src/kit precedent); children are ids.
  (5) tea has no focusable notion — every row takes the cursor; here
  `focusable` gates Up/Down/Home/End/Page stepping (nearest focusable row in
  the step direction, staying put when none), while `move_to` places the
  cursor programmatically without the gate.
  (6) tea's `selected()` reads the label under the cursor; here `cursor` is
  the highlight and `selected` the committed row (Enter commits
  `selected = cursor`), so selection and cursor are both present;
  `cursor_label` keeps tea's `selected()` reading.
  (7) tea emits raw SGR per glyph; `tree_rows` emits theme pens through
  `leaves.text` (P14.1 precedent): cursor and root rows take `theme.accent`
  (cursor also bold), other rows `theme.quiet`. tea's non-cursor prefix is
  three columns against the cursor's two; the builder aligns both to two.
  Semantics kept exactly: pre-order flatten with expanded-gated children;
  `rows = max(1, height - showHelp)`; empty-tree zeroing; cursor clamp into
  `0..nv-1`; offset only moves when the cursor leaves the window (up to the
  cursor above, `cursor - rows + 1` below) then clamps to `max(0, nv - rows)`;
  the `c->n` childless guard on toggle/open/close; tea's key map (Up/`k`,
  Down/`j`, PageUp/`b`, PageDown/`f`/Space, Home/`g`, End/`G`, Right/`l`,
  Left/`h`, Enter) and glyphs (`▼`/`▶`/`→`, two-space indent); insertion-order
  children with no sorting. Demo: `demos/p14_tree.craft` (flattened row order,
  vlist visible_range windows, cursor/selection, key routing, and the
  declaration tree against hand-computed expectations; PASS / exit 0).
  lib.craft grows four smoke tests (26/26).

- P14.3 (done): markdown -> rich spans ported to `src/kit/markdown.craft` from
  the Claw `tea` plugin (`../claw/plugins/tea/tea_markdown.c` + `tea_markdown.h`
  — 1195 lines of C). Public API: `MdSpan`/`md_span`, `MdKind`, `MdNode`/
  `md_node`, `MdDoc`/`md_doc`, `parse`, `parse_inline`, `render`, `styled`,
  `marker_pen`, `marker_bold`, `item_prefix`. Two stages, mirroring tea's
  `segs`/`tea_markdown_render_in` split: `parse` builds an `MdDoc` (a node arena
  plus a span arena, both referenced by `u32` index) and `render` walks it into
  the P8 `View<Msg>` declaration builder through the `src/leaves.craft`
  emitters. `MdNode` is deliberately flat — nesting lives in `children` and
  inline runs in `spans` rather than in a recursive struct, because a
  self-recursive struct carrying payload vectors does not lower reliably to the
  C backend.
  Semantics kept from tea: the block dispatch order (fenced code, ATX heading,
  setext heading, rule, blockquote, list, paragraph); the inline grammar
  (backslash escapes, `<url>` autolinks, bare `http(s)://` URLs at a word
  boundary with trailing sentence punctuation trimmed, `` `code` `` spans,
  `***`/`**`/`*` (and `_`) emphasis, `~~strike~~`, `[label](url)` links,
  `![alt](url)` images); `-`/`*`/`+` bullets, `N.` ordered markers and
  `[ ]`/`[x]`/`[X]` task markers; `#`..`######` with trailing `#`/space
  stripped; setext `===` as level 1 and `---` as level 2; rules of three or more
  `-`/`*`/`_`.
  Deviations from tea (and why):
  (1) tea flattens nested lists into independently-indented paragraphs; here the
  nesting is kept in the node tree and `render` re-flattens it to one leaf per
  item with a two-space-per-level indent, so a caller can walk the structure.
  (2) tea does its own ANSI word-wrap to `opts.width` and emits raw SGR per
  glyph; wrapping is delegated to the kit's RichText layout and colour comes
  from theme pens (the `src/kit` precedent set by P14.1/P14.2), so the renderer
  is depth-aware and testable without a terminal.
  (3) Links become real OSC 8 hyperlink spans (`leaves.link_span`) carrying the
  URL instead of tea's inline `label (url)` text.
  (4) Span text is owned (`text.String`) rather than borrowed: paragraph and
  quote text is assembled from several source lines, so a borrowed slice would
  not outlive the parse. tea likewise malloc()s each segment.
  (5) Marker ink follows tea's `38;5;39;1` / `;42;1` / `;244` triple mapped onto
  theme pens: bullets/numbers `theme.accent`, `[x]` `theme.ok`, `[ ]`
  `theme.quiet`, with tea's bold-on-marker rule (`marker_bold` is false only for
  an unchecked task).
  (6) NOT ported, being outside the subset this task targets: tables
  (`render_table`), terminal/definition lines (`: ` / `~ `), reference-style
  links plus the trailing `References` block (`add_refs`), sandbox image
  rendering (`image_block`), and `:emoji:` name expansion. A `|` row is plain
  paragraph text; `![alt](url)` renders as a link span labelled with the alt
  text (tea's own no-sandbox fallback is a text placeholder too).
  Demo: `demos/p14_markdown.craft` — kitchen-sink parse tree, inline grammar
  (bold/italic/code/strike/bold-italic/link/autolink/bare-url trimming),
  setext levels, ordered and task lists with their marker prefixes and inks,
  backslash escapes, and the rendered declaration tree (node kinds, marker and
  gutter spans, nesting indent, theme inks, OSC 8 link target) against
  hand-computed expectations; PASS / exit 0. lib.craft grows one smoke test
  (27/27).
