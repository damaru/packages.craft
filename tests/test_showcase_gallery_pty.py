"""Pty-driven test for the gallery's two bug fixes.

  (a) the textarea: Enter inserts a newline, long lines soft-wrap at the body
      width, and a line-number gutter is rendered beside the text;
  (b) the body pane fills the terminal: at a 30-row pty the scrollable body
      (the viewport entry) paints down to the row just above the status bar,
      with no unpainted rows between the top content and the help bar;
  (c) the menu / viewport behaviour is unchanged (entries listed, j/k scroll).

Reference shape: tests/test_showcase_pty.py / test_showcase_p136_pty.py.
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

BIN = '/tmp/showcase_gallery_pty_test'

ROWS = 30
COLS = 100
MENU_W = 30          # the menu column width; the body starts at this column


def build():
    subprocess.run(
        [P.CRAFT, 'build', '--os-binding', 'posix',
         P.SHOWCASE, '-o', BIN],
        check=True,
        timeout=240,
    )


def row_texts(frame):
    """One frame split into per-terminal-row text (SGR stripped, spaces kept).

    ``push_frame`` homes with ESC[H then emits one ESC[<n>;1H move per row, so
    splitting on the row-move CSI yields the rows in order.
    """
    out = []
    for seg in re.split(rb'\x1b\[\d+;1H', frame)[1:]:
        out.append(re.sub(rb'\x1b\[[0-9;]*m', b'', seg).decode('utf-8', 'replace'))
    return out


def body(row):
    """The body region of a row (everything right of the menu column)."""
    return row[MENU_W:] if len(row) > MENU_W else ''


def frames_with(raw, needle):
    """Frames (row lists) whose concatenated text contains ``needle``."""
    hit = []
    for fr in raw.split(b'\x1b[H')[1:]:
        rows = row_texts(fr)
        if needle.encode() in strip_ansi(fr).encode():
            hit.append(rows)
    return hit


def main():
    build()

    # (c) menu unchanged: the gallery title and the entry list render, and the
    #     help line carries the selected entry's help.
    out, status = run_pty([BIN], keys=[b'q'], rows=ROWS, cols=COLS)
    assert status == 0, f'showcase exited {status}'
    text = strip_ansi(out)
    assert 'gallery' in text, f'menu title missing:\n{text!r}'
    assert 'textarea' in text and 'multi-line input' in text, f'menu entry missing:\n{text!r}'
    assert 'help: e edit' in text, f'help line missing:\n{text!r}'

    # (c) viewport scrolls: j increments the offset footer.
    out, status = run_pty([BIN], keys=[b'j', b'j', b'\r', b'j', b'\x1b', b'q'],
                          rows=ROWS, cols=COLS)
    assert status == 0, f'showcase exited {status}'
    text = strip_ansi(out)
    assert 'offset 1 of' in text, f'viewport did not scroll:\n{text!r}'

    # (b) full-height body: at 30 rows the viewport entry paints its body down
    #     to the last body row (just above the status bar) with no blank rows.
    out, status = run_pty([BIN], keys=[b'j', b'j', b'\r', b'\x1b', b'q'],
                          rows=ROWS, cols=COLS)
    assert status == 0, f'showcase exited {status}'
    vp_frames = frames_with(out, 'the viewport clips this content')
    assert vp_frames, 'viewport frame not found'
    rows = vp_frames[-1]
    # Terminal rows are 1-based; row index 0 == terminal row 1. Status bar is
    # the second-to-last row, help the last. The body must paint from the first
    # content row (index 1) through the last body row (index ROWS-3 == 27).
    last_body = ROWS - 3                      # 27: row just above the status bar
    blank = [i for i in range(1, last_body + 1)
             if i < len(rows) and body(rows[i]).strip() == '']
    assert not blank, f'unpainted body rows {blank}:\n' + '\n'.join(
        f'{i}|{rows[i]}' for i in range(len(rows)))
    # A marker at the last body row: the viewport footer sits there.
    assert 'offset' in body(rows[last_body]), \
        f'no footer at the last body row:\n{rows[last_body]}'

    # (a) textarea: Enter inserts a newline, long lines soft-wrap, and a
    #     line-number gutter is rendered. Type 80 X (wraps), Enter, then ENDMARK.
    keys = ([b'j', b'\r', b'e'] + [b'X'] * 80 + [b'\r']
            + [b'E', b'N', b'D', b'M', b'A', b'R', b'K']
            + [b'\x1b', b'\x1b', b'q'])
    out, status = run_pty([BIN], keys=keys, rows=ROWS, cols=COLS)
    assert status == 0, f'showcase exited {status}'
    # Find a frame showing the typed document (ENDMARK present, still editing).
    doc_frames = [row_texts(fr) for fr in out.split(b'\x1b[H')[1:]
                  if b'ENDMARK' in strip_ansi(fr).encode()]
    assert doc_frames, 'typed document frame not found'
    rows = doc_frames[-1]
    all_body = ''.join(body(r) for r in rows)
    # Every typed X is visible (none clipped away) ...
    assert all_body.count('X') >= 80, f'X clipped: {all_body.count("X")} of 80'
    # ... and the long line soft-wrapped across at least two visual rows.
    x_rows = sum(1 for r in rows if 'X' in body(r))
    assert x_rows >= 2, f'long line did not wrap (X rows={x_rows})'
    # Enter created a second logical line: ENDMARK sits on its own gutter row.
    end_rows = [r for r in rows if 'ENDMARK' in body(r)]
    assert end_rows, 'ENDMARK (post-Enter line) missing'
    assert all('X' not in body(r) for r in end_rows), \
        'ENDMARK shares a row with the wrapped X line (no newline?)'
    # A line-number gutter precedes the text: the ENDMARK row's body starts with
    # a right-aligned number, and at least two gutter-numbered rows exist.
    assert re.match(r'\s*\d', body(end_rows[0])), \
        f'no line-number gutter on ENDMARK row: {body(end_rows[0])!r}'
    gutter_rows = sum(1 for r in rows if re.match(r'\s*\d', body(r)))
    assert gutter_rows >= 2, f'expected a gutter on multiple lines, got {gutter_rows}'

    print('PTY SHOWCASE GALLERY TEST PASS')


if __name__ == '__main__':
    main()