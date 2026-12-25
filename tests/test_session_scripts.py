import os
import pty
import re
import select
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN_GREETER = ROOT / "src" / "session" / "run-greeter"
GREETER_SESSION = ROOT / "src" / "session" / "greeter-session"
SESSION_WRAP = ROOT / "src" / "session" / "session-wrap"

HIDE_VT = b"\x1b[?25l\x1b[?1c\x1b[2J\x1b[H"
RESTORE_VT = b"\x1b[?0c\x1b[?25h"


def read_all_pty(master_fd, proc, timeout=5.0):
    chunks = []
    deadline = time.monotonic() + timeout
    while True:
        remaining = max(0.0, deadline - time.monotonic())
        ready, _, _ = select.select([master_fd], [], [], min(0.05, remaining))
        if ready:
            try:
                data = os.read(master_fd, 4096)
                if data:
                    chunks.append(data)
                    continue
            except OSError:
                break
        if proc.poll() is not None:
            while True:
                r, _, _ = select.select([master_fd], [], [], 0.02)
                if not r:
                    break
                try:
                    data = os.read(master_fd, 4096)
                    if not data:
                        break
                    chunks.append(data)
                except OSError:
                    break
            break
        if time.monotonic() >= deadline:
            proc.kill()
            break
    proc.wait(timeout=2)
    return b"".join(chunks)


class RunGreeterTests(unittest.TestCase):
    def test_stops_compositor_while_greeter_holds_curtain(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            status = root / "status"
            events = root / "events"
            ready = root / "wf-ready"
            fake_wf = root / "fake-wf"
            fake_wf.write_text(
                "#!/usr/bin/env bash\n"
                f"trap 'echo wf_term >> {events}; exit 0' TERM\n"
                f": > {ready}\n"
                "while :; do sleep 0.05 & wait $!; done\n"
            )
            fake_wf.chmod(0o755)
            fake_qs = root / "fake-qs"
            fake_qs.write_text(
                "#!/usr/bin/env bash\n"
                f"echo qs_launches >> {events}\n"
                f"echo launched > {status}\n"
                "sleep 0.4\n"
                f"echo qs_exited >> {events}\n"
            )
            fake_qs.chmod(0o755)

            wf = subprocess.Popen([str(fake_wf)])
            try:
                for _ in range(100):
                    if ready.exists():
                        break
                    time.sleep(0.01)
                comm = Path(f"/proc/{wf.pid}/comm").read_text().strip()
                env = {
                    **os.environ,
                    "MAVERNIX_GREETER_DATADIR": str(root),
                    "MAVERNIX_GREETER_STATUS": str(status),
                    "MAVERNIX_GREETER_WAYFIRE_PID": str(wf.pid),
                    "MAVERNIX_GREETER_COMPOSITOR_COMM": comm,
                    "MAVERNIX_GREETER_QS": str(fake_qs),
                }
                res = subprocess.run([str(RUN_GREETER)], env=env, capture_output=True, text=True, timeout=5)
                self.assertEqual(res.returncode, 0, res.stderr)
                wf.wait(timeout=3)
                lines = events.read_text().splitlines()
                self.assertIn("wf_term", lines)
                self.assertLess(lines.index("qs_launches"), lines.index("wf_term"))
                if "qs_exited" in lines:
                    self.assertLess(lines.index("wf_term"), lines.index("qs_exited"))
            finally:
                if wf.poll() is None:
                    wf.kill()
                    wf.wait()


class VtCursorTests(unittest.TestCase):
    def test_session_wrap_hides_vt_cursor_on_tty(self):
        master, slave = pty.openpty()
        try:
            proc = subprocess.Popen(
                [str(SESSION_WRAP), "/usr/bin/true"],
                stdin=slave,
                stdout=slave,
                stderr=slave,
                env={"PATH": "/usr/bin:/bin", "XDG_SESSION_DESKTOP": "test"},
                close_fds=True,
            )
            os.close(slave)
            slave = -1
            output = read_all_pty(master, proc)
            self.assertEqual(proc.returncode, 0)
            self.assertIn(HIDE_VT, output)
        finally:
            if slave >= 0:
                os.close(slave)
            os.close(master)

    def test_greeter_session_hides_and_restores_vt_cursor_on_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fallback = root / "fallback"
            fallback.write_text("#!/usr/bin/env bash\necho fallback_ran\n")
            fallback.chmod(0o755)
            master, slave = pty.openpty()
            try:
                proc = subprocess.Popen(
                    [str(GREETER_SESSION)],
                    stdin=slave,
                    stdout=slave,
                    stderr=slave,
                    env={
                        "PATH": "/usr/bin:/bin",
                        "MAVERNIX_GREETER_FALLBACK": str(fallback),
                    },
                    close_fds=True,
                )
                os.close(slave)
                slave = -1
                output = read_all_pty(master, proc)
                self.assertEqual(proc.returncode, 0)
                self.assertIn(RESTORE_VT, output)
                self.assertIn(b"fallback_ran", output)
                self.assertLess(output.index(RESTORE_VT), output.index(b"fallback_ran"))
            finally:
                if slave >= 0:
                    os.close(slave)
                os.close(master)


class GreeterSessionTests(unittest.TestCase):
    def start(self, compositor_script, **extra):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        (root / "rt").mkdir(mode=0o700)
        (root / "lib").mkdir()
        (root / "state" / "greeter").mkdir(parents=True)
        compositor, helper = root / "compositor", root / "lib" / "helper"
        compositor.write_text(f"#!/usr/bin/env bash\n{compositor_script}")
        helper.write_text("#!/usr/bin/env bash\n")
        for script in (compositor, helper):
            script.chmod(0o755)
        env = {"PATH": "/usr/bin:/bin", "XDG_RUNTIME_DIR": str(root / "rt"), "SEEN": str(root / "seen"),
               "MAVERNIX_GREETER_LIBDIR": str(root / "lib"), "MAVERNIX_GREETER_DATADIR": str(ROOT / "data"),
               "MAVERNIX_GREETER_STATEDIR": str(root / "state"), "MAVERNIX_GREETER_COMPOSITOR": str(compositor),
               "MAVERNIX_GREETER_COMPOSITOR_TRIES": "1", "MAVERNIX_GREETER_FALLBACK": "/usr/bin/false", **extra}
        proc = subprocess.Popen([str(GREETER_SESSION)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(proc.kill)
        return proc, root / "seen"

    def test_qt_leaves_the_desktop_portal_alone(self):
        for given in ({}, {"QT_NO_XDG_DESKTOP_PORTAL": "0"}):
            proc, seen = self.start('env -0 > "$SEEN"\necho launched > "$MAVERNIX_GREETER_STATUS"\nsleep 0.2\n', **given)
            _, err = proc.communicate(timeout=20)
            self.assertEqual(proc.returncode, 0, err)
            env = dict(entry.split("=", 1) for entry in seen.read_text().split("\0") if entry)
            self.assertIn("MAVERNIX_GREETER_WAYFIRE_PID", env)
            self.assertEqual(env.get("QT_NO_XDG_DESKTOP_PORTAL"), "1", given)

    def test_a_compositor_gets_its_whole_wait_at_any_point_of_a_second(self):
        runs = []
        for quarter in range(4):
            time.sleep((quarter / 4 - time.time()) % 1)
            runs.append(self.start("exec sleep 30\n", MAVERNIX_GREETER_SHOW_WAIT="1")[0])
        waited = []
        for proc in runs:
            _, err = proc.communicate(timeout=20)
            self.assertIn("compositor_try=1 result=not_shown", err)
            waited.append(int(re.search(r"compositor_exit=\d+ status=none ms=(\d+)", err)[1]))
        self.assertGreaterEqual(min(waited), 950, waited)


if __name__ == "__main__":
    unittest.main()
