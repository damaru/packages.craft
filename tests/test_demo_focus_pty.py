"""Pty-driven test for examples/tui/demo.craft (P7.D focus navigation).

Builds the demo, runs it on a pty and drives the focusable control set:
tab / shift-tab move focus, Enter and Space press the focused control, the
arrow keys and +/- still adjust the count, and `q` quits.

The demo paints each frame with absolute cursor moves (`ESC [ H`, then
`ESC [<row>;1H` per row) and one SGR run per style change, so the raw output
is replayed into a cell grid here: every cell keeps its characters and the
bold / underline attributes the engine's button rasterizer applies to the
focused control. That makes the focus indicator itself assertable, not just
the count.

Scenarios (focus starts on the first control, `plus`):
  1. Enter             -> presses `plus`, count 1.
  2. up/up/tab/Enter   -> count 2, focus on `minus`, Enter presses it -> 1.
  3. tab x3            -> focus cycles back around to `plus`.
  4. shift-tab/Enter   -> focus wraps back to `quit`; pressing it opens the
                           P13.1 confirm dialog, and OK (tab + Enter) exits cleanly.
  5. shift-tab/tab/space -> focus back on `plus`, Space presses it.
  6. q                 -> plain quit, count untouched.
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

TAB = b'\t'
SHIFT_TAB = b'\x1b[Z'
ENTER = b'\r'
SPACE = b' '
UP = b'\x1b[A'
DOWN = b'\x1b[B'

PLUS = 'plus'
MINUS = 'minus'
QUIT = 'quit'
LABELS = (PLUS, MINUS, QUIT)

_CSI = re.compile(rb'\x1b\[([0-9;:?]*)([@-~])')


def _sgr(attrs, params):
    """Fold one SGR parameter list into an attribute set (bold/underline)."""
    if params == '' or params == '?':
        return attrs
    toks = params.split(';')
    out = set()
    i = 0
    while i < len(toks):
        tok = toks[i]
        # Extended-colour forms swallow their following parameters.
        if tok in ('38', '48', '58'):
            if i + 1 < len(toks) and toks[i + 1] == '5':
                i += 3
                continue
            if i + 1 < len(toks) and toks[i + 1] == '2':
                i += 5
                continue
            i += 1
            continue
        if tok == '0':
            out = set()
        elif tok == '1':
            out.add('b')
        elif tok == '4':
            out.add('u')
        i += 1
    return out


def screen(data):
    """Replay the demo's absolute-cursor frames into a cell grid.

    Returns {row: [(char, attrs), ...]} with attrs a set of 'b'/'u'/'r'.
    Later frames overwrite earlier cells, so the result is the last frame.
    """
    rows = {}
    r = 0
    c = 0
    attrs = frozenset()
    pos = 0

    def emit(chunk, r, c, attrs):
        for ch in chunk.decode('utf-8', 'replace'):
            row = rows.setdefault(r, [])
            while len(row) <= c:
                row.append((' ', frozenset()))
            row[c] = (ch, attrs)
            c += 1
        return c

    pos = 0
    for m in _CSI.finditer(data):
        c = emit(data[pos:m.start()], r, c, attrs)
        params, fin = m.group(1).decode('utf-8', 'replace'), m.group(2)
        if fin == b'H':
            parts = params.split(';') if params else []
            r = (int(parts[0]) - 1) if parts and parts[0] else 0
            c = (int(parts[1]) - 1) if len(parts) > 1 and parts[1] else 0
            attrs = frozenset()
        elif fin == b'm':
            attrs = _sgr(attrs, params)
        pos = m.end()
    emit(data[pos:], r, c, attrs)
    return rows


def row_text(rows, r):
    return ''.join(ch for ch, _ in rows.get(r, []))


def find(rows, label):
    """First (row, col) where `label` occurs, or None."""
    for r in sorted(rows):
        text = row_text(rows, r)
        c = text.find(label)
        if c >= 0:
            return (r, c)
    return None


def focused_labels(rows):
    """The control labels whose cells carry the engine's focused treatment
    (bold + underline, which paint_button applies for FOCUS_ACTIVE)."""
    hits = []
    for label in LABELS:
        at = find(rows, label)
        if at is None:
            continue
        r, c = at
        cells = [attrs for _, attrs in rows[r][c:c + len(label)]]
        if all(('b' in a and 'u' in a) for a in cells):
            hits.append(label)
    return hits


def last_count(text):
    hits = re.findall(r'Count:\s*(\d+)', text)
    assert hits, f'no Count readout rendered:\n{text!r}'
    return int(hits[-1])


def build():
    subprocess.run(
        [P.CRAFT, 'build', '--os-binding', 'posix',
         P.DEMO, '-o', BIN],
        check=True,
    )


def run(keys):
    out, status = run_pty([BIN], keys=keys, rows=24, cols=80)
    assert status == 0, f'demo exited {status}'
    return strip_ansi(out), screen(out)


def main():
    build()

    QUIT_KEY = b'q'


    # 1. Focus starts on the first control (plus); Enter presses it.
    text, grid = run([ENTER, QUIT_KEY])
    assert last_count(text) == 1, f'expected count 1; rendered:\n{text!r}'
    assert focused_labels(grid) == [PLUS], f'expected focus on plus; got {focused_labels(grid)}'

    # 2. Tab moves focus to minus; Enter presses that instead (2 up, minus -> 1).
    text, grid = run([UP, UP, TAB, ENTER, QUIT_KEY])
    assert last_count(text) == 1, f'expected count 1 (2 up, minus press); rendered:\n{text!r}'
    assert focused_labels(grid) == [MINUS], f'expected focus on minus; got {focused_labels(grid)}'

    # 3. Three tabs cycle back around to plus.
    text, grid = run([TAB, TAB, TAB, QUIT_KEY])
    assert focused_labels(grid) == [PLUS], f'expected focus to wrap to plus; got {focused_labels(grid)}'

    # 3. Shift-tab wraps focus backwards onto quit; Enter now opens the P13.1
    #    confirm dialog (the quit control asks first), Tab moves onto OK and
    #    Enter accepts it -> clean exit, count untouched.
    text, grid = run([SHIFT_TAB, ENTER, TAB, ENTER])
    assert last_count(text) == 0, f'quit control should not change the count; rendered:\n{text!r}'
    assert 'Quit the demo?' in text, f'confirm dialog did not open:\n{text!r}'

    # 4. Shift-tab then tab returns to plus; Space presses it.
    text, grid = run([SHIFT_TAB, TAB, SPACE, QUIT_KEY])
    assert last_count(text) == 1, f'expected count 1 after space; rendered:\n{text!r}'
    assert focused_labels(grid) == [PLUS], f'expected focus on plus; got {focused_labels(grid)}'

    # 5. Plain q still quits, with the count untouched.
    text, grid = run([QUIT_KEY])
    assert last_count(text) == 0, f'unexpected count; rendered:\n{text!r}'
    assert focused_labels(grid) == [PLUS], f'expected focus on plus; got {focused_labels(grid)}'

    print('PTY FOCUS TEST PASS')


if __name__ == '__main__':
    main()