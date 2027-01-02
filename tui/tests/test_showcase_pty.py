"""Pty-driven test for the gallery showcase (tea-style menu / body / help).

Drives the widget gallery on a pseudo-terminal: the menu renders the entry
list + help line, j/k-style navigation + Enter open entries, and three
widgets are exercised end to end (the table's sort + jump, the filterable
list, the text field's edit-commit), plus the tree's expand and the
markdown entry's render. Every scenario ends back at the menu, where `q`
quits cleanly — the harness appends Esc + q, so a scenario that leaves a
modal open would hang and fail (that is the point of asserting the exit
status each time). Reference shape: tests/test_demo_p9d_pty.py.
"""
import os
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pty_harness import run_pty, strip_ansi

BIN = '/tmp/showcase_pty_test'

RIGHT = b'\x1b[C'     # CSI C -> tree expand
ENTER = b'\r'
ESC = b'\x1b'
QUIT = b'q'


def build():
    subprocess.run(
        [P.CRAFT, 'build', '--os-binding', 'posix',
         P.SHOWCASE, '-o', BIN],
        check=True,
        timeout=240,
    )


def run(keys, rows=30, cols=100):
    """Runs the gallery with `keys`, then Esc (back to the menu) + q.

    Returns (stripped text, raw bytes). A scenario that leaves a modal open
    would never reach the menu and would fail the exit-status assert.
    """
    seq = list(keys) + [b'\x1b', b'q']
    out, status = run_pty([BIN], keys=seq, rows=rows, cols=cols)
    assert status == 0, f'showcase exited {status}'
    return strip_ansi(out), out


def main():
    build()

    # 1. The gallery frame: the menu lists entries (name + short desc), the
    #    help line carries the selected entry's help, and the body shows the
    #    first entry (textinput) in its idle mode.
    text, _ = run([])
    assert 'textinput' in text and 'single-line input' in text, f'menu entry missing:\n{text!r}'
    assert 'help: e edit' in text, f'help line missing:\n{text!r}'
    assert 'press e to edit' in text, f'textinput idle mode missing:\n{text!r}'

    # 2. The table entry: seven j's reach it, Enter opens it, `s` sorts the
    #    name column (the header grows an arrow) and `G` jumps to the last
    #    row — which also proves the viewport scrolled.
    text, raw = run([b'j'] * 7 + [b'\r', b's', b'G'])
    assert 'name' in text and 'score' in text, f'table header missing:\n{text!r}'
    assert 'lima' in text, f'G did not reach the last row:\n{text!r}'
    assert '\u2193' in text or '\u2191' in text, f'sort arrow missing:\n{text!r}'
    frames = raw.count(b'\x1b[H')
    assert frames >= 4, f'expected a frame per key, saw {frames}\n'

    # 3. The list entry: six j's reach it, typing filters. "golf" matches the
    #    three golf items (the footer counts them).
    text, _ = run([b'j'] * 6 + [b'\r', b'g', b'o', b'l', b'f'])
    assert 'golf 6' in text, f'filter did not narrow the list:\n{text!r}'
    assert 'matches 3' in text, f'filter footer wrong:\n{text!r}'

    # 4. The text field: Enter opens it, `e` starts the edit mode, the keys
    #    land in the field, Enter commits and the panel echoes the text.
    text, _ = run([b'\r', b'e', b'h', b'i', b'\r'])
    assert 'committed text: hi' in text, f'field edit not committed:\n{text!r}'

    # 5. The tree: eight j's reach it, Enter opens it, Right expands the root
    #    (the first child row appears).
    text, _ = run([b'j'] * 8 + [b'\r', RIGHT])
    assert 'components' in text, f'tree root missing:\n{text!r}'
    assert 'inputs' in text, f'tree did not expand:\n{text!r}'

    # 6. Markdown: ten j's reach it, Enter opens it, the sample document
    #    renders and the static-entry cue is there.
    text, _ = run([b'j'] * 10 + [b'\r'])
    assert 'craft.markdown' in text, f'markdown heading missing:\n{text!r}'
    assert 'no keys here' in text, f'static-entry cue missing:\n{text!r}'

    # 7. `q` quits cleanly from the menu.
    text, _ = run([b'q'])
    assert 'gallery' in text, f'menu title missing:\n{text!r}'

    print('PTY SHOWCASE GALLERY TEST PASS')


if __name__ == '__main__':
    main()
