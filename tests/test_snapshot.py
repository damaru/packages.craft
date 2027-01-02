#!/usr/bin/env python3
"""P14.5 — headless snapshot (golden frame) test.

Builds packages.craft/tests/snapshot_harness.craft, runs it twice under a
timeout and compares its stdout against the golden file
packages.craft/tests/goldens/snapshots.txt.

No pty: the harness is pure compute (fixed geometry, fixed `now`, no clock,
no env, no argv), so its stdout must be byte-identical on every run.

One golden file holds every scenario's frames, separated by the harness's own
marker lines:

    === scenario <name> ===
    === frame <n> ===
    <grid rows, trailing spaces trimmed>

Regenerate after an intentional rendering change:

    UPDATE_GOLDENS=1 python3 packages.craft/tests/test_snapshot.py
"""

from __future__ import annotations

import difflib
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1] / "safec"
CRAFT = REPO / "compiler" / "build" / "craft"
HARNESS = HERE / "snapshot_harness.craft"
GOLDEN = HERE / "goldens" / "snapshots.txt"

BUILD_TIMEOUT = 180
RUN_TIMEOUT = 30


def fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    sys.exit(1)


def build(out_path: pathlib.Path) -> None:
    if not CRAFT.exists():
        fail(f"compiler not built: {CRAFT}")
    proc = subprocess.run(
        [
            str(CRAFT), "build", "--os-binding", "posix",
            str(HARNESS), "-o", str(out_path),
        ],
        capture_output=True, text=True, timeout=BUILD_TIMEOUT,
    )
    if proc.returncode != 0:
        fail(
            "harness build failed\n"
            f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )


def run(binary: pathlib.Path) -> str:
    proc = subprocess.run(
        [str(binary)], capture_output=True, text=True, timeout=RUN_TIMEOUT,
    )
    if proc.returncode != 0:
        fail(f"harness exited {proc.returncode}\nstderr:\n{proc.stderr}")
    return proc.stdout


def frames(text: str) -> dict[str, str]:
    """Split the dump into `scenario/frame` -> body, for the state checks."""
    out: dict[str, str] = {}
    scenario = ""
    key = ""
    for line in text.splitlines():
        if line.startswith("=== scenario "):
            scenario = line[len("=== scenario "):-4]  # strip the trailing " ==="
            continue
        if line.startswith("=== frame "):
            key = f"{scenario}/{line[len('=== frame '):-4]}"
            out[key] = ""
            continue
        if key:
            out[key] += line + "\n"
    return out


def check_states(text: str) -> None:
    """The input scenario must actually change what the grid renders."""
    got = frames(text)
    expected = [
        "static/1",
        "after_input/1",
        "after_input/2",
    ]
    for key in expected:
        if key not in got:
            fail(f"missing frame {key!r}; got {sorted(got)}")
    before = got["after_input/1"]
    after = got["after_input/2"]
    if before == after:
        fail("after_input frame 2 equals frame 1: the input event changed nothing")
    if "STATE: ZERO" not in before:
        fail("after_input frame 1 does not render the initial state")
    if "STATE: ZERO" in after:
        fail("after_input frame 2 still renders the initial state")


def main() -> int:
    update = os.environ.get("UPDATE_GOLDENS") == "1"
    with tempfile.TemporaryDirectory() as tmp:
        binary = pathlib.Path(tmp) / "snapshot_harness"
        build(binary)
        first = run(binary)
        second = run(binary)
    if first != second:
        fail("harness output is not deterministic between two runs")
    check_states(first)

    if update:
        GOLDEN.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN.write_text(first, encoding="utf-8")
        print(f"goldens written: {GOLDEN.relative_to(REPO)}")
        return 0

    if not GOLDEN.exists():
        fail(
            f"golden missing: {GOLDEN.relative_to(REPO)}\n"
            "run: UPDATE_GOLDENS=1 python3 packages.craft/tests/test_snapshot.py"
        )
    want = GOLDEN.read_text(encoding="utf-8")
    if want != first:
        diff = "\n".join(
            difflib.unified_diff(
                want.splitlines(), first.splitlines(),
                fromfile=f"golden/{GOLDEN.name}", tofile="harness", lineterm="",
            )
        )
        print("FAIL: harness output differs from the golden\n" + diff)
        return 1

    print(f"PASS: snapshot matches {GOLDEN.relative_to(REPO)} "
          f"({len(first.splitlines())} lines, 3 frames)")
    return 0


if __name__ == "__main__":
    sys.exit(main())