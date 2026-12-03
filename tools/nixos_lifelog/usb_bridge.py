"""Laptop side of NixOS Lifelog "USB-C publish". Needs only python3 and git (SSH).

Rewritten 2026-12-02 from the badge half (badge/apps/nixos_lifelog/usb_bridge.py
and the sync_* modes in __init__.py); the original laptop script was never committed.

Protocol: lines prefixed "LIFELOG/1 " + JSON over the badge's USB serial port.
  badge -> laptop  {"id": N, "action": "check"}
  laptop -> badge  {"id": N, "ok": true, "status": 404, "metadata": null}
  badge -> laptop  {"id": N, "action": "publish", "state": {...}, "sha": str|null, "confirmed": true}
  laptop -> badge  {"id": N, "ok": true, "commit": "<commit sha>"}
Errors reply {"id": N, "ok": false, "error": "..."}.

Each publish adds a new file, published/batches/batch-<UTC time>.json (the
same naming the badge uses over Wi-Fi), and never overwrites one. The site
build merges every batch, so GitHub keeps the full history while the badge
only holds recent encounters.

Publishing commits as your git identity and pushes with your SSH remote, from a
temporary worktree, so your working tree is never touched. Nothing is pushed
unless the badge sends a publish request, which it only does after the person
holds Confirm on the badge. Every published tag becomes public.

Run from the repo root (close mpremote first; one program owns the port):
  python3 tools/nixos_lifelog/usb_bridge.py [--port /dev/ttyACM0]
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "badge", "apps", "nixos_lifelog"))
import lifelog  # noqa: E402  (same validation the badge uses)

PREFIX = "LIFELOG/1 "
MAX_REPLY = 4096
BATCH_DIR = "published/batches"  # additive: GitHub keeps every batch
REMOTE = "origin"
BRANCH = "main"
MESSAGE = "Publish approved badge encounters"  # matches github_publish.py


class BridgeError(Exception):
    pass


def git(args, run=subprocess.run, cwd=REPO_ROOT, check=True):
    result = run(["git"] + args, cwd=cwd, capture_output=True, text=True, timeout=120)
    if check and result.returncode != 0:
        raise BridgeError("git %s failed: %s" % (args[0], (result.stderr or result.stdout).strip()[:160]))
    return result


def batch_name(now=None):
    """Same naming as the badge (github_transport.batch_path): one new file per publish."""
    t = time.gmtime() if now is None else now
    return "batch-%04d%02d%02dT%02d%02d%02dZ.json" % tuple(t[:6])


def check(run=subprocess.run):
    """Every publish creates a new batch file, so there is never an existing one."""
    git(["fetch", "--quiet", REMOTE, BRANCH], run=run)
    return {"status": 404, "metadata": None}


def publish(message, run=subprocess.run):
    if message.get("confirmed") is not True:
        raise BridgeError("Publish was not confirmed on the badge")
    state = message.get("state")
    lifelog.validate(state)
    if not state["generations"]:
        raise BridgeError("No encounters to publish")
    target_path = "%s/%s" % (BATCH_DIR, batch_name())
    git(["fetch", "--quiet", REMOTE, BRANCH], run=run)
    if git(["cat-file", "-e", "%s/%s:%s" % (REMOTE, BRANCH, target_path)], run=run, check=False).returncode == 0:
        raise BridgeError("Batch already exists; retry")
    worktree = tempfile.mkdtemp(prefix="lifelog-publish-")
    try:
        git(["worktree", "add", "--detach", worktree, "%s/%s" % (REMOTE, BRANCH)], run=run)
        target = os.path.join(worktree, target_path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w") as handle:
            handle.write(json.dumps(state))
        git(["add", target_path], run=run, cwd=worktree)
        git(["commit", "--quiet", "-m", MESSAGE], run=run, cwd=worktree)
        commit = git(["rev-parse", "HEAD"], run=run, cwd=worktree).stdout.strip()
        git(["push", "--quiet", REMOTE, "HEAD:refs/heads/%s" % BRANCH], run=run, cwd=worktree)
        return {"commit": commit}
    finally:
        git(["worktree", "remove", "--force", worktree], run=run, check=False)


def handle_line(line, run=subprocess.run, log=print):
    """Return the reply line for one badge line, or None if it isn't a request."""
    line = line.strip()
    if not line.startswith(PREFIX):
        return None
    try:
        message = json.loads(line[len(PREFIX):])
    except ValueError:
        return None
    if not isinstance(message, dict) or "id" not in message or "action" not in message:
        return None
    reply = {"id": message["id"]}
    try:
        if message["action"] == "check":
            log("badge: check")
            reply.update(check(run=run))
            log("  -> status %s" % reply["status"])
        elif message["action"] == "publish":
            count = len((message.get("state") or {}).get("generations") or [])
            log("badge: publish %d encounters (confirmed on badge)" % count)
            reply.update(publish(message, run=run))
            log("  -> pushed commit %s" % reply["commit"])
        else:
            raise BridgeError("Unknown action")
        reply["ok"] = True
    except (BridgeError, ValueError, KeyError, TypeError) as exc:
        log("  -> error: %s" % exc)
        reply = {"id": message["id"], "ok": False, "error": str(exc)[:200]}
    text = PREFIX + json.dumps(reply, separators=(",", ":"))
    if len(text) > MAX_REPLY:
        text = PREFIX + json.dumps({"id": message["id"], "ok": False, "error": "Reply too large"})
    return text + "\n"


def open_port(path):
    import termios
    import tty
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY)
    tty.setraw(fd)
    attrs = termios.tcgetattr(fd)
    attrs[3] &= ~termios.ECHO
    termios.tcsetattr(fd, termios.TCSANOW, attrs)
    return fd


BADGE_GLOB = "/dev/serial/by-id/usb-Pimoroni_GitHub_Badger_2350*"


def find_port():
    import glob
    matches = sorted(glob.glob(BADGE_GLOB))
    if not matches:
        raise SystemExit("No badge found (%s). Plug it in, or pass --port." % BADGE_GLOB)
    return matches[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--port", default="auto", help="serial device, or 'auto' to find the badge")
    args = parser.parse_args()
    import select
    port = find_port() if args.port == "auto" else args.port
    fd = open_port(port)
    args.port = port
    print("Bridge ready on %s. On the badge choose USB-C publish. Ctrl-C to stop." % args.port, flush=True)
    buffer = b""
    try:
        while True:
            ready, _, _ = select.select([fd], [], [], 0.5)
            if not ready:
                continue
            chunk = os.read(fd, 4096)
            if not chunk:
                continue
            buffer += chunk
            while b"\n" in buffer:
                raw, buffer = buffer.split(b"\n", 1)
                reply = handle_line(raw.decode("utf-8", "replace"), log=lambda m: print(m, flush=True))
                if reply:
                    os.write(fd, reply.encode())
            if len(buffer) > 65536:
                buffer = b""
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
