"""Pty-driven end-to-end test for the P12.6 full terminal host.

Builds demos/p12_host.craft (which opens the P12.6 Host: raw mode, alt
screen, capability probes, wake channel), runs it on a pty with a timed
action schedule: a window resize mid-run (TIOCSWINSZ), then 'q'. Asserts
the rendered frames, the synthetic resize report, the clean alt-screen
restore on exit, and exit status 0.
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
    demo_src = os.path.join(P.DEMOS, 'p12_host.craft')
    tests_dir = P.TESTS
    bin_path = '/tmp/p12_host_pty'

    subprocess.run(
        [P.CRAFT, 'build', '--os-binding', 'posix',
         demo_src, '-o', bin_path],
        check=True,
        timeout=120,
    )

    sys.path.insert(0, tests_dir)
    from pty_harness import run_pty_timeline, strip_ansi

    # Timeline: let a few frames render, resize the pty (the host must notice
    # via its TIOCGWINSZ poll and emit its synthetic resize report), then quit.
    actions = [
        (0.6, 'resize', (30, 100)),
        (1.4, 'write', b'q'),
    ]
    out, status = run_pty_timeline([bin_path], actions, rows=24, cols=80, total=8.0)
    text = strip_ansi(out)

    fails = 0

    def check(want, where):
        nonlocal fails
        if want not in where:
            print('MISSING:', repr(want))
            fails += 1

    # Clean alt-screen lifecycle: enter, leave, cursor hidden then shown.
    check(b'\x1b[?1049h', out)   # alt screen entered
    check(b'\x1b[?1049l', out)   # alt screen left on close
    check(b'\x1b[?25l', out)     # cursor hidden at entry
    check(b'\x1b[?25h', out)     # cursor restored on exit
    # Startup capability probes went out (XTVERSION + DA1 sentinel).
    check(b'\x1b[>q', out)
    check(b'\x1b[c', out)
    # Rendered frames and the resize announcement.
    check('P12 HOST UP depth=', text)
    check('P12 HOST frame', text)
    check('RESIZE 100x30', text)
    check('p12_host: done', text)
    if status != 0:
        print('demo exit status:', status)
        fails += 1

    if fails:
        print('OUTPUT (repr head):', repr(out[:400]))
        raise SystemExit(1)
    print('PTY TEST PASS')


if __name__ == '__main__':
    main()