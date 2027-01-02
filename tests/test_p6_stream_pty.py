"""Pty-driven end-to-end test for the P6.2 stream assembler.

Builds demos/p6_stream_reader.craft (which reads stdin through the stream
assembler + escape decoder and prints one line per reassembled event), runs it
on a pty, and sends fragmented escape bytes to the master side: a byte-at-a-time
CSI key and a bracketed paste whose opener/payload/closer are split across
writes. Asserts the reassembled events appear in the captured output.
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
    craft = P.CRAFT
    reader_src = os.path.join(P.DEMOS, 'p6_stream_reader.craft')
    tests_dir = P.TESTS
    bin_path = '/tmp/p6_stream_reader_pty'

    subprocess.run(
        [P.CRAFT, 'build', '--os-binding', 'posix',
         reader_src, '-o', bin_path],
        check=True,
    )

    sys.path.insert(0, tests_dir)
    from pty_harness import run_pty

    # Byte-at-a-time CSI up-arrow, then a bracketed paste split across writes,
    # then 'q' to quit.
    keys = [b'\x1b', b'[', b'A', b'\x1b[20', b'0~hi', b'\x1b[201~', b'q']
    out, status = run_pty([bin_path], keys=keys, rows=24, cols=80)
    text = out.decode('utf-8', 'replace')
    assert status == 0, f'reader exited {status}'
    # Reassembled byte-at-a-time CSI must appear as a single up-arrow key.
    assert 'KEY:Key(57352,0,1,57352,-)' in text, \
        f'up-arrow not reassembled; output:\n{out!r}'
    # Reassembled split bracketed paste must appear with its payload.
    assert 'PASTE:hi' in text, \
        f'paste not reassembled; output:\n{out!r}'
    print('PTY TEST PASS')


if __name__ == '__main__':
    main()