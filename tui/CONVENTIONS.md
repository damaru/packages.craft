# Craft porting conventions (Blood -> Craft)

Guidance for porting `refs/blood/pkg/**` to Craft under `examples/tui/`.
Read `book/llm-guide.md` for the full grammar. Key rules + pitfalls learned the hard way:

## Bindings & types
- `const x = ...` (immutable) / `var x = ...` (mutable). There is NO `let`.
- No numeric literal suffixes: write `42 as u64`, `0x9E37_79B9_7F4A_7C15` (underscores OK).
  Large u64 constants: hex is safest. Integer overflow WRAPS (matches Blood `wrapping_*`).
- Floats: `1.0`, `64.0`, `1e18`; convert with `as f64` / `as i64` (truncates toward zero).
- `void` is return-only. No 0-/1-tuples.

## Structs
- `pub struct Name { pub field: T, ... }`. NO field defaults, NO struct-spread (`..base`).
  Every literal must spell out ALL fields. To mimic defaults, write a private `name_base()`
  constructor returning the all-defaults value, then mutate: `var b: Box = box_base(); b.x = 1; return b;`.
- Value types: pass by value; use `var` locals to mutate. Fields are public unless encapsulation matters.

## Enums
- `pub enum Name { A, B, Fixed(u16), ... }` — payload variants are POSITIONAL (`Fixed(u16)`),
  not named (`Fixed { cells: u16 }`). Construct `Name.Fixed(10)`; match `Name.Fixed(cells) => {...}`.
- **Equality:** the compiler AUTO-provides structural `Eq`/`PartialEq` for UNIT enums and builtins.
  Do NOT `derive_eq` a unit enum (E506 error). For payload enums and structs, call
  `derive.derive_eq(T);` (and `derive.derive_hash(T);`) after the declaration, with
  `use derive = include(std/derive.craft);`.
- **OR-PATTERNS ARE BUGGY** in craft 0.1.0: `A | B => ...` also matches variants NOT in the list.
  NEVER use or-patterns; write one arm per variant.

## Functions & methods
- Free/associated: `pub fn Name.helper(x: T) -> R { ... }` (no `self`). Call `Name.helper(x)`.
- Method: `pub fn Name.method(self: Name, ...) -> R` or `self: ^Name` for mutation.
- `match` arms are `Pattern => { block }` (always braces). `return match x { ... };` for value position.
- `if`/`match` as expressions work, but imperative (`var r = ...; if c { r = a } else { r = b }`) is safest.

## Imports & modules
- `use alias = include(std/foo.craft);` (stdlib, bare) or `use alias = include(./foo.craft);` (relative).
- `../` relative paths work for cross-package includes (e.g. `include(../packages/tokens/src/cell_bits.craft)`).
- Each `.craft` file is a module; symbols are reached via the alias (`alias.Symbol`). There is no
  implicit same-namespace visibility like Blood — include what you use.

## Errors / Option
- `Result(T, E)` is written `T or E`; `Option(T)` is `Some(v)`/`None`. Use `?`, `or`, `or else (e) { ... }`.
- `trap(msg)` for unrecoverable. `defer { ... }` is block-scoped.

## Tests
- `test "name" { ... }` items. `use a = include(std/assert.craft);` then `a.assert(bool_expr);`
  (avoid `a.assert_eq` on types without `Format`). Run: `craft test <file>`.

## Verification loop (MANDATORY)
- After writing/editing a file: `./compiler/build/craft check <file>` must exit 0.
- For packages with tests: `craft test <file>` must pass.
- Iterate on compiler errors; do not move on with a failing file.

## Layout for this port
- `examples/tui/packages/<dep>/src/*.craft` — ported dependencies (tokens, doc, fuzzy, terminal, ansi).
- `examples/tui/src/*.craft` — the `tui` library itself.
- Each dependency package: `craft.toml` + `src/lib.craft` (root that `include`s its modules) + modules.
- Consumers include specific submodules directly: `use color = include(../packages/tokens/src/cell_bits.craft);`.

## Generics (IMPORTANT — no angle brackets)
- Craft does NOT use `<...>`. Generic type instantiation uses PARENTHESES:
  `Option(u16)`, `Vec(T)`, `HashMap(K, V, H)`, `Result(T, E)`, `ref(a, T)`, `mut(a, T)`.
- Enum construction in EXPRESSIONS is qualified: `Option.None`, `Option.Some(v)`.
  In MATCH PATTERNS it is unqualified: `None => ...`, `Some(v) => ...`.
- Generic functions declare type params as leading args: `fn name(T: type, x: T) -> R`,
  called as `name(u16, x)` or inferred. Methods on generic types: `fn Vec(T: type).push(self: ^Vec(T), x: T)`.
- Borrows: `&x` shared (`ref`), `^x` exclusive (`mut`). Type sugar: `ref(a, T)`, `mut(a, T)`, `^[]T` for slice_mut.

## Built-in name collisions (E600-slice)
- `box` and `try_box` are BUILT-IN functions (prelude/builtins.craft: `pub fn box(T: type, value: T) -> own(T)`).
  Do NOT name a method/function `box` — `Grid.box` failed to lower with a generic
  `E600-slice: cannot lower <file>` (no specific reason). Renaming to `Grid.border` fixed it.
  If you hit a bare "cannot lower" with no reason, suspect a built-in name collision first.
- `craft check` does NOT catch lowering gaps; only `craft build` does. Always `build`, not just `check`.

## Build-cache quirk (found in P3.2)
The Craft build cache is content-hash based but did NOT pick up a
private->pub visibility change on its own; a `rm -rf build` (of the stale
artifact) was needed. If a task flips visibility or an include graph and
builds behave stale, clear the cache before trusting results.

## PTY-based tests (required for terminal interaction)

- Terminal-interaction verification (host, input pipeline, demo apps, anything
  that reads keystrokes or renders frames) MUST use pty-based tests:
  `examples/tui/tests/pty_harness.py` (`run_pty`, `strip_ansi`) spawns the
  binary on a pseudo-terminal, sends keys, and asserts on escape-stripped
  output. Reference shape: `examples/tui/tests/test_demo_pty.py`.
- Headless pipe runs (`printf 'q' | demo`) exercise only the non-tty fallback
  path; they are a supplement, never a substitute.
- New tasks/demos touching terminal I/O must ship a pty test. Existing demos
  get upgraded at the next phase-boundary demo task.
- Pure byte-level modules (decoders, sanitizers) may keep in-memory feeds as
  unit tests, but where a real fd path exists they need at least one pty-driven
  end-to-end check.

## Bounded execution (mandatory)

- Every bash command an agent runs MUST carry a finite timeout (tool
  `timeout` parameter, or `timeout N ...` / `timeout -k` wrappers).
- Every test invoked (craft build/run/test, pty tests, harness scripts) MUST
  be run under a timeout so a hang, deadlock, or infinite loop cannot block
  progress. Prefer `timeout 120 <cmd>` for builds and `timeout 110 <pty test>`
  for pty tests (they legitimately take up to ~110s); raise the cap only with
  justification.
- A command that exceeds its cap is treated as a FAILURE of the step, not as
  "still running": retry once with a larger cap if justified, otherwise report
  the hang with the last output.
Rationale: unbounded commands have repeatedly stalled validation loops and
pty runs deadlock when the app never exits.
