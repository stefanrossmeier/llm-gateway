"""Operator-only, expiring failure evidence; independent of monetary state."""

import json
import os
import re
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from .sqlite import StoreError, verify_private_ancestors

MAX_BYTES = 32768


def _directory(root):
    root = Path(root)
    verify_private_ancestors(root)
    directory = root / "diagnostics"
    directory.mkdir(mode=0o700, exist_ok=True)
    verify_private_ancestors(directory)
    return directory


def _name(receipt_id):
    if not re.fullmatch(r"[a-f0-9]{32}", receipt_id):
        raise StoreError("diagnostic_receipt_invalid")
    return receipt_id + ".json"


def _read(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
            or info.st_size > MAX_BYTES
        ):
            raise StoreError("diagnostic_file_not_private")
        return json.loads(handle.read(MAX_BYTES + 1))


def retain_diagnostic(
    root,
    receipt_id,
    diagnostic,
    *,
    project_id,
    request_id,
    trace_id,
    config_digest,
    ttl_seconds,
    now=None,
):
    now = now or datetime.now(UTC)
    directory = _directory(root)
    name = _name(receipt_id)
    # Bounded maintenance; never touch receipts, costs, or holds.
    for path in list(directory.glob("*.json"))[:1000]:
        try:
            if datetime.fromisoformat(_read(path)["expires_at"]) <= now:
                path.unlink()
        except FileNotFoundError:
            pass  # Another writer can prune the same expired record.
    record = {
        "receipt_id": receipt_id,
        "project_id": project_id,
        "request_id": request_id,
        "trace_id": trace_id,
        "config_digest": config_digest,
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(seconds=ttl_seconds)).isoformat(),
        "diagnostic": diagnostic,
    }
    encoded = json.dumps(record, ensure_ascii=False, allow_nan=False).encode()
    if len(encoded) > MAX_BYTES:
        raise StoreError("diagnostic_size_limit")
    temporary = directory / ("." + uuid4().hex)
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, directory / name)
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        temporary.unlink(missing_ok=True)


def read_diagnostic(root, receipt_id, *, now=None):
    root = Path(root)
    verify_private_ancestors(root)
    directory = root / "diagnostics"
    verify_private_ancestors(directory)
    record = _read(directory / _name(receipt_id))
    if datetime.fromisoformat(record["expires_at"]) <= (now or datetime.now(UTC)):
        raise StoreError("diagnostic_expired")
    if record["receipt_id"] != receipt_id:
        raise StoreError("diagnostic_identity_mismatch")
    return record
