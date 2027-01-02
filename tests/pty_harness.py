"""Minimal pty test harness for the Craft TUI port.

Spawns a program on a pseudo-terminal, optionally sends keystrokes, captures
the rendered output. Terminal-interaction tests MUST use this (or extend it)
instead of piping stdin: headless pipe runs only exercise the non-tty path.

Usage:
    from pty_harness import run_pty, strip_ansi
    out, status = run_pty([binary, ...], keys=[b'+', b'q'], rows=24, cols=80)
    text = strip_ansi(out)   # escape-free rendering to assert against
"""
import fcntl
import os
import pty
import re
import select
import signal
import struct
import termios
import time

# CSI/OSC/SGR and other escape sequences a TUI emits.
_ANSI_RE = re.compile(
    rb'\x1b\[[0-9;?]*[ -/]*[@-~]'   # CSI ... final byte
    rb'|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)'  # OSC ... BEL/ST
    rb'|\x1b[()][0-9A-Za-z]'        # charset selection
    rb'|\x1b[=>78M]'               # other single/double-char escapes
)


def strip_ansi(data: bytes) -> str:
    """Return escape-free UTF-8 text (keeps printable rendering)."""
    return _ANSI_RE.sub(b'', data).decode('utf-8', 'replace')


def run_pty(argv, keys=(), rows=24, cols=80, settle=0.4, total=4.0):
    """Run argv on a pty, write each item of keys, return (raw_output, exit_status).

    keys: bytes to write to the master (e.g. [b'+', b'q']).
    settle: seconds to wait after each key for rendering.
    total: overall cap on the run; the child is SIGTERM'd if still alive.
    """
    pid, fd = pty.fork()
    if pid == 0:
        os.environ['TERM'] = 'xterm-256color'
        try:
            os.execvp(argv[0], argv)
        except Exception:
            os._exit(127)
        os._exit(127)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))

    out = b''
    start = time.time()

    def drain(deadline):
        nonlocal out
        while time.time() < deadline:
            r, _, _ = select.select([fd], [], [], 0.05)
            if not r:
                continue
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                return False
            if not chunk:
                return False
            out += chunk
        return True

    drain(start + settle)
    for k in keys:
        try:
            os.write(fd, k)
        except OSError:
            break
        drain(time.time() + settle)
    drain(start + total)

    st = None
    try:
        wpid, st = os.waitpid(pid, os.WNOHANG)
        if wpid == 0:
            os.kill(pid, signal.SIGTERM)
            _, st = os.waitpid(pid, 0)
    except ChildProcessError:
        st = 0
    finally:
        os.close(fd)
    try:
        status = os.waitstatus_to_exitcode(st)
    except Exception:
        status = -1
    return out, status

def run_pty_timeline(argv, actions, rows=24, cols=80, total=10.0):
    """Run argv on a pty with a timed action schedule.

    actions: list of (offset_seconds_from_start, kind, payload):
      (t, "write", payload)       write payload bytes to the master
      (t, "resize", (rows, cols)) TIOCSWINSZ the pty (child gets SIGWINCH)
    Returns (raw_output, exit_status). The child is SIGTERM'd if still
    alive at `total` seconds.
    """
    pid, fd = pty.fork()
    if pid == 0:
        os.environ['TERM'] = 'xterm-256color'
        try:
            os.execvp(argv[0], argv)
        except Exception:
            os._exit(127)
        os._exit(127)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))

    out = b''
    start = time.time()
    schedule = sorted(actions, key=lambda a: a[0])
    idx = 0
    while time.time() < start + total:
        now = time.time()
        while idx < len(schedule) and start + schedule[idx][0] <= now:
            kind = schedule[idx][1]
            payload = schedule[idx][2]
            idx = idx + 1
            try:
                if kind == 'write':
                    os.write(fd, payload)
                elif kind == 'resize':
                    fcntl.ioctl(fd, termios.TIOCSWINSZ,
                                struct.pack('HHHH', payload[0], payload[1], 0, 0))
            except OSError:
                pass
        r, _, _ = select.select([fd], [], [], 0.02)
        if r:
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                chunk = b''
            if not chunk:
                # EOF or error: treat the child as gone and drain once more.
                wpid, st = os.waitpid(pid, os.WNOHANG)
                if wpid == pid:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
                    try:
                        return out, os.waitstatus_to_exitcode(st)
                    except Exception:
                        return out, -1
                continue
            out += chunk
            continue
        wpid, st = os.waitpid(pid, os.WNOHANG)
        if wpid == pid:
            try:
                os.close(fd)
            except OSError:
                pass
            try:
                return out, os.waitstatus_to_exitcode(st)
            except Exception:
                return out, -1
    # Still running at the cap: SIGTERM and report.
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        _, st = os.waitpid(pid, 0)
    except ChildProcessError:
        st = 0
    try:
        os.close(fd)
    except OSError:
        pass
    try:
        return out, os.waitstatus_to_exitcode(st)
    except Exception:
        return out, -1