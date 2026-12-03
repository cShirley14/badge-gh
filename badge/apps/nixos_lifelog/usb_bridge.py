"""Line protocol for the optional laptop USB bridge."""

import json
import random
import select
import sys

PREFIX = "LIFELOG/1 "
MAX_LINE = 4096


class Bridge:
    def __init__(self):
        self.poller = select.poll()
        self.poller.register(sys.stdin, select.POLLIN)
        self.buffer = ""
        self.sequence = random.getrandbits(30)
        self.pending = None

    def send(self, action, **data):
        if self.pending is not None:
            raise ValueError("USB request already pending")
        self.sequence += 1
        self.pending = self.sequence
        message = {"id": self.pending, "action": action}
        message.update(data)
        sys.stdout.write(PREFIX + json.dumps(message) + "\n")

    def receive(self):
        for _ in range(512):
            if not self.poller.poll(0):
                return None
            char = sys.stdin.read(1)
            if not char:
                return None
            if char == "\n":
                line, self.buffer = self.buffer, ""
                if not line.startswith(PREFIX):
                    continue
                try:
                    reply = json.loads(line[len(PREFIX):])
                except ValueError:
                    raise ValueError("Invalid USB bridge reply")
                if not isinstance(reply, dict) or reply.get("id") != self.pending:
                    continue
                self.pending = None
                if reply.get("ok") is not True:
                    raise ValueError("USB bridge request failed")
                return reply
            self.buffer += char
            if len(self.buffer) > MAX_LINE:
                self.buffer = ""
                raise ValueError("USB bridge reply too large")
        return None

    def close(self):
        self.poller.unregister(sys.stdin)
