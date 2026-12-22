"""Bounded private failure evidence, scrubbed inside the credential boundary."""

import base64
import hashlib
import json
import re
from urllib.parse import quote


def failure_diagnostic(
    prepared,
    *,
    key,
    status=None,
    payload=None,
    raw=b"",
    headers=None,
    wire_digest=None,
    exception_type=None,
    dispatched=False,
):
    secrets = [key, quote(key, safe=""), base64.b64encode(key.encode()).decode()] if key else []
    prompts = []

    def collect(value):
        if isinstance(value, str) and value:
            prompts.append(value)
            try:
                nested = json.loads(value)
            except (ValueError, RecursionError):
                return
            if not isinstance(nested, str):
                collect(nested)
        elif isinstance(value, dict):
            for item in value.values():
                collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)

    body = prepared.body
    for field in ("input", "instructions", "messages"):
        collect(body.get(field))

    def scrub(value, limit=4096):
        # Redact before truncating, including quoted/encoded representations.
        text = str(value)
        for secret in secrets:
            text = text.replace(secret, "[CREDENTIAL]")
        for prompt in sorted(prompts, key=len, reverse=True):
            text = text.replace(prompt, "[INPUT]")
            text = text.replace(json.dumps(prompt)[1:-1], "[INPUT]")
        text = re.sub(r"(?i)bearer\s+[^\s\"'<>]+", "Bearer [CREDENTIAL]", text)
        text = re.sub(r"sk-[A-Za-z0-9_.-]+", "[CREDENTIAL]", text)
        text = "".join(c if c.isprintable() or c in "\n\t" else "?" for c in text)
        return text.encode("utf-8")[:limit].decode("utf-8", errors="ignore")

    error = payload.get("error") if isinstance(payload, dict) else None
    details = {}
    if isinstance(error, dict):
        for field in ("message", "code", "type", "param"):
            value = error.get(field)
            if isinstance(value, (str, int)):
                details[field] = scrub(value, 4096 if field == "message" else 256)
        metadata = error.get("metadata")
        if isinstance(metadata, dict):
            for field in ("provider_name", "raw"):
                if isinstance(metadata.get(field), str):
                    details[field] = scrub(metadata[field], 8192 if field == "raw" else 256)
    elif raw:
        details["body_excerpt"] = scrub(raw[:16384].decode("utf-8", errors="replace"))
    ids = {}
    for field in ("x-request-id", "request-id", "x-generation-id", "cf-ray"):
        value = (headers or {}).get(field)
        if isinstance(value, str):
            ids[field] = scrub(value, 256)
    return {
        "http_status": status,
        "dispatched": dispatched,
        "exception_type": exception_type,
        "operation": prepared.operation,
        "upstream_model": prepared.upstream_model,
        "request_sha256": wire_digest or hashlib.sha256(prepared.body_json.encode()).hexdigest(),
        "response_sha256": hashlib.sha256(raw).hexdigest(),
        "response_bytes": len(raw),
        "upstream_request_ids": ids,
        "error": details,
    }
