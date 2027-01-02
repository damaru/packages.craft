"""Pty-driven parity test: the four tea-showcase gaps the gallery closed.

  (a) a full-width rule row sits under the title bar;
  (b) the menu shows every entry on a tall terminal (more than the old fixed 10);
  (c) the popup entry opens a dropdown menu over the body and esc closes it;
  (d) the spinner glyph advances on its own (no key input) between two reads.

Reference shape: tests/test_showcase_gallery_pty.py / test_showcase_p136_pty.py.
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

BIN = '/tmp/showcase_parity_pty_test'

MENU_W = 30          # the menu column width; the body starts at this column
RULE = '\u2500'      # box-drawing light horizontal (the rule glyph)


def build():
    subprocess.run(
        [P.CRAFT, 'build', '--os-binding', 'posix',
         P.SHOWCASE, '-o', BIN],
        check=True,
        timeout=240,
    )


def row_texts(frame):
    """One frame split into per-terminal-row text (SGR stripped, spaces kept)."""
    out = []
    for seg in re.split(rb'\x1b\[\d+;1H', frame)[1:]:
        out.append(re.sub(rb'\x1b\[[0-9;]*m', b'', seg).decode('utf-8', 'replace'))
    return out


def is_rule_row(row, cols):
    """True when the row is essentially a full-width run of the rule glyph."""
    body = row.rstrip()
    if not body:
        return False
    return body.count(RULE) >= cols - 2


def main():
    build()
    BIN = '/tmp/showcase_parity_pty_test'

    # (a) + (b): a tall terminal shows the title rule and every menu entry.
    from pty_harness import run_pty
    out, status = run_pty([BIN], keys=[b'q'], rows=45, cols=80)
    assert status == 0, f'showcase exited {status}'
    rows = row_texts(out.split(b'\x1b[H')[1])
    # (a) a full-width rule row near the top, under the title bar.
    assert any(is_rule_row(r, 80) for r in rows[:5]), \
        'no full-width rule row under the title bar:\n' + '\n'.join(rows[:5])
    # (b) every entry is listed (the old fixed window showed only 10). The last
    #     four entries live past the menu column; confirm they are all present.
    menu_text = '\n'.join(r[:MENU_W] for r in rows)
    for name in ('markdown', 'popup', 'key', 'help'):
        assert name in menu_text, f'entry {name!r} not listed in the menu:\n{menu_text}'
    # ... and more than ten entries are visible at once (count the marked rows).
    listed = sum(1 for r in rows[:MENU_W * 0 + len(rows)]
                 if any(n in r[:MENU_W] for n in
                        ('textinput', 'textarea', 'viewport', 'spinner', 'paginator',
                         'progress', 'list', 'table', 'tree', 'filepicker',
                         'markdown', 'popup', 'key', 'help')))
    assert listed > 10, f'expected more than 10 entries, saw {listed}'

    # (c) the popup entry opens a dropdown over the body; esc closes it.
    out, status = run_pty([BIN], keys=[b'j'] * 11 + [b'\r', b'\r', b'\x1b', b'\x1b', b'q'],
                          rows=30, cols=90)
    assert status == 0, f'showcase exited {status}'
    frames = out.split(b'\x1b[H')[1:]
    open_frames = [f for f in frames if b'settings' in strip_ansi(f).encode()
                   and b'keybinds' in strip_ansi(f).encode()]
    assert open_frames, 'popup dropdown never opened (no menu items rendered)'
    # the dropdown renders inside the body region (right of the menu column)
    body_row = None
    for r in row_texts(open_frames[-1]):
        if 'settings' in r and len(r) > MENU_W and 'settings' in r[MENU_W:]:
            body_row = r
            break
    assert body_row is not None, 'dropdown items not rendered in the body region'
    # after esc the items are gone (closed)
    last = strip_ansi(frames[-1])
    assert 'settings' not in last and 'keybinds' not in last, \
        f'dropdown did not close on esc:\n{last!r}'

    # (d) the spinner advances on its own: two reads ~150ms+ apart, no input.
    from pty_harness import run_pty_timeline
    out, status = run_pty_timeline(
        [BIN],
        actions=[(0.0, 'write', b'jjj'), (0.05, 'write', b'\r'),
                 (0.9, 'write', b'\x1b'), (1.0, 'write', b'q')],
        rows=30, cols=90, total=1.6,
    )
    assert status == 0, f'showcase exited {status}'
    glyphs = []
    for fr in out.split(b'\x1b[H')[1:]:
        text = strip_ansi(fr)
        m = re.search(r'([\u2800-\u28ff])\s+working', text)
        if m:
            glyphs.append(m.group(1))
    assert len(glyphs) >= 2, f'not enough spinner frames sampled: {glyphs}'
    assert len(set(glyphs)) >= 2, \
        f'spinner glyph did not advance with no input: {glyphs}'

    print('PTY SHOWCASE PARITY TEST PASS')


if __name__ == '__main__':
    main()
