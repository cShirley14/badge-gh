import unittest

import github_sync


class DeviceAuthorizationTests(unittest.TestCase):
    def test_poll_respects_interval_and_slow_down(self):
        calls = []

        def post(url, data):
            calls.append((url, data))
            if url == github_sync.DEVICE_URL:
                return {"device_code": "device", "user_code": "ABCD-EFGH",
                        "verification_uri": github_sync.VERIFY_URL,
                        "interval": 5, "expires_in": 60}
            return {"error": "authorization_pending" if len(calls) == 2 else "slow_down"}

        auth = github_sync.DeviceAuthorization(post)
        auth.start(100)
        self.assertEqual(auth.poll(5099), "pending")
        self.assertEqual(len(calls), 1)
        auth.poll(5100)
        auth.poll(10100)
        self.assertEqual(auth.next_poll, 20100)
        auth.poll(20099)
        self.assertEqual(len(calls), 3)

    def test_success_and_cancel_clear_sensitive_values(self):
        def post(url, data):
            if url == github_sync.DEVICE_URL:
                return {"device_code": "device", "user_code": "ABCD-EFGH",
                        "verification_uri": github_sync.VERIFY_URL,
                        "interval": 5, "expires_in": 60}
            return {"access_token": "test-token", "token_type": "bearer"}

        auth = github_sync.DeviceAuthorization(post)
        auth.start(0)
        self.assertEqual(auth.poll(5000), "authorized")
        self.assertIsNone(auth.device_code)
        self.assertEqual(auth.token, "test-token")
        auth.cancel()
        self.assertIsNone(auth.token)

    def test_expiry_and_invalid_response_fail_closed(self):
        auth = github_sync.DeviceAuthorization(lambda url, data: {
            "device_code": "device", "user_code": "ABCD-EFGH",
            "verification_uri": github_sync.VERIFY_URL, "interval": 5, "expires_in": 6})
        auth.start(0)
        self.assertEqual(auth.poll(6000), "expired")
        self.assertIsNone(auth.device_code)
        auth.post = lambda url, data: {"verification_uri": "https://example.com"}
        with self.assertRaises(ValueError):
            auth.start(0)
        self.assertEqual(auth.status, "idle")

    def test_denial_clears_device_code(self):
        auth = github_sync.DeviceAuthorization(lambda url, data: (
            {"device_code": "device", "user_code": "ABCD-EFGH",
             "verification_uri": github_sync.VERIFY_URL, "interval": 5, "expires_in": 60}
            if url == github_sync.DEVICE_URL else {"error": "access_denied"}))
        auth.start(0)
        self.assertEqual(auth.poll(5000), "denied")
        self.assertIsNone(auth.device_code)


if __name__ == "__main__":
    unittest.main()
