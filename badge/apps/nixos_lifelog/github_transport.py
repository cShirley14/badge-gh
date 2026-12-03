"""Verified, bounded HTTPS transport for GitHub's device authorization."""

import json
import socket
import ssl
import time

from github_sync import DEVICE_URL, TOKEN_URL

ROOT_CERT = "github-root.der"
HOST = "github.com"
API_HOST = "api.github.com"
PUBLISHED_PATH = "/repos/cshirley14/badge-gh/contents/published/lifelog.json"
BATCH_PREFIX = "/repos/cshirley14/badge-gh/contents/published/batches/"
MAX_HEADER_BYTES = 32768
MAX_BODY_BYTES = 65536
TIMEOUT = 15
PATHS = {
    DEVICE_URL: "/login/device/code",
    TOKEN_URL: "/login/oauth/access_token",
}


def form_encode(data):
    def encode(value):
        if not isinstance(value, str):
            raise ValueError("Invalid form value")
        result = []
        for byte in value.encode("utf-8"):
            if (48 <= byte <= 57 or 65 <= byte <= 90 or
                    97 <= byte <= 122 or byte in b"-._~"):
                result.append(chr(byte))
            else:
                result.append("%%%02X" % byte)
        return "".join(result)

    return "&".join(encode(key) + "=" + encode(value) for key, value in data.items()).encode()


def read_response(stream, allowed=(200,)):
    status = stream.readline(1025)
    if not status.endswith(b"\n") or len(status) > 1024:
        raise ValueError("Invalid HTTP status")
    parts = status.split()
    if len(parts) < 2 or parts[0] not in (b"HTTP/1.0", b"HTTP/1.1") or not parts[1].isdigit():
        raise ValueError("Invalid HTTP status")
    if int(parts[1]) not in allowed:
        raise ValueError("GitHub request failed (HTTP %d)" % int(parts[1]))

    header_bytes = len(status)
    content_length = None
    while True:
        line = stream.readline(MAX_HEADER_BYTES + 1)
        header_bytes += len(line)
        if header_bytes > MAX_HEADER_BYTES or not line.endswith(b"\n"):
            raise ValueError("Invalid HTTP headers")
        if line in (b"\r\n", b"\n"):
            break
        key, separator, value = line.partition(b":")
        if not separator:
            raise ValueError("Invalid HTTP header")
        key = key.strip().lower()
        value = value.strip().lower()
        if key == b"transfer-encoding":
            raise ValueError("Unsupported HTTP transfer encoding")
        if key == b"content-length":
            if content_length is not None or not value.isdigit():
                raise ValueError("Invalid HTTP content length")
            content_length = int(value)
            if content_length > MAX_BODY_BYTES:
                raise ValueError("GitHub response too large")

    if content_length is not None:
        body = b""
        while len(body) < content_length:
            chunk = stream.read(content_length - len(body))
            if not chunk:
                raise ValueError("Incomplete GitHub response")
            body += chunk
    else:
        body = stream.read(MAX_BODY_BYTES + 1)
        if body is None or len(body) > MAX_BODY_BYTES:
            raise ValueError("GitHub response too large")
    try:
        response = json.loads(body)
    except (ValueError, UnicodeError):
        raise ValueError("Invalid GitHub response")
    if not isinstance(response, dict):
        raise ValueError("Invalid GitHub response")
    return int(parts[1]), response


def request(host, path, method, payload, headers, allowed):
    if time.gmtime()[0] < 2026:
        raise ValueError("Badge clock is not set")
    if len(payload) > 65536:
        raise ValueError("GitHub request too large")
    with open(ROOT_CERT, "rb") as certificate:
        root = certificate.read()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.verify_mode = ssl.CERT_REQUIRED
    context.load_verify_locations(cadata=root)
    address = socket.getaddrinfo(host, 443, 0, socket.SOCK_STREAM)[0][-1]
    sock = socket.socket()
    sock.settimeout(TIMEOUT)
    try:
        sock.connect(address)
        stream = context.wrap_socket(sock, server_hostname=host)
        try:
            request = (
                "%s %s HTTP/1.0\r\nHost: %s\r\n"
                "Accept: application/json\r\n%s"
                "Content-Length: %d\r\nConnection: close\r\n\r\n"
                % (method, path, host, headers, len(payload))
            ).encode() + payload
            written = 0
            while written < len(request):
                count = stream.write(request[written:])
                if not count:
                    raise OSError("GitHub request failed")
                written += count
            return read_response(stream, allowed)
        finally:
            stream.close()
    finally:
        sock.close()


def post(url, data):
    path = PATHS.get(url)
    if path is None:
        raise ValueError("Unapproved GitHub endpoint")
    return request(HOST, path, "POST", form_encode(data),
                   "Content-Type: application/x-www-form-urlencoded\r\n", (200,))[1]


def authorization_headers(token):
    if not isinstance(token, str) or not token or any(ord(char) <= 32 or ord(char) >= 127 for char in token):
        raise ValueError("Invalid GitHub token")
    return ("Authorization: Bearer %s\r\nUser-Agent: NixOS-Lifelog\r\n"
            "X-GitHub-Api-Version: 2022-11-28\r\nContent-Type: application/json\r\n") % token


def check_repository_access(token):
    _, repo = request(API_HOST, "/repos/cshirley14/badge-gh", "GET", b"",
                      authorization_headers(token), (200,))
    if (repo.get("full_name", "").lower() != "cshirley14/badge-gh" or
            repo.get("private") is not False or repo.get("default_branch") != "main" or
            not isinstance(repo.get("permissions"), dict) or
            repo["permissions"].get("push") is not True):
        raise ValueError("GitHub App lacks public repository access")


def batch_path(now=None):
    """Contents path for a new, never-overwritten publish batch, named by UTC time.
    GitHub keeps every batch; the site build merges them (additive history)."""
    t = time.gmtime() if now is None else now
    return BATCH_PREFIX + "batch-%04d%02d%02dT%02d%02d%02dZ.json" % tuple(t[:6])


def allowed_path(path):
    if path == PUBLISHED_PATH:
        return True
    if not isinstance(path, str) or not path.startswith(BATCH_PREFIX):
        return False
    name = path[len(BATCH_PREFIX):]
    return (len(name) == 27 and name.startswith("batch-") and name.endswith("Z.json") and
            name[14] == "T" and all(c in "0123456789" for c in name[6:14] + name[15:21]))


def repository_request(method, token, body=None, path=PUBLISHED_PATH):
    if method not in ("GET", "PUT"):
        raise ValueError("Invalid repository operation")
    if not allowed_path(path):
        raise ValueError("Unapproved repository path")
    payload = json.dumps(body).encode() if body is not None else b""
    path = path + ("?ref=main" if method == "GET" else "")
    return request(API_HOST, path, method, payload, authorization_headers(token),
                   (200, 404) if method == "GET" else (200, 201))
