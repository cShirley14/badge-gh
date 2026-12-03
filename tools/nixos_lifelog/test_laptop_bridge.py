import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import usb_bridge  # noqa: E402
import lifelog  # noqa: E402  (made importable by usb_bridge)

BLOB = "b" * 40


class FakeGit:
    """Records git calls; rev-parse of the published file returns `blob`."""

    def __init__(self, blob=BLOB, fail=None):
        self.blob, self.fail, self.calls = blob, fail, []

    def __call__(self, command, cwd=None, **_):
        args = command[1:]
        self.calls.append(args)
        code, out = 0, ""
        if args[0] == self.fail:
            code = 1
        elif args[0] == "rev-parse" and "--verify" in args:
            code, out = (0, self.blob + "\n") if self.blob else (1, "")
        elif args[0] == "rev-parse":
            out = "c" * 40 + "\n"
        elif args[0] == "worktree" and args[1] == "add":
            os.makedirs(args[3], exist_ok=True)
        return type("R", (), {"returncode": code, "stdout": out, "stderr": "boom"})()

    def ran(self, name):
        return any(call[0] == name for call in self.calls)


def state():
    s = lifelog.initial_state()
    lifelog.add_generation(s, "MET", "AB", "0123456789abcdef")
    return s


def send(message, run):
    line = usb_bridge.handle_line("LIFELOG/1 " + json.dumps(message), run=run, log=lambda *_: None)
    assert line.startswith(usb_bridge.PREFIX) and line.endswith("\n")
    return json.loads(line[len(usb_bridge.PREFIX):])


class BridgeTests(unittest.TestCase):
    def test_check_existing_and_missing_file(self):
        self.assertEqual(send({"id": 7, "action": "check"}, FakeGit()),
                         {"id": 7, "ok": True, "status": 200, "metadata": {"type": "file", "sha": BLOB}})
        out = send({"id": 8, "action": "check"}, FakeGit(blob=None))
        self.assertEqual((out["ok"], out["status"], out["metadata"]), (True, 404, None))

    def test_publish_requires_confirmation_and_valid_state(self):
        run = FakeGit()
        msg = {"id": 2, "action": "publish", "state": state(), "sha": BLOB, "confirmed": False}
        self.assertFalse(send(msg, run)["ok"])
        self.assertFalse(send(dict(msg, confirmed=True, state={"version": 2}), run)["ok"])
        self.assertFalse(run.ran("push"))

    def test_publish_refuses_when_remote_changed(self):
        run = FakeGit(blob="d" * 40)
        out = send({"id": 4, "action": "publish", "state": state(), "sha": BLOB, "confirmed": True}, run)
        self.assertFalse(out["ok"])
        self.assertIn("changed", out["error"])
        self.assertFalse(run.ran("push"))

    def test_publish_commits_pushes_and_cleans_up(self):
        run = FakeGit()
        out = send({"id": 3, "action": "publish", "state": state(), "sha": BLOB, "confirmed": True}, run)
        self.assertEqual(out, {"id": 3, "ok": True, "commit": "c" * 40})
        push = next(call for call in run.calls if call[0] == "push")
        self.assertEqual(push[-1], "HEAD:refs/heads/main")
        commit = next(call for call in run.calls if call[0] == "commit")
        self.assertIn(usb_bridge.MESSAGE, commit)
        self.assertEqual(run.calls[-1][:2], ["worktree", "remove"])

    def test_failed_push_reports_error_and_still_cleans_up(self):
        run = FakeGit(fail="push")
        out = send({"id": 5, "action": "publish", "state": state(), "sha": BLOB, "confirmed": True}, run)
        self.assertFalse(out["ok"])
        self.assertEqual(run.calls[-1][:2], ["worktree", "remove"])

    def test_ignores_ordinary_output(self):
        self.assertIsNone(usb_bridge.handle_line("Lifelog state error: x", log=lambda *_: None))
        self.assertIsNone(usb_bridge.handle_line("LIFELOG/1 not json", log=lambda *_: None))


if __name__ == "__main__":
    unittest.main()
