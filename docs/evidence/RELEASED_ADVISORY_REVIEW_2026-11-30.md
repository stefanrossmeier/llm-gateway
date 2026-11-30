# Released image advisory review — 2026-11-30

At the repository owner's request, reviewed the two new advisory IDs in the
November 30 scheduled scan of the immutable `v0.1.0a4` archives. Both platforms
now have 257 raw matches across 117 advisory IDs, compared with 252 matches and
115 IDs at release. The five additional component/advisory tuples are identical
on arm64 and amd64. No Python dependency findings were reported by the fresh
exact-lock audit. The release commit and image bytes did not change; the live
Grype database did. The original assessment remains valid until December 8,
2026 at 20:00:25 UTC; this supplement does not renew or extend it.

## CVE-2026-137898 — PAM configuration search path

The new source-package match covers `libpam-modules`, `libpam-modules-bin`,
`libpam-runtime` and `libpam0g`, all at Debian version `1.7.0-5`.

[Debian's primary advisory](https://security-tracker.debian.org/tracker/CVE-2026-137898)
states that Debian does not build with libeconf runtime support. The affected
path requires that support plus an unset vendor directory. The
[upstream fix](https://github.com/linux-pam/linux-pam/pull/1070) omits a null
vendor directory from libeconf's search path, preventing configuration loading
from an attacker-controlled relative directory.

The Debian build prerequisite is absent. Independently, the reviewed service
entrypoint is Python under UID 10001, with read-only root, all capabilities
dropped and no-new-privileges. `service/auth.py` compares bearer-token digests;
it does not authenticate through PAM. `isolation/process.py` starts fixed
isolated Python workers without a shell, login service or privileged command
surface. There is no request path into the affected PAM configuration loader.
Disposition: `not_affected_restricted_profile` for those exact four tuples.
This does not certify interactive/admin tools or a differently built PAM.

## CVE-2026-40558 — Perl Net::FTP passive data connection

The new match is `perl-base` at Debian version `5.40.1-6+deb13u1`.
[Debian's primary advisory](https://security-tracker.debian.org/tracker/CVE-2026-40558)
tracks the Perl source package and records no stable security update. The
[upstream fix](https://github.com/steve-m-hay/perl-libnet/commit/4e5ce1cfa901a9bc2aad2b635b5434154983ff12)
changes Net::FTP's PASV handling to use the control connection peer rather than
the server-supplied data-channel IP address.

The exact gateway source exposes typed Python inference/state operations and
fixed Python worker processes. It does not execute Perl, Net::FTP or an FTP
client, accept caller-selected executables, or provide a local-tool endpoint.
`providers/runtime.py` uses owned HTTPS transports; `service/egress_proxy.py`
allows only configured public provider hosts on TCP 443 using CONNECT. An FTP
PASV response therefore cannot enter the affected Perl code through gateway
requests. This conclusion relies on the absence of the execution path, without
assuming that a source-package match proves the vulnerable module is installed.
Disposition: `not_affected_restricted_profile` for the exact `perl-base` tuple.
Arbitrary scripts, FTP support or a weaker deployment require a new review.

## Evidence and bounds

The base assessment binds the exact released source commit
`077eb26d447bbf48e0663778e5c2df26b59a0098`, authored source digest, build files,
dependency review, runtime identities and native profiles for both platforms.
Those checks still run before supplemental dispositions are considered.
The supplement binds the canonical SHA-256 of that base assessment and the
SHA-256 of this document. It cannot change the image/profile/source restrictions,
alter prior dispositions or extend the base expiration.

Failed run: https://github.com/stefanrossmeier/llm-gateway/actions/runs/46494794598

Raw scan SHA-256 values retained in that run's artifact:

- arm64: `2777c8bf37cc31fafb70bb9b4d45adf1bf1d1818077576a6fdabcb956655e135`
- amd64: `6ea585a4d002f4376340e46c03ba234056554137db9cb6766fdc669742a3293d`

Grype database built: `2026-11-30T06:29:54Z`. Scanner: pinned Grype `0.121.3`.
All 257 raw matches remain visible; this is a restricted applicability review,
not a claim that the image is generally clean or that the components are patched.
New findings, changed runtime/source/build identity and expired reviews still fail.
