"""Pty-driven test for examples/tui/demo.craft on the full P12 terminal stack.

The demo keeps the P9 runtime/settle update cycle and the P10 widgets; since
P12.D its frame path runs on the full P12 stack, all driven through real
keystrokes on a pty:

  * the P12.6 host owns the session — raw mode, alternate screen, focus /
    bracketed-paste modes, capability probes, TIOCGWINSZ resize polling and
    the wake channel — and `Host.close` restores everything on exit;
  * frames go through the P12.3/P12.7 per-cell diff encoder: mid-run frames
    carry only the changed cells, so the card title is emitted once at
    startup and once by the exit repaint, and a multi-key run costs far less
    than one full frame per key;
  * a pty resize is answered by the host's synthetic size report with a
    re-fit and a full repaint.

Assertions: the host's entry modes are on the wire and cleanly restored, the
counter / input box / palette / vlist still behave, the diff encoding is real
(title emitted exactly twice, byte budget), and the resize repaint happens.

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
from pty_harness import run_pty, run_pty_timeline, strip_ansi

BIN = '/tmp/demo_p12d_pty_test'

CTRL_P = b'\x10'      # C0 0x10 -> the decoder reports 'p' with MOD_CTRL
ENTER = b'\r'          # CR -> KEY_ENTER (commits the edit / runs the command)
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

    # 0. The counter still works, the app exits cleanly, and the full host's
    #    session is on the wire: alt screen, hidden cursor, focus + bracketed
    #    paste, the diff encoder's DEC 2026 sync bracket — and the clean
    #    restore (cursor shown, alt screen left) on exit.
    out, status = run_pty([BIN], keys=[b'+', b'+', b'q'], rows=24, cols=80)
    assert status == 0, f'demo exited {status}'
    text = strip_ansi(out)
    assert last_count(text) == 2, f'expected final count 2; rendered:\n{text!r}'
    assert 'Craft TUI Counter' in text, f'title missing:\n{text!r}'
    assert b'\x1b[?1049h' in out, 'alt screen never entered'
    assert b'\x1b[?25l' in out, 'cursor never hidden'
    assert b'\x1b[?1004h' in out, 'focus reporting never enabled'
    assert b'\x1b[?2004h' in out, 'bracketed paste never enabled'
    assert b'\x1b[?2026h' in out, 'diff encoder sync bracket missing'
    assert b'\x1b[?25h' in out, 'cursor never restored on exit'
    assert b'\x1b[?1049l' in out, 'alt screen never left on exit'

    # 1. Diff encoding is real: a single-key run costs two full frames
    #    (startup + the exit repaint); a five-key run must not re-emit the
    #    title mid-run (diff frames carry only changed cells) and must cost
    #    far less than two full frames per key.
    one, s1 = run_pty([BIN], keys=[b'q'], rows=24, cols=80)
    assert s1 == 0
    assert one.count(b'Craft TUI Counter') == 2, (
        f'expected startup+exit title, saw {one.count(b"Craft TUI Counter")}')
    many, s2 = run_pty([BIN], keys=[b'+'] * 5 + [b'q'])
    assert s2 == 0
    assert many.count(b'Craft TUI Counter') == 2, (
        f'title re-emitted mid-run (not a diff frame): '
        f'{many.count(b"Craft TUI Counter")}x')
    assert len(many) < 2 * len(one), (
        f'frames look like full repaints: single={len(one)} many={len(many)}')

    # 2. The P10.1 input box: `e` enters edit mode, the characters land in
    #    the document and Enter commits the edit (logged as a note).
    text = run([b'e', b'h', b'i', b'\r', b'q'])
    assert 'note: field committed' in text, \
        f'Enter did not commit the edit:\n{text!r}'

    # 3. The palette: Ctrl+P opens it (its hint line is the diff-safe
    #    marker), the query filters the command list and Enter runs it (the
    #    count is already 3, so "Reset count" takes it to 0).
    text = run([b'+', b'+', b'+', b'\x10', b'r', b'e', b's', b'e', b't',
                b'\r', b'q'])
    assert 'up/down: pick  enter: run  esc: close' in text, \
        f'palette did not open:\n{text!r}'
    assert 'ran: Reset count' in text, f'reset command did not run:\n{text!r}'
    assert last_count(text) == 0, f'count was not reset; rendered:\n{text!r}'
    assert 'Count:' in text, f'palette did not close:\n{text!r}'

    # 2b. Arrow navigation: with an empty query the list keeps declaration
    #     order, so two Downs select "Decrement count" and that takes the
    #     count from 1 back to 0.
    text = run([b'+', b'\x10', b'\x1b[B', b'\x1b[B', b'\r', b'q'])
    assert last_count(text) == 0, f'palette selection did not run; rendered:\n{text!r}'
    assert 'ran: Decrement count' in text, f'decrement did not run:\n{text!r}'

    # 4. The virtual list: the tail window pins to the newest rows, and
    #    PageUp scrolls the Fenwick window back over the older rows.
    tail = last_frame(run([b'+'] * 8 + [b'q']))
    assert 'count -> 8' in tail, f'tail window missing the newest row:\n{tail!r}'
    assert 'from #3' in tail, f'tail window is not pinned to the bottom:\n{tail!r}'

    scrolled = last_frame(run([b'+'] * 8 + [PGUP, b'q']))
    assert 'count -> 1' in scrolled, \
        f'PageUp did not scroll back to the oldest row:\n{scrolled!r}'
    assert 'count -> 6' not in scrolled, \
        f'PageUp left a newer row on screen:\n{scrolled!r}'

    # 5. A pty resize is answered with a repaint (the title is emitted a
    #    third time: startup + post-resize repaint + exit repaint) and the
    #    app still exits cleanly.
    out, status = run_pty_timeline(
        [BIN],
        [(0.6, 'resize', (30, 100)), (1.8, 'write', b'q')],
        rows=24, cols=80, total=6.0,
    )
    assert status == 0, f'demo exited {status} after resize'
    text = strip_ansi(out)
    assert text.count('Craft TUI Counter') >= 3, \
        f'no post-resize repaint found:\n{text!r}'
    assert 'Count:' in text, f'no frame rendered after resize:\n{text!r}'

    print('PTY P12D TEST PASS')


if __name__ == '__main__':
    main()
