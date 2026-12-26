# Release reassessment for 0.1.0a11

The 0.1.0a9 monitor failed because the assessment named the SQLite
CVE-2026-159452 review document but the manifest's source commit omitted it.
0.1.0a10 binds the complete source and passes that evidence check. Its raw scans
still contain the same findings. This review uses the exact candidate inputs
on both release architectures and distinguishes evidence repair, vendored
fixes, and restricted-profile dispositions.

## Runtime fixes

- **CVE-2026-147483 and CVE-2026-103995.** The updated, hash-pinned CPython
  3.12 `http.client` source retains the original framing fix and adds the
  [upstream conflicting-length fix](https://github.com/python/cpython/pull/163346)
  as ported in [the 3.12 backport](https://github.com/python/cpython/pull/163471).
  The 3.12 PR was still open at review. The byte comparison against the previous
  pinned module shows only the intended change. The runtime evidence verifies
  the installed artifact and the existing framing regression.
- **CVE-2026-124249 and CVE-2026-16052.** The exact cookiejar and cookies module
  backports remain installed and their existing native-profile proofs still pass.
- **SQLite.** Debian trixie still ships 3.46.1-7+deb13u2. The image now installs
  a runtime-only package built from the [official SQLite 3.55.0
  amalgamation](https://sqlite.org/download.html), verified against the
  upstream SHA3-256 and pinned by SHA-256 in the Dockerfile. Findings fixed
  before or in 3.55.0 benefit from the library upgrade where that release is
  within the vendor's fixed range. The image ships no sqlite3 shell or
  recovery/inspection utility. Its library omits optional FTS, R-Tree and
  session modules. SQLite starts with trusted schema disabled. Loading
  extensions and switching the VFS are not part of any gateway API or backup
  flow. Stored ledgers use authored SQL and schema verification. Restore
  continues to require a trusted, operator-owned backup artifact.
- **CVE-2026-120664.** The determining TLS control is rejection of certificate
  verification errors. The affected OpenSSL path requires a verification
  callback that accepts the invalid extension and continues. The owned HTTPX
  transport performs ordinary server verification and hostname checking, with
  no permissive callback. The CONNECT proxy relays TLS to allowlisted
  destinations and does not perform certificate validation on behalf of the
  client. Outbound-only traffic, certificate issuer trust and timeouts are
  supplemental controls. The installed Debian library still matches the
  [vendor advisory](https://security-tracker.debian.org/tracker/CVE-2026-120664).
- **CVE-2026-148716.** The glibc resolver issue requires the NOAAAA resolver
  flag and an untrusted upstream DNS response. The reviewed Compose profile
  does not set `RES_OPTIONS` or `options no-aaaa`. DNS server and container
  resolver configuration are operator-owned. The image retains the Debian
  glibc package. This disposition requires the same resolver profile.

The previous C++ and native-library analysis remains conditional on pinned
wheel bytes, the fixed owned SDK and normalization paths, and no tokenizer
training. The glibc, OS utility and Python dispositions require non-root,
read-only services, no arbitrary command or archive execution, fixed locale
and provider origins, and typed ingress. Inline-image ingress uses canonical
standard-alphabet base64 and checks headers without invoking an image decoder.
The assessment covers only the specific packages and builds listed in its
bound scan evidence.
