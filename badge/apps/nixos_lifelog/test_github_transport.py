import io
import unittest
from unittest.mock import patch

import github_transport


class GitHubTransportTests(unittest.TestCase):
    def test_form_encoding_and_endpoint_restriction(self):
        self.assertEqual(github_transport.form_encode({"code": "a+b /"}), b"code=a%2Bb%20%2F")
        with self.assertRaises(ValueError):
            github_transport.post("https://example.com/", {})

    def test_valid_json_with_and_without_content_length(self):
        body = b'{"error":"authorization_pending"}'
        for header in (b"", b"Content-Length: %d\r\n" % len(body)):
            response = io.BytesIO(b"HTTP/1.0 200 OK\r\n" + header + b"\r\n" + body)
            status, data = github_transport.read_response(response)
            self.assertEqual(status, 200)
            self.assertEqual(data["error"], "authorization_pending")

    def test_rejects_bad_responses(self):
        responses = (
            b"HTTP/1.0 302 Found\r\n\r\n{}",
            b"HTTP/1.0 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n{}",
            b"HTTP/1.0 200 OK\r\nContent-Length: 4\r\n\r\n{}",
            b"HTTP/1.0 200 OK\r\nContent-Length: 65537\r\n\r\n",
            b"HTTP/1.0 200 OK\r\n\r\n[]",
        )
        for response in responses:
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    github_transport.read_response(io.BytesIO(response))

    def test_requires_public_target_and_write_access(self):
        valid = {"full_name": "cshirley14/badge-gh", "private": False,
                 "default_branch": "main", "permissions": {"push": True}}
        with patch.object(github_transport, "request", return_value=(200, valid)):
            github_transport.check_repository_access("token")
        for changed in ({"private": True}, {"default_branch": "other"},
                        {"permissions": {"push": False}}, {"full_name": "other/repo"}):
            repo = dict(valid)
            repo.update(changed)
            with patch.object(github_transport, "request", return_value=(200, repo)):
                with self.assertRaises(ValueError):
                    github_transport.check_repository_access("token")


class BatchPathTests(unittest.TestCase):
    def test_batch_paths_are_timestamped_and_allowlisted(self):
        path = github_transport.batch_path((2026, 12, 3, 4, 5, 6, 0, 0))
        self.assertTrue(path.endswith("/published/batches/batch-20261203T040506Z.json"))
        self.assertTrue(github_transport.allowed_path(path))
        self.assertTrue(github_transport.allowed_path(github_transport.PUBLISHED_PATH))
        for bad in (github_transport.BATCH_PREFIX + "../secrets.py",
                    github_transport.BATCH_PREFIX + "batch-2026120XT040506Z.json",
                    "/repos/other/repo/contents/x.json"):
            self.assertFalse(github_transport.allowed_path(bad))
            with self.assertRaises(ValueError):
                github_transport.repository_request("GET", "token", path=bad)


if __name__ == "__main__":
    unittest.main()
