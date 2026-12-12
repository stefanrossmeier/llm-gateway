# Runtime remediation review — 2026-12-12

Reviewed by Codex at the owner's request. This review prefers a small verified
fix or physical removal over retaining an applicability disposition. It keeps
raw scanner findings and does not claim a clean image.

## Changes in a8

Twenty packages used for login/PAM, Perl, mount/namespace commands, terminal
utilities and package installation are purged after the service account is
created. Python/SDK shared libraries and the remaining dpkg inventory are retained;
there is no advisory filtering, metadata deletion or automatic library removal.
The two-stage purge preserves Perl until the earlier maintainer scripts complete.
`diffutils` is retained because dpkg needs its diff executable during purging.

The native profile lists the twenty removed packages and all retained package
versions. It rejects either an installed removed package or a surviving apt,
Perl, mount, login, passwd, useradd or infocmp executable. Both architectures
also execute eight mocked SDK adapter calls and hardened fake-inference tests.

The raw scans fall from 187 component matches / 90 advisory IDs in a7 to
111 / 79 in a8. Physical package removal eliminates 76 matches, including 36
High matches. There are 22 remaining unfixed High component matches.

Three additional Python findings are fixed by exact upstream 3.12 source
backports. Docker ADD pins both the immutable source commit and SHA-256. Full
module diffs against a7 were reviewed: only the intended security changes are
present. Each exploit regression fails on a7 and passes on both a8 architectures;
valid cookie expiry, valid Content-Length whitespace and permitted cookie
attributes continue to work. Python remains correctly identified as 3.12.16.
These three version-based scanner matches remain visible and are recorded as
`fixed_by_verified_backport`, not `not_affected_restricted_profile`.

| Finding | Upstream 3.12 source | Fixed module SHA-256 |
| --- | --- | --- |
| CVE-2026-124249: cross-domain expired-cookie deletion | [c43d8ad](https://github.com/python/cpython/commit/c43d8adf46d7a73d9d8d4a671aa8d3f15467aca4) | `59776649d6074a9bf6512e25b601f7318c0eeb43f14393e161fa1c401953b3a1` |
| CVE-2026-103995: permissive HTTP response length/chunk grammar | [2b773ed](https://github.com/python/cpython/commit/2b773edee99fcaa951b837e2dd75ddcd965b415f) | `49c6ad24d743d0c4b4535a639b96bea18310ee23e0f3f38bf24f3b28903525d0` |
| CVE-2026-16052: semicolon injection in cookie attributes | [f35432b](https://github.com/python/cpython/commit/f35432b25446370486b9c058eee1f5762f02373c) | `ff4d9abd4fe9a01e74617547a9363d0f74e9d96cb0033a0e5eec30626ef387a5` |

The advisory gate requires each exact module hash, its successful image-level
regression, the reviewed probe source, the complete runtime profile and the
normal exact-image/source/expiry checks. Unknown backport IDs or missing, changed
or unbound proofs fail. The summary reports 108 restricted-profile matches and
three verified-backport matches separately.

## Review of every remaining Python finding

The earlier review overstated the need for a Python major-version migration:
upstream had prepared small 3.12 backports that were not yet reflected as a
released 3.12 fix in scanner version ranges. Those applicable HTTP backports are
installed above. Other entries are assessed individually below, not declared
unfixable merely because they lack a fixed 3.12 version in the scanner.

| Advisory | Actual boundary or remediation |
| --- | --- |
| CVE-2026-124249 | Fixed by verified cookiejar backport. HTTPX uses the stdlib cookie jar. |
| CVE-2026-103995 | Fixed by verified http.client backport, including valid whitespace compatibility. |
| CVE-2026-16052 | Fixed by verified http.cookies backport; all three attribute-setting paths checked. |
| CVE-2026-116566 | Existing proxy-setting validation rejects original control/NUL characters before normalization; the CONNECT proxy requires an exact configured allowlisted host and fixed numeric port before DNS. Requests cannot supply resolver host/port values. The native interpreter still has the finding; patching its C implementation requires a new interpreter build. |
| CVE-2026-3446 | Embedding decoding already uses standard `base64.b64decode(..., validate=True)`, the upstream-recommended mitigation. No permissive decoding is used on that path. |
| CVE-2025-12781 | Embeddings use the standard alphabet with strict validation and no altchars; there is no alternate-alphabet acceptance boundary. Upstream's version change deprecates behavior rather than universally rejecting it, so a version bump alone would not establish remediation. |
| CVE-2025-15366 | IMAP command injection: no IMAP client, user-selected mail command or IMAP egress path is exposed. |
| CVE-2025-15367 | POP command injection: no POP client, mail command or POP egress path is exposed. |
| CVE-2026-115559 | IMAP STARTTLS buffering: no IMAP or STARTTLS operation; provider egress is fixed HTTPS/TCP. |
| CVE-2026-6019 | Morsel.js_output HTML script generation is not used. The service emits typed JSON and does not generate cookie JavaScript. The cookie-attribute backport above is a separate defect and does not claim to fix this one. |
| CVE-2026-107784 | Windows drive-relative tar extraction: reviewed images are Linux, and the service has no archive extraction API. |
| CVE-2026-115791 | gzip/tarfile/zipfile CLI shadowing: service/worker processes use fixed isolated `python -I` entrypoints, not untrusted archive CLI extraction. |
| CVE-2026-19552 | ssl.get_server_certificate identity handling is not used. Provider transport uses the normal hostname-verifying HTTPS SSLContext, with redirects/environment overrides/custom TLS hooks denied. |
| CVE-2026-3479 | Upstream disputes this as a vulnerability and clarified the trusted resource/open security model. The API does not expose caller-selected pkgutil resource paths. No code change is presented as a patch for a documentation clarification. |

## Remaining native/system findings

Signed Debian trixie/trixie-security metadata was checked again. The installed
versions of glibc, GCC runtime, SQLite, ncurses, ACL/attributes, util-linux UUID,
Perl/PAM and bzip2 have no newer supported Debian 13 security package available
beyond the previously installed updates. Existing scoped source rationale remains
required for the retained exact tuples.

| Component family | Why no further tiny supported-package fix is applied |
| --- | --- |
| glibc | Current Debian 13 is `2.41-12+deb13u6`. Remaining regex/catalog/locale and secondary layout issues have no newer supported package. Only C.UTF-8 locale data and fixed application operations are used. A custom libc rebuild or distribution migration requires broader ABI/runtime review. |
| libstdc++ / libgcc / gcc-14-base | Debian 13 remains `14.2.0-19`. Several fixes concern C++ template code compiled into dependencies; swapping a newer shared library would not patch inlined vulnerable code. The exact frozenlist/tokenizers source review excludes those facilities and training APIs. A true fix needs reviewed rebuilt upstream wheels/toolchain artifacts. |
| SQLite | Debian 13 remains `3.46.1-7+deb13u2`. Newer upstream/Debian development versions fix many issues, but replacing the security-critical ledger library is a separate native-library build/migration, not a supported stable package update. Only authored parameterized SQL and trusted private database/WAL/backup bytes are accepted; no SQL, FTS, zipfile, session or authorizer sandbox API is exposed. |
| util-linux/libuuid | Mount, nsenter, login and other vulnerable utility entrypoints are removed. libuuid remains for Python's native UUID module. Source-package scanner matches against that library are retained with the existing precise utility-path rationale. |
| ncurses/ACL/attributes/systemd helper libraries | Native Python/SDK or retained Debian tool dependencies keep these libraries. The service exposes no terminal capability input, privileged ACL/path operations or systemd daemon/journal API. Removing them blindly would break dependency closure. |
| OpenSSL/bzip2/coreutils/tar and other utility findings | Available OpenSSL fixes are already installed. Remaining operation-specific DTLS/EVP/recovery/archive/local-tool paths are not gateway request operations. Arbitrary local command execution remains unsupported. |

Primary current package sources:
[glibc](https://security-tracker.debian.org/tracker/source-package/glibc),
[gcc-14](https://security-tracker.debian.org/tracker/source-package/gcc-14),
[sqlite3](https://security-tracker.debian.org/tracker/source-package/sqlite3).
No development-distribution packages, floating upgrades, scanner suppressions,
privilege increases or state resets are used to make the gate pass.

A changed API/native dependency, relaxed runtime, new package update or newly
reachable operation requires a fresh review. Existing approval expiry is retained;
this review does not automatically renew it.
