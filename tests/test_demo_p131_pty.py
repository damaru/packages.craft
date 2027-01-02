"""Pty-driven test for examples/tui/demo.craft (P13.1 full-app integration).

P13.1 finished `demo.craft` as a real tui-library app: the quit flows now route
through the phase-11 kit confirm dialog (`src/kit/dialog.craft`) instead of
ending the run outright, and the card's hint line is the kit chrome's
`chrome.key_hints` row (`src/kit/chrome.craft`).

This test drives the confirm dialog through a pty and asserts:

  * opening it from the palette ("Quit") renders its title + prompt, and
    Escape cancels it — the app keeps running and the counter still moves;
  * accepting it (Tab to OK, then Enter) dispatches `DemoMsg.ConfirmYes`
    through the runtime and the app exits cleanly (status 0);
  * the quit *button* (Shift-Tab wraps focus onto it) opens the same dialog,
    and both Escape (cancel) and OK (accept) behave;
  * the kit-chrome hint line (`tab` / `ctrl-p` / `q`) is on screen;
  * the headless (non-tty) pipe path still exits 0 — the dialog never breaks
    the fallback.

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

BIN = '/tmp/demo_p131_pty_test'

CTRL_P = b'\x10'      # C0 0x10 -> the decoder reports 'p' with MOD_CTRL
ENTER = b'\r'          # CR -> KEY_ENTER
TAB = b'\t'
ESC = b'\x1b'
SHIFT_TAB = b'\x1b[Z'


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

    # 0. The kit-chrome hint line is on screen (tab / ctrl-p / q) and the
    #    counter still works end to end.
    out, status = run_pty([BIN], keys=[b'+', b'q'], rows=24, cols=80)
    assert status == 0, f'demo exited {status}'
    text = strip_ansi(out)
    assert 'tab' in text and 'ctrl-p' in text and 'q' in text, \
        f'kit-chrome hint line missing:\n{text!r}'

    # 2. Palette -> "Quit" opens the confirm dialog. Escape cancels it: the
    #    app stays up (a later '+' still moves the count) and quits on 'q'.
    text = run([CTRL_P, b'q', b'\r', b'\x1b', b'+', b'q'])
    assert 'Quit the demo?' in text, f'confirm dialog did not open:\n{text!r}'
    assert 'Leaving restores' in text, f'dialog prompt missing:\n{text!r}'
    assert 'Count:' in text, f'dialog did not close back to the card:\n{text!r}'
    hits = re.findall(r'Count:\s*(\d+)', text)
    assert hits and int(hits[-1]) == 1, \
        f'after cancelling, + should reach 1; got {hits}:\n{text!r}'

    # 3. Palette -> "Quit" -> Tab (to OK) -> Enter accepts: ConfirmYes quits.
    out, status = run_pty([BIN], keys=[CTRL_P, b'q', ENTER, TAB, ENTER],
                          rows=24, cols=80)
    assert status == 0, f'accepting the dialog should exit 0; got {status}'
    assert 'Quit the demo?' in strip_ansi(out), \
        f'dialog never rendered:\n{strip_ansi(out)!r}'

    # 2. The quit *button* also asks first: shift-tab wraps focus to `quit`,
    #    Enter opens the dialog, and OK accepts it (clean exit).
    out, status = run_pty([BIN], keys=[SHIFT_TAB, ENTER, TAB, ENTER],
                          rows=24, cols=80)
    assert status == 0, f'quit-button accept should exit 0; got {status}'
    assert 'Quit the demo?' in strip_ansi(out), \
        f'quit button did not open the dialog:\n{strip_ansi(out)!r}'

    # 3. The quit button's dialog cancels on Escape: the app stays up, then a
    #    plain q quits.
    text = run([SHIFT_TAB, ENTER, b'\x1b', b'q'])
    assert 'Quit the demo?' in text, \
        f'quit button did not open the dialog:\n{text!r}'
    assert 'Count:' in text, f'dialog did not cancel back to the card:\n{text!r}'

    # 4. Headless (non-tty) pipe: the dialog must not break the fallback quit.
    proc = subprocess.run([BIN], input=b'q', capture_output=True, timeout=30)
    assert proc.returncode == 0, f'headless quit exited {proc.returncode}'

    print('PTY P131 TEST PASS')


if __name__ == '__main__':
    main()
