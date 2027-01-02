"""Pty-driven test for examples/tui/demo.craft (P6.D input pipeline).

Builds the demo, runs it on a pty, and drives the counter through the P6 input
pipeline: raw bytes are fed to the stream assembler + escape decoder, so the
keys are sent as their real terminal encodings (arrow keys as CSI sequences,
plain chars as-is). Two scenarios:

  1. plain `+`/`+`/`q`         -> the count reaches 2 and the app exits cleanly.
  2. up/up/down/`+`/`-`/`q`    -> arrows and +/- move the count (final 1).

Asserts on the escape-stripped rendering and the exit status. This is the
reference shape for pty-based tests: build -> run_pty -> strip_ansi -> assert.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pty_harness import run_pty, strip_ansi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P
BIN = '/tmp/demo_pty_test'

UP = b'\x1b[A'    # CSI A  -> increment
DOWN = b'\x1b[B'  # CSI B  -> decrement


def build():
    subprocess.run(
        [P.CRAFT, 'build', '--os-binding', 'posix',
         P.DEMO, '-o', BIN],
        check=True,
    )


def last_count(text):
    """The count shown in the final rendered frame (the last 'Count: N')."""
    hits = re.findall(r'Count:\s*(\d+)', text)
    assert hits, f'no Count readout rendered:\n{text!r}'
    return int(hits[-1])


def main():
    build()

    # Scenario 1: plain + keys, then quit. Count should reach 2.
    out, status = run_pty([BIN], keys=[b'+', b'+', b'q'], rows=24, cols=80)
    text = strip_ansi(out)
    assert status == 0, f'demo exited {status}'
    assert last_count(text) == 2, f'expected final count 2; rendered:\n{text!r}'

    # Scenario 2: arrows and +/- through the escape decoder, then quit.
    #   start 0 -> up(1) -> up(2) -> down(1) -> +(2) -> -(1) -> q
    keys = [UP, UP, DOWN, b'+', b'-', b'q']
    out, status = run_pty([BIN], keys=keys, rows=24, cols=80)
    text = strip_ansi(out)
    assert status == 0, f'demo exited {status}'
    assert last_count(text) == 1, f'expected final count 1; rendered:\n{text!r}'

    print('PTY TEST PASS')


if __name__ == '__main__':
    main()