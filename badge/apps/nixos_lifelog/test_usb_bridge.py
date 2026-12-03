import io
import json
import unittest
from unittest.mock import patch

import usb_bridge


class Poller:
    def __init__(self, stream):
        self.stream = stream

    def poll(self, timeout):
        return [] if self.stream.tell() == len(self.stream.getvalue()) else [(1, 1)]


class BadgeStdout:
    def __init__(self):
        self.output = ""

    def write(self, text):
        self.output += text


class UsbProtocolTests(unittest.TestCase):
    def test_request_and_matching_response(self):
        outgoing = io.StringIO()
        incoming = io.StringIO('other log line\nLIFELOG/1 {"id": 4, "ok": true}\n'
                               'LIFELOG/1 {"id": 5, "ok": true, "status": 404}\n')
        bridge = usb_bridge.Bridge.__new__(usb_bridge.Bridge)
        bridge.poller = Poller(incoming)
        bridge.buffer = ""
        bridge.sequence = 4
        bridge.pending = None
        with patch.object(usb_bridge.sys, "stdout", outgoing), \
             patch.object(usb_bridge.sys, "stdin", incoming):
            bridge.send("check")
            sent = json.loads(outgoing.getvalue()[len(usb_bridge.PREFIX):])
            self.assertEqual(sent, {"id": 5, "action": "check"})
            self.assertEqual(bridge.receive()["status"], 404)
            self.assertIsNone(bridge.pending)

    def test_request_does_not_require_stdout_flush(self):
        outgoing = BadgeStdout()
        bridge = usb_bridge.Bridge.__new__(usb_bridge.Bridge)
        bridge.sequence = 4
        bridge.pending = None
        with patch.object(usb_bridge.sys, "stdout", outgoing):
            bridge.send("check")
        self.assertEqual(json.loads(outgoing.output[len(usb_bridge.PREFIX):]),
                         {"id": 5, "action": "check"})

    def test_failed_response_is_not_success(self):
        incoming = io.StringIO('LIFELOG/1 {"id": 5, "ok": false}\n')
        bridge = usb_bridge.Bridge.__new__(usb_bridge.Bridge)
        bridge.poller = Poller(incoming)
        bridge.buffer = ""
        bridge.pending = 5
        with patch.object(usb_bridge.sys, "stdin", incoming):
            with self.assertRaises(ValueError):
                bridge.receive()


if __name__ == "__main__":
    unittest.main()
