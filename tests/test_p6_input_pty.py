"""Pty-driven end-to-end test for the P6.3 input Event/Key model.

Builds demos/p6_input_reader.craft (which reads stdin through the P6.2 stream
assembler + P6.1 escape decoder + P6.3 reply decoder and prints one line per
decoded event), runs it on a pty, and sends real key/mouse/paste/reply bytes
to the master side: arrows, SGR mouse press/release, a bracketed paste, a DA1
answer, a DSR/CPR report, the Kitty flags reply, OSC 10/11/4 colour replies,
XTGETTCAP and XTVERSION. Asserts the decoded events appear in the captured
output.
"""
import os
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P
import subprocess
import sys


def _find_root():
    # Directory of this file if available, else the cwd; then walk up to the
    # repo root, marked by compiler/build/craft.
    try:
        here = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        here = os.getcwd()
    d = here
    for _ in range(8):
        if os.path.exists(os.path.join(d, 'compiler', 'build', 'craft')):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return os.getcwd()


def main():
    root = _find_root()
    reader_src = os.path.join(P.DEMOS, 'p6_input_reader.craft')
    tests_dir = P.TESTS
    bin_path = '/tmp/p6_input_reader_pty'

    subprocess.run(
        [P.CRAFT, 'build', '--os-binding', 'posix',
         reader_src, '-o', bin_path],
        check=True,
    )

    sys.path.insert(0, tests_dir)
    from pty_harness import run_pty

    # Real-world byte soup: arrow keys with modifiers, an SGR click, a
    # bracketed paste, DA1, a DSR/CPR report, the Kitty flags reply, and the
    # capability replies (OSC 10/11/4, XTGETTCAP, XTVERSION), then 'q'.
    keys = [
        b'\x1b[A',                          # up arrow
        b'\x1b[1;5C',                      # ctrl+right
        b'\x1b[<0;10;5M',                  # SGR press at cell (9,4)
        b'\x1b[200~hey\x1b[201~',          # bracketed paste
        b'\x1b[?62;1;2c',                  # DA1
        b'\x1b[12;34R',                    # DSR/CPR report
        b'\x1b[?21u',                      # Kitty flags reply
        b'\x1b]10;rgb:ff/ff/ff\x07',       # OSC 10 foreground
        b'\x1b]11;rgb:c8/c8/c8\x07',       # OSC 11 background (light)
        b'\x1b]4;17;rgb:ff/80/00\x1b\\',   # OSC 4 palette (ST-terminated)
        b'\x1bP1+r524742=382f382f38\x1b\\',  # XTGETTCAP RGB
        b'\x1bP>|kitty(0.35)\x1b\\',       # XTVERSION
        b'q',                              # quit
    ]
    out, status = run_pty([bin_path], keys=keys, rows=24, cols=80, settle=0.3, total=8.0)
    text = out.decode('utf-8', 'replace')

    expects = [
        'EV:Key(57352,0,1,57352,-)',                    # up arrow
        'EV:Mouse(0,0,9,4,0,128,128)',                 # SGR press
        'PASTE:hey',                                   # bracketed paste
        'EV:DeviceAttrs',                              # DA1
        'EV:Unknown(0,8)#cpr',                         # DSR/CPR flagged
        'EV:KittyFlags(21)',                           # Kitty flags reply
        'EV:Foreground(16777215)',                     # OSC 10 white
        'EV:Background(1,13158600)',                   # OSC 11 light grey
        'EV:Palette(17,16744448)',                     # OSC 4 slot 17
        'EV:Truecolor',                                # XTGETTCAP
        'EV:TermVersion(kitty,0,35,0)',                # XTVERSION
    ]
    fails = 0
    for want in expects:
        if want not in text:
            print('MISSING:', want)
            fails += 1
    if status != 0:
        print('reader exit status:', status)
        fails += 1
    if fails:
        print('OUTPUT:\n' + text)
        sys.exit(1)
    print('PTY TEST PASS')


if __name__ == '__main__':
    main()