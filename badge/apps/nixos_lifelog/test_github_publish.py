import base64
import json
import unittest

import github_publish
import lifelog


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.state = lifelog.initial_state()
        lifelog.add_generation(self.state, "MET", "AB", "0123456789abcdef")

    def test_prepared_snapshot_is_unchanged_and_uses_remote_sha(self):
        sha = "a" * 40
        self.state["generations"][0]["private_extra"] = "not for publishing"
        prepared = github_publish.prepare(self.state, 200, {"type": "file", "sha": sha})
        lifelog.add_generation(self.state, "SES", "NIX", "fedcba9876543210")
        calls = []

        def request(method, token, body):
            calls.append((method, token, body))
            return 200, {"commit": {"sha": "commit"}}

        github_publish.publish(prepared, "token", request)
        body = calls[0][2]
        self.assertEqual(body["sha"], sha)
        published = json.loads(base64.b64decode(body["content"]))
        self.assertEqual(len(published["generations"]), 1)
        self.assertNotIn("private_extra", published["generations"][0])

    def test_creation_has_no_sha_and_invalid_existing_file_fails(self):
        prepared = github_publish.prepare(self.state, 404, {})
        self.assertIsNone(prepared["sha"])
        for metadata in ({"type": "dir", "sha": "a" * 40}, {"type": "file", "sha": "bad"}):
            with self.assertRaises(ValueError):
                github_publish.prepare(self.state, 200, metadata)

    def test_batch_path_is_passed_through(self):
        prepared = github_publish.prepare(self.state, 404, {})
        prepared["path"] = "/batch/path"
        calls = []
        def request(method, token, body, path):
            calls.append(path)
            return 201, {"commit": {"sha": "c"}}
        github_publish.publish(prepared, "token", request)
        self.assertEqual(calls, ["/batch/path"])
    def test_empty_state_and_unconfirmed_update_fail(self):
        with self.assertRaises(ValueError):
            github_publish.prepare(lifelog.initial_state(), 404, {})
        prepared = github_publish.prepare(self.state, 404, {})
        with self.assertRaises(ValueError):
            github_publish.publish(prepared, "token", lambda *args: (201, {}))


if __name__ == "__main__":
    unittest.main()
