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

## Registry and binary artifact

This repository is also a static Craft registry:

```toml
[dependencies]
ansi = { version = "0.1.0", registry = "github:damaru/packages.craft@master" }
```

Published artifacts are stored under `blobs/sha256/`, indexed in `index/ansi.toml`,
with build-key metadata, `attestations/`, and a hash-chained `transparency.log`.
The ANSI package is published as both source and binary artifact (`--binary`).
- [`tui`](tui/) — modal editor toolkit: terminal grid/encoder host, engine (raster/widgets/view), kit components, and the tui library consumed by examples
