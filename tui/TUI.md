# tui — Craft port of the Blood `pkg/tui` core

A Craft port of the foundational, self-contained layer of the Blood
[`pkg/tui`](../../refs/blood/pkg/tui) whole-cell terminal-UI toolkit.

## Scope

The Blood `pkg/tui` package is ~26,000 lines across 48 files, and it sits on
~57,000 more lines of dependencies (`pkg/terminal` ~40k, `pkg/fuzzy` ~8.6k,
`pkg/ui/tokens` ~7k, `pkg/ui/doc` ~1.5k). A full port is far beyond a single
example, so this port covers the **type vocabulary** every other layer is built
on: the packed color lane, hierarchical node identity, and the typed
layout/style vocabulary. All of it is self-contained — none of it depends on
the unported `pkg/terminal` / `pkg/ui` stack.

| module | Blood source | contents |
|---|---|---|
| `src/color.craft` | `pkg/ui/tokens/cell_bits.blood`, `pkg/tui/color.blood` | `PackedColor` (32-bit color lane), `COLOR_TAG_*`, SGR `ATTR_*` bits |
| `src/id.craft` | `pkg/tui/id.blood` + `engine/packed.blood` (`id_mix`/`id_step`) | `Id` (SplitMix64 hierarchical identity), `NO_ID`, `ROOT_ID`, `child`/`index`/`none`/`root`/`is_none` |
| `src/style.craft` | `pkg/tui/style.blood` (+ `InkPen` from `theme.blood`, `Cut`/`TextAlign` from `pkg/ui/tokens`) | `Sizing`, `Insets`, `Style`, `Box`, `Scroll`, `Overlay`, the leaf `*Options`, and the `Align`/`Justify`/`Border`/`Anchor`/`Axis`/`Emphasis`/`Cut`/`TextAlign` enums |
| `src/engine/packed.craft` | `pkg/tui/engine/packed.blood` | Engine-internal 16-byte packed `TuiStyle` + `BORDER_*`/`OVERLAY_*`/`ALIGN_*`/`JUSTIFY_*`/`SFLAG_*` discriminants and pack/unpack helpers (engine-internal; consumed by later engine tasks) |

### Not ported (out of scope)

The bulk of `pkg/tui` and its dependencies are deliberately excluded because they
require the unported `pkg/terminal` / `pkg/ui` stack:

- `view.blood` — the declarative `View<Msg>` builder (needs the engine).
- `runtime.blood`, `engine/{host,settle}.blood` — `Runtime`, `run`, terminal I/O.
- `engine/*` — slab, layout (metrics/measure/flex/place/hit), focus, rasterizer.
- `input.blood`, `vlist.blood`, `commands.blood`, `canvas.blood`, `harness.blood`.
- `kit/*` — themed reusable widgets.
- `theme.blood`'s `Theme` resolver (needs `pkg/terminal` color resolution); only
  the simple `InkPen` was ported (into `style.craft`).

## Port notes (Blood -> Craft)

- **No field defaults, no struct spread.** Blood option structs use field
  defaults (`pub top: u8 = 0`) and struct spread (`.{ width: .Fill, ..base }`).
  Craft has neither, so every literal spells out all fields, and a private
  `*_base()` constructor plus field mutation replaces spread (e.g. `Box.hug()`,
  `Box.fill()`, `Box.fixed(w, h)`).
- **Payload enum variants are positional.** Blood's `Sizing.Fixed { cells: u16 }`
  becomes Craft's `Sizing.Fixed(u16)`.
- **Equality.** Craft provides structural `Eq` for unit enums and built-ins
  automatically; structs and payload enums use `derive.derive_eq(T)`. Types where
  Blood defined *semantic* equality (`Style`, `TextOptions`, `ButtonOptions`,
  `InputOptions` — comparing resolved SGR masks rather than raw flags) get a
  hand-written `*.equal(a, b)` instead.
- **String hashing.** Blood's `name.hash()` becomes `std/hash`'s `hash_str`
  (FNV-1a) in `Id.child`.
- **Omitted FFI-bound functions.** `Border.to_term` and `to_term_style` return
  `pkg/terminal` types and are not ported.

## Known compiler bug (worked around)

`craft` 0.1.0 has a bug with **or-patterns on qualified enum variants**: a
pattern like `Border.LeftThick | Border.LeftThin => { ... }` also matches
variants that are *not* in the list (e.g. `Border.Rounded`). `Border.is_partial`
and `Border.insets` originally used such or-patterns, so they are written with
one arm per variant instead. Minimal repro:

```craft
match b {
    Border.LeftThick | Border.LeftThin => { true }   // ALSO matches Border.Rounded
    _ => { false }
}
```

## Build & test

```sh
craft check examples/tui/src/lib.craft   # type-check the whole package
craft test  examples/tui/src/lib.craft   # run the smoke tests
```

Consumers import a submodule directly, e.g.
`use tui_color = include(examples/tui/src/color.craft);`.

## Grid-first canvas (L1)

The grid is the primary canvas. Layering, bottom to top:

```
terminal I/O  ->  grid + damage (terminal/src/grid.craft)
               ->  gridapi      (src/engine/gridapi.craft — the public surface)
               ->  view builder / kit widgets / raster   (consumers)
```

- **grid + damage** (`terminal/src/grid.craft`, `draw.craft`): two-lane cell
  storage, per-row damage bits, scissor clip stack. Not editor-facing.
- **gridapi** (`src/engine/gridapi.craft`): THE public API editors use —
  `paint_cell`, `paint_run`, `paint_rect`, `clear_rect`, `mark_damage_row`,
  `mark_damage_rect`, `clear_damage`, `cursor`, plus a `Canvas` struct that
  re-exposes the same surface as methods over a held `grid.Grid`. Colors are
  raw packed words (`0` = terminal default), matching themes and
  `packed.TuiStyle`.
- **view builder / kit / raster** (`src/view.craft`, `src/kit/*`,
  `src/engine/widgets.craft`): consumers of gridapi. They lay nodes out, then
  paint results into the grid through the surface above; they never touch
  lanes or damage words directly.

### When to use which

| Task | Use |
| --- | --- |
| Paint one cell / a text run / a filled rect | `gridapi.paint_cell` / `paint_run` / `paint_rect` |
| Blank a region | `gridapi.clear_rect` |
| Force a re-emit (raw lane writes, external change) | `gridapi.mark_damage_row` / `mark_damage_rect` |
| After encoding damaged rows | `gridapi.clear_damage` |
| Move/hide the hardware cursor | `gridapi.cursor` |
| Hold a canvas as state | `gridapi.Canvas` (methods delegate 1:1) |
| Declarative UI trees | the `View<Msg>` builder (it rasterizes via gridapi downstream) |

A frame is: `paint... ; encode the damaged rows ; gridapi.clear_damage`.
Demo: `demos/l1_gridapi.craft` (headless, prints PASS).
