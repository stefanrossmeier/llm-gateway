"""Inference-free checks embedded in the exact-image native profile probe."""


def cookie_policy_regression():
    from email.message import Message
    from http.cookiejar import Cookie, CookieJar
    from urllib.request import Request

    jar = CookieJar()
    jar.set_cookie(
        Cookie(
            0,
            "session",
            "synthetic",
            None,
            False,
            ".victim.invalid",
            True,
            True,
            "/",
            True,
            False,
            None,
            True,
            None,
            None,
            {},
        )
    )

    class Response:
        def info(self):
            headers = Message()
            headers["Set-Cookie"] = "session=x; Domain=.victim.invalid; Path=/; Max-Age=0"
            return headers

    jar.extract_cookies(Response(), Request("https://attacker.invalid/"))
    if len(jar) != 1:
        raise ValueError("unrelated server deleted a cookie")
    jar.extract_cookies(Response(), Request("https://victim.invalid/"))
    if len(jar) != 0:
        raise ValueError("same-domain cookie expiry failed")
    return True


def http_framing_regression():
    import io
    from http.client import HTTPResponse, IncompleteRead

    class Socket:
        def __init__(self, content):
            self.content = content

        def makefile(self, mode):
            return io.BytesIO(self.content)

    for length in (b"+5", b"5_0", b"-1", b"0x5"):
        response = HTTPResponse(
            Socket(b"HTTP/1.1 200 OK\r\nContent-Length: " + length + b"\r\n\r\n")
        )
        response.begin()
        if response.length is not None:
            raise ValueError("malformed Content-Length accepted")
        response.close()
    response = HTTPResponse(Socket(b"HTTP/1.1 200 OK\r\nContent-Length: 5 \t\r\n\r\nhello"))
    response.begin()
    if response.read() != b"hello":
        raise ValueError("valid whitespace-delimited Content-Length rejected")
    for chunk in (b"+1", b"0x1", b"1_0"):
        response = HTTPResponse(
            Socket(
                b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
                + chunk
                + b"\r\nx\r\n0\r\n\r\n"
            )
        )
        response.begin()
        try:
            response.read()
        except IncompleteRead:
            pass
        else:
            raise ValueError("malformed HTTP chunk accepted")
    return True


def cookie_attributes_regression():
    from http.cookies import CookieError, Morsel

    for setter in ("assignment", "update", "setdefault"):
        cookie = Morsel()
        value = "victim.invalid; SameSite=None"
        try:
            if setter == "assignment":
                cookie["domain"] = value
            elif setter == "update":
                cookie.update({"domain": value})
            else:
                cookie.setdefault("domain", value)
        except CookieError:
            pass
        else:
            raise ValueError("cookie attribute injection accepted")
    cookie["domain"] = "victim.invalid"
    cookie["comment"] = "semicolon; safely quoted"
    return True


def runtime_security():
    import hashlib
    import sqlite3
    from contextlib import closing
    from http import client, cookiejar, cookies
    from pathlib import Path

    hashes = {}
    for name, module, expected_hash in (
        (
            "cookiejar",
            cookiejar,
            "59776649d6074a9bf6512e25b601f7318c0eeb43f14393e161fa1c401953b3a1",
        ),
        ("http_client", client, "351e99200debf21461f8112e3143535dd59cb07c721226012246936b19aa9656"),
        (
            "http_cookies",
            cookies,
            "ff4d9abd4fe9a01e74617547a9363d0f74e9d96cb0033a0e5eec30626ef387a5",
        ),
    ):
        actual_hash = hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            raise ValueError("unreviewed stdlib backport: " + name)
        hashes[name + "_sha256"] = actual_hash
    cookie_policy_regression()
    http_framing_regression()
    cookie_attributes_regression()
    removed = {
        "adduser",
        "apt",
        "bsdutils",
        "libapt-pkg7.0",
        "libblkid1",
        "liblastlog2-2",
        "libmount1",
        "libpam-modules",
        "libpam-modules-bin",
        "libpam-runtime",
        "libpam0g",
        "libsmartcols1",
        "libudev1",
        "login",
        "login.defs",
        "mount",
        "ncurses-bin",
        "passwd",
        "perl-base",
        "util-linux",
    }
    installed = {}
    for record in Path("/var/lib/dpkg/status").read_text().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in record.splitlines() if ": " in line)
        if fields.get("Status") == "install ok installed":
            installed[fields["Package"]] = fields["Version"]
    if removed.intersection(installed):
        raise ValueError("unused runtime packages remain installed")
    for path in (
        "/usr/bin/apt",
        "/usr/bin/perl",
        "/usr/bin/mount",
        "/usr/bin/login",
        "/usr/bin/passwd",
        "/usr/sbin/useradd",
        "/usr/bin/infocmp",
        "/usr/bin/sqlite3",
    ):
        if Path(path).exists():
            raise ValueError("removed runtime executable still exists")
    with closing(sqlite3.connect(":memory:")) as ledger:
        sqlite_version = ledger.execute("SELECT sqlite_version()").fetchone()[0]
        sqlite_options = sorted(row[0] for row in ledger.execute("PRAGMA compile_options"))
        modules = {row[0] for row in ledger.execute("PRAGMA module_list")}
        if sqlite_version != "3.55.0" or installed.get("libsqlite3-0") != "3.55.0-0+gateway1":
            raise ValueError("unreviewed SQLite runtime")
        if modules & {"fts3", "fts4", "fts5", "fts5vocab", "rtree", "rtree_i32", "zipfile"}:
            raise ValueError("unexpected SQLite virtual table module")
        if "ENABLE_SESSION" in sqlite_options:
            raise ValueError("SQLite changeset support is present")
        if ledger.execute("PRAGMA trusted_schema").fetchone() != (0,):
            raise ValueError("SQLite trusted schema must default to off")
    return {
        **hashes,
        "http_conflicting_lengths_backport_verified": True,
        "sqlite_version": sqlite_version,
        "sqlite_compile_options": sqlite_options,
        "cookie_policy_regression_passed": True,
        "http_framing_regression_passed": True,
        "cookie_attributes_regression_passed": True,
        "removed_packages": sorted(removed),
        "installed_packages": installed,
    }
