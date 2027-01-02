"""Pty-driven test for examples/tui/demo.craft on the P10 widget stack.

The demo keeps the P9 runtime/settle update cycle and adds the three phase-10
widgets, all driven through real keystrokes on a pty:

  1. the P10.1 input box — `e` enters the field's edit mode, typed characters go
     through `TextInputState.handle_key` and Enter commits the edit;
  2. the P10.2 command palette — Ctrl+P opens it, the query filters the command
     list and Enter runs the selected command ("Reset count" here);
  3. the P10.3 virtual list — every count change pushes one row, and PageUp
     scrolls the Fenwick-backed window back over the older rows.

Every scenario also asserts a clean exit (status 0), so the alternate-screen
handling and the run loop are covered too.

Reference shape: build -> run_pty -> strip_ansi -> assert (test_demo_pty.py).
"""
import os
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pty_harness import run_pty, strip_ansi

BIN = '/tmp/demo_p10d_pty_test'

CTRL_P = b'\x10'      # C0 0x10 -> the decoder reports 'p' with MOD_CTRL
ENTER = b'\r'          # CR -> KEY_ENTER (commits the edit / runs the command)
DOWN = b'\x1b[B'    # CSI B -> palette selection down
PGUP = b'\x1b[5~'     # CSI 5~ -> scroll the virtual list back a viewport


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


def last_frame(text):
    """The last rendered frame: everything after the final card border."""
    parts = text.split('\u256d\u2500\u2500\u2500\u2500')
    return parts[-1] if len(parts) > 1 else text


def run(keys):
    out, status = run_pty([BIN], keys=keys, rows=24, cols=80)
    assert status == 0, f'demo exited {status}'
    return strip_ansi(out)


def main():
    build()

    # 0. The counter still works on its own and the app exits cleanly.
    text = run([b'+', b'+', b'q'])
    assert last_count(text) == 2, f'expected final count 2; rendered:\n{text!r}'
    assert 'Craft TUI Counter' in text, f'title missing:\n{text!r}'

    # 1. The P10.1 input box: `e` enters edit mode, the characters land in the
    #    document and Enter commits it (logged as a note).
    text = run([b'e', b'h', b'i', ENTER, b'q'])
    assert 'hi' in text, f'typed text did not reach the field:\n{text!r}'
    assert 'note: field committed' in text, \
        f'Enter did not commit the edit:\n{text!r}'

    # 2. The P10.2 palette: Ctrl+P opens it, the query filters the command list
    #    down to "Reset count" and Enter runs it (the count is already 3).
    text = run([b'+', b'+', b'+', CTRL_P, b'r', b'e', b's', b'e', b't', b'\r', b'q'])
    # Per-cell diff contract (P12.D): unchanged cells are never re-emitted, so
    # the title's first cell ('C', shared with "Craft TUI Counter") stays on
    # screen unemitted. Assert the markers the diff actually writes: the
    # re-emitted title run (cells 1..14) and the palette's own hint line.
    assert 'ommand palette' in text, f'palette title run missing:\n{text!r}'
    assert 'up/down: pick  enter: run  esc: close' in text, f'palette did not open:\n{text!r}'
    assert 'ran: Reset count' in text, f'reset command did not run:\n{text!r}'
    assert last_count(text) == 0, f'count was not reset; rendered:\n{text!r}'
    # The palette closed again, so the counter body is back.
    assert 'Count:' in text, f'palette did not close:\n{text!r}'

    # 2b. Arrow navigation: with an empty query the list keeps declaration
    #     order, so two Downs select "Decrement count" and that takes the count
    #     from 1 back to 0.
    text = run([b'+', CTRL_P, DOWN, DOWN, ENTER, b'q'])
    assert last_count(text) == 0, f'palette selection did not run; rendered:\n{text!r}'
    assert 'ran: Decrement count' in text, f'decrement did not run:\n{text!r}'

    #    PageUp scrolls the Fenwick window back over the older rows. The window
    #    is pinned to the tail while it is at the bottom, so the eight rows show
    #    4..8; scrolling one viewport up shows 1..5 instead.
    tail = last_frame(run([b'+'] * 8 + [b'q']))
    assert 'count -> 8' in tail, f'tail window missing the newest row:\n{tail!r}'
    assert 'from #3' in tail, f'tail window is not pinned to the bottom:\n{tail!r}'
    assert 'count -> 3' not in tail, \
        f'a 5-row tail window should not show row 3 of 8:\n{tail!r}'

    scrolled = last_frame(run([b'+'] * 8 + [PGUP, b'q']))
    assert 'count -> 1' in scrolled, \
        f'PageUp did not scroll back to the oldest row:\n{scrolled!r}'
    assert 'count -> 6' not in scrolled, \
        f'PageUp left a newer row on screen:\n{scrolled!r}'

    print('PTY P10D TEST PASS')


if __name__ == '__main__':
    main()