# Craft Packages

Reusable Craft packages.

## Packages

- [`ansi`](ansi/) — ANSI/VT terminal control sequences, styling helpers, cursor control, and escape-sequence stripping.

Each package contains a `craft.toml` manifest and can be consumed as a path or Git dependency:

```toml
[dependencies]
ansi = { git = "https://github.com/damaru/packages.craft", branch = "master", path = "ansi" }
```

or locally:

```toml
ansi = { path = "../packages.craft/ansi" }
```
