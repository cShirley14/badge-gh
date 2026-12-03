"""GitHub device authorization, independent of the network transport."""

CLIENT_ID = "Iv23liZS0BMlo99F7Ma3"
DEVICE_URL = "https://github.com/login/device/code"
TOKEN_URL = "https://github.com/login/oauth/access_token"
VERIFY_URL = "https://github.com/login/device"
GRANT_TYPE = "urn:ietf:params:oauth:grant-type:device_code"


class DeviceAuthorization:
    def __init__(self, post):
        self.post = post
        self.device_code = None
        self.user_code = None
        self.token = None
        self.deadline = 0
        self.next_poll = 0
        self.interval = 0
        self.status = "idle"

    def start(self, now):
        self.cancel()
        response = self.post(DEVICE_URL, {"client_id": CLIENT_ID})
        device_code = response.get("device_code")
        user_code = response.get("user_code")
        interval = response.get("interval")
        expires = response.get("expires_in")
        if (not isinstance(device_code, str) or not device_code or
                not isinstance(user_code, str) or not user_code or
                response.get("verification_uri") != VERIFY_URL or
                type(interval) is not int or interval < 1 or
                type(expires) is not int or expires < 1):
            raise ValueError("Invalid GitHub device authorization response")
        self.device_code = device_code
        self.user_code = user_code
        self.interval = interval * 1000
        self.deadline = now + expires * 1000
        self.next_poll = now + self.interval
        self.status = "pending"

    def poll(self, now):
        if self.status != "pending":
            raise ValueError("Device authorization is not pending")
        if now >= self.deadline:
            self.cancel()
            self.status = "expired"
            return self.status
        if now < self.next_poll:
            return self.status
        self.next_poll = now + self.interval
        response = self.post(TOKEN_URL, {
            "client_id": CLIENT_ID, "device_code": self.device_code,
            "grant_type": GRANT_TYPE,
        })
        error = response.get("error")
        if error == "authorization_pending":
            return self.status
        if error == "slow_down":
            interval = response.get("interval")
            self.interval = max(self.interval + 5000,
                                interval * 1000 if type(interval) is int and interval > 0 else 0)
            self.next_poll = now + self.interval
            return self.status
        if error in ("expired_token", "access_denied"):
            self.cancel()
            self.status = "expired" if error == "expired_token" else "denied"
            return self.status
        if error:
            self.cancel()
            self.status = "error"
            raise ValueError("GitHub device authorization failed")
        token = response.get("access_token")
        token_type = response.get("token_type")
        if (not isinstance(token, str) or not token or
                not isinstance(token_type, str) or token_type.lower() != "bearer"):
            self.cancel()
            self.status = "error"
            raise ValueError("Invalid GitHub access token response")
        self.device_code = None
        self.user_code = None
        self.token = token
        self.status = "authorized"
        return self.status

    def cancel(self):
        self.device_code = None
        self.user_code = None
        self.token = None
        self.status = "idle"
