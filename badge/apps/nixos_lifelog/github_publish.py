"""Prepare and publish one explicitly reviewed Lifelog snapshot."""

import binascii
import json

import lifelog


def prepare(state, remote_status, remote_file):
    lifelog.validate(state)
    if not state["generations"]:
        raise ValueError("No encounters to publish")
    if remote_status == 404:
        sha = None
    elif remote_status == 200:
        sha = remote_file.get("sha")
        if (remote_file.get("type") != "file" or not isinstance(sha, str) or
                len(sha) != 40 or any(char not in "0123456789abcdef" for char in sha)):
            raise ValueError("Invalid published file metadata")
    else:
        raise ValueError("Cannot check published file")
    snapshot = lifelog.copy_state(state)
    for entry in snapshot["generations"]:
        for key in tuple(entry):
            if key not in ("gen", "parent", "prefix", "tag", "hash", "root", "id"):
                del entry[key]
    return {
        "snapshot": snapshot,
        "content": json.dumps(snapshot).encode(),
        "sha": sha,
    }


def publish(prepared, token, repository_request):
    body = {
        "message": "Publish approved badge encounters",
        "content": binascii.b2a_base64(prepared["content"]).decode().strip(),
        "branch": "main",
    }
    if prepared["sha"] is not None:
        body["sha"] = prepared["sha"]
    extra = (prepared["path"],) if prepared.get("path") else ()
    status, result = repository_request("PUT", token, body, *extra)
    if status not in (200, 201) or not isinstance(result.get("commit"), dict):
        raise ValueError("GitHub did not confirm the update")
