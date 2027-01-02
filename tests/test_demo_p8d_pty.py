"""Pty-driven test for examples/tui/demo.craft (P8.D view-builder demo).

The demo's UI is now declared through the phase-8 View builder (src/view.craft
+ src/leaves.craft) instead of a hand-built Decl tree. This test drives the
rebuilt demo on a pty and checks that the view-declared tree still renders and
behaves:

  1. `+`/`+`/`q`        -> the count reaches 2 and the app exits cleanly; the
                           title, hints and button labels are on screen.
  2. Enter              -> presses the focused control (`plus`), count 1.
  3. Tab + Enter        -> focus moves to `minus`; pressing it at count 0
                           clamps, count stays 0.
  4. up/up/down/`+`/`-` -> arrows and +/- still move the count (final 1).
  5. Shift-Tab + Enter  -> focus wraps to `quit`; pressing it opens the P13.1
                           confirm dialog; OK (Tab + Enter) exits with the count
                           untouched.

Asserts on the escape-stripped rendering and the exit status. Reference shape:
build -> run_pty -> strip_ansi -> assert (see test_demo_pty.py).
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pty_harness import run_pty, strip_ansi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P
BIN = '/tmp/demo_p8d_pty_test'

UP = b'\x1b[A'      # CSI A  -> increment
DOWN = b'\x1b[B'    # CSI B  -> decrement
TAB = b'\t'
SHIFT_TAB = b'\x1b[Z'
ENTER = b'\r'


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


def run(keys):
    out, status = run_pty([BIN], keys=keys, rows=24, cols=80)
    assert status == 0, f'demo exited {status}'
    return strip_ansi(out)


def main():
    build()

    # 1. Plain + keys render the full card and exit cleanly.
    text = run([b'+', b'+', b'q'])
    assert last_count(text) == 2, f'expected final count 2; rendered:\n{text!r}'
    assert 'Craft TUI Counter' in text, f'title missing:\n{text!r}'
    assert 'plus' in text and 'minus' in text and 'quit' in text, \
        f'control labels missing:\n{text!r}'
    assert 'ctrl-p' in text and 'palette' in text, \
        f'kit-chrome hint row missing:\n{text!r}'

    # 2. Enter presses the focused control (plus starts focused) -> count 1.
    text = run([ENTER, b'q'])
    assert last_count(text) == 1, f'expected count 1 after Enter; rendered:\n{text!r}'

    # 3. Tab moves focus to minus; pressing it at count 0 clamps at 0.
    text = run([TAB, ENTER, b'q'])
    assert last_count(text) == 0, f'expected clamped count 0; rendered:\n{text!r}'

    # 4. Arrow/+/- keys still drive the count: up up down + - -> 1.
    keys = [UP, UP, DOWN, b'+', b'-', b'q']
    text = run(keys)
    assert last_count(text) == 1, f'expected final count 1; rendered:\n{text!r}'

    # 5. Shift-Tab wraps focus back to quit; Enter opens the P13.1 confirm
    #    dialog; Tab moves onto OK and Enter accepts -> clean exit, count 0.
    text = run([SHIFT_TAB, ENTER, TAB, ENTER])
    assert last_count(text) == 0, f'quit control should not change the count; rendered:\n{text!r}'
    assert 'Quit the demo?' in text, f'confirm dialog did not open:\n{text!r}'

    print('PTY P8D TEST PASS')


if __name__ == '__main__':
    main()