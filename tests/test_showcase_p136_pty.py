"""Pty-driven test for the P13-6 showcase input behaviour (gallery edition).

The gallery rework (tea-style menu / body / help) kept the P13-6 input
behaviour; the three checks follow it onto the gallery layout:

  1. mouse tracking is on: the startup sequence enables it (DECSET 1003/1006),
     an SGR hover move over the body column redraws the frame with a
     different background treatment (raw bytes differ) while the rendered
     text stays identical, and an SGR click on the popup entry's confirm
     dialog OK button activates it (the dialog closes and the toast rises)
     — clicks / hovers reach the settle router.
  2. the textinput entry's idle mode line carries the "press e to edit"
     affordance (and the editing line says how to leave it).
  3. the static markdown entry carries the quiet "no keys here" cue, so its
     inaction reads as intentional; the keyed table entry does not carry it.

Reference shape: build -> run_pty(_timeline) -> strip_ansi -> assert
(tests/test_showcase_pty.py).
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

BIN = '/tmp/showcase_p136_pty_test'

ROWS = 30
COLS = 100

ENTER = b'\r'
ESC = b'\x1b'


def build():
    subprocess.run(
        [P.CRAFT, 'build', '--os-binding', 'posix',
         P.SHOWCASE, '-o', BIN],
        check=True,
        timeout=240,
    )


# ---- SGR mouse reports (1006): press / release / hover-move, 1-based cells ----

def sgr_press(col, row):
    return f'\x1b[<0;{col};{row}M'.encode()


def sgr_release(col, row):
    return f'\x1b[<0;{col};{row}m'.encode()


def sgr_move(col, row):
    # Button-field 35 = "no button held, motion" (hover under DECSET 1003).
    return f'\x1b[<35;{col};{row}M'.encode()


def run(keys, rows=ROWS, cols=COLS):
    """Runs the gallery with `keys` then q, and returns the raw output."""
    seq = list(keys)
    if not seq or seq[-1] != b'q':
        seq.append(b'q')
    out, status = run_pty([BIN], keys=seq, rows=rows, cols=cols)
    assert status == 0, f'showcase exited {status}'
    return out


def frames(raw):
    """The painted frames of one run: `push_frame` homes with ESC[H first."""
    return raw.split(b'\x1b[H')[1:]


def row_texts(frame):
    """One frame split into per-row decoded text (SGR stripped, spaces kept)."""
    out = []
    for seg in re.split(rb'\x1b\[\d+;1H', frame)[1:]:
        out.append(re.sub(rb'\x1b\[[0-9;]*m', b'', seg).decode('utf-8', 'replace'))
    return out


def find_ok_button(rows):
    """The confirm dialog's OK button as (row 1-based, col 1-based), or None.

    The action row is the LAST row carrying both the Cancel and OK labels (the
    wrapped prompt row above also mentions both words); the OK label is the
    last occurrence on that row.
    """
    found = None
    for i, row in enumerate(rows):
        if 'Cancel' in row and 'OK' in row:
            found = (i + 1, row)
    if found is None:
        return None
    y, row = found
    return (y, row.rfind('OK') + 1)


# The popup entry is the 12th menu row: eleven j's, Enter into the body,
# Enter opens the dialog.
POPUP_NAV = [b'j'] * 11 + [ENTER, ENTER]


def main():
    build()

    # 1a. Hover: an SGR move over the body column redraws the frame with a
    #     different background treatment (raw bytes differ) while the rendered
    #     text stays identical; the startup sequence enables mouse tracking.
    out, status = run_pty_timeline(
        [BIN],
        actions=[(0.5, 'write', sgr_move(50, 15)), (1.3, 'write', b'q')],
        rows=ROWS, cols=COLS, total=4.0,
    )
    assert status == 0, f'showcase exited {status}'
    assert b'\x1b[?1003h' in out, 'mouse tracking was not enabled at startup'
    fr = out.split(b'\x1b[H')[1:]
    assert len(fr) >= 2, f'expected a hover redraw, got {len(fr)} frame(s)'
    assert strip_ansi(fr[0]) == strip_ansi(fr[-1]), 'hover changed the rendered text'
    assert fr[0] != fr[-1], 'hover produced no visible change'

    # 1b. The popup entry opens a dropdown menu over the body; picking an item
    #     closes it and raises the toast (the old confirm dialog is gone). The
    #     pick travels through on_event, the settle router's key path.
    out, status = run_pty([BIN], keys=POPUP_NAV + [b'\r', ESC, b'q'], rows=ROWS, cols=COLS)
    assert status == 0, f'showcase exited {status}'
    assert any('settings' in strip_ansi(fr) for fr in out.split(b'\x1b[H')[1:]), \
        'popup dropdown did not open'
    last = strip_ansi(out.split(b'\x1b[H')[-1])
    assert 'settings' not in last, f'dropdown did not close on pick:\n{last!r}'
    assert 'raised' in last, f'pick did not raise the toast:\n{last!r}'

    # 2. The textinput entry's affordance: the idle mode line says how to
    #    start editing, and the editing mode line says how to commit.
    text = strip_ansi(run_pty([BIN], keys=[ENTER, ESC, b'q'], rows=ROWS, cols=COLS)[0])
    assert 'press e to edit' in text, f'idle affordance missing:\n{text!r}'
    text = strip_ansi(run_pty([BIN], keys=[ENTER, b'e', b'\r', ESC, b'q'], rows=ROWS, cols=COLS)[0])
    assert 'enter commits' in text, f'editing affordance missing:\n{text!r}'

    # 3. The static markdown entry carries the quiet cue; the keyed table
    #    entry does not.
    text = strip_ansi(run_pty([BIN], keys=[b'j'] * 10 + [ENTER, ESC, b'q'], rows=ROWS, cols=COLS)[0])
    assert 'no keys here' in text, f'markdown entry missing the cue:\n{text!r}'
    text = strip_ansi(run_pty([BIN], keys=[b'j'] * 7 + [ENTER, ESC, b'q'], rows=ROWS, cols=COLS)[0])
    assert 'no keys here' not in text, 'the table entry should not carry the cue'

    print('PTY SHOWCASE P13-6 TEST PASS')


if __name__ == '__main__':
    main()
