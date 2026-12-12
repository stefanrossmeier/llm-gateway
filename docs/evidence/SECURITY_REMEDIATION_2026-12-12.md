# Available security updates and release repair — 2026-12-12

Reviewed by Codex at the repository owner's request. This is a manual review of
available fixes and existing scoped rationale, not a clean-image claim.

## Available fixes that had remained dispositioned

The a5/a6 scans reported 27 fixable High matches against three OpenSSL binary
packages. Debian now supplies `3.5.10-1~deb13u1` in trixie-security. Install that
version for `libssl3t64`, `openssl` and `openssl-provider-legacy`. The earlier
AES-SIV assessment's December 3 statement that no Debian 13 fix existed is a
historical observation, not current package guidance.

Debian also supplies `1:4.17.4-2+deb13u1` for the shadow source package. Install
that version for `passwd` and `login.defs`, even though the affected namespace
helpers are absent from this application profile.

Primary sources: [OpenSSL package status](https://security-tracker.debian.org/tracker/source-package/openssl),
[shadow advisory](https://security-tracker.debian.org/tracker/CVE-2026-135901).
The exact Dockerfile pins retain the already-applied
[glibc fix](https://security-tracker.debian.org/tracker/CVE-2026-136270), zlib and
Zstandard updates. The unchanged lock uses filelock 4.3.3; its refreshed strict
static/advisory review covers 77 registry packages with zero automated findings.

Both architectures' exact new archives have 187 raw matches / 90 advisory IDs,
compared with 228 / 104 for a5/a6. All 27 fixable High OpenSSL matches disappear.
The following 14 advisory IDs disappear (41 component matches total):

- CVE-2026-107493
- CVE-2026-107494
- CVE-2026-107496
- CVE-2026-120666
- CVE-2026-121482
- CVE-2026-124709
- CVE-2026-135901
- CVE-2026-35190
- CVE-2026-84785
- CVE-2026-84786
- CVE-2026-88822
- CVE-2026-88823
- CVE-2026-95691
- CVE-2026-95692

## Remaining restricted-profile dispositions

The six recent glibc, SQLite and Perl dispositions are applicability conclusions,
not installed patches. Rechecking both new architectures found only `C.utf8`
locale data, a `C.UTF-8` process locale, no `catopen` reference in inspected
executables/shared objects except libc's definition, and no loadable
`CPAN::Meta::YAML` module. This strengthens the original catopen evidence, which
listed executable directories but claimed to cover shared objects as well.
The SQLite API still executes authored parameterized SQL, accepts no arbitrary
SQL/database/ZIP input, and installs no authorizer or zipfile extension.

Debian's current glibc records for
[CVE-2026-146837](https://security-tracker.debian.org/tracker/CVE-2026-146837) and
[CVE-2026-146838](https://security-tracker.debian.org/tracker/CVE-2026-146838)
say unfixed/no-DSA, rather than a permanent upstream inability to fix. They
remain reviewable dependencies; changed locale/catalog/SQL/module interfaces
invalidate the corresponding rationale. No Debian 13 package fix is shown for
these six findings in the current scan. Existing rationale for the remaining
unchanged component/advisory tuples carries forward only with the new exact
profile and source bindings. The 58 unfixed High component matches remain visible.

Fourteen remaining matches marked fixed are against CPython 3.12.16; the scanner
lists fixes in newer Python branches, not in the project's supported 3.11/3.12
range. A Python runtime/support-range migration is a possible remediation,
requiring compatible locked native wheels and full runtime validation. These
are not declared impossible to fix or silently counted as patched here.

## Review of the merged request-size correction

PR #9 correctly removes the token count from the byte comparison. The old
`min(byte_limit, wire_byte_limit, input_token_bound)` could incorrectly reject a
valid body; mathematically it could not allow a body above either byte ceiling.
The review report overstates that second impact. The new tests prove acceptance
within both byte limits and pre-dispatch rejection above each byte limit.
Token bounds remain in preparation and monetary reservation, and exact
transformed parameters remain checked before transport dispatch.

## Monitoring and publication

Monitoring selects a published immutable release only if its tag has a trusted
committed manifest, then uses its own hash-verified assessment asset and static
source snapshot. Merely changing the a4 path to a6 while choosing a5's assessment
would fail the profile/source bindings. A passing candidate collection job is
still not release approval. Expiry and new blocking findings still fail.

The deleted immutable a6 release's tag name cannot be reused. Disabling
immutability does not provide a supported recovery for that reserved name.
Cut a fresh a7, upload and verify every asset while the release is a draft,
then publish once with immutability enabled.
[GitHub's immutability guarantees](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)
explain both tag reservation and the draft-first publication sequence.

## Reviewed Debian package artifacts

Downloaded through apt's signed Debian repository metadata before installation.
Controls and maintainer scripts were inspected on amd64 and arm64. libssl3t64
has the existing ldconfig trigger and no maintainer scripts; the legacy provider
has none. OpenSSL's postinst creates the standard SSL symlink only when absent.
login.defs adopts a preserved conffile only on a fresh install. passwd's scripts
maintain the shadow group, historical conffile migration and optional tmpfiles;
shadowconfig runs only on a fresh install. This release upgrades existing
packages with no new package dependencies.

| Binary package artifact | SHA-256 |
| --- | --- |
| `libssl3t64_3.5.10-1~deb13u1_amd64.deb` | `0637cf06d62cb22ef7b285b2e9b43a2ad6c27efcd6cc477e4b17115ded573031` |
| `libssl3t64_3.5.10-1~deb13u1_arm64.deb` | `4b4eaf64e5c5eccbbd561f30620f4e37e66b32de0cde5f90c7c44f5c2a42fc56` |
| `login.defs_1%3a4.17.4-2+deb13u1_all.deb` | `5573474d7bdfab60b27abdb6cbd5c5d4bf898e86d17fd8956eed6a4ebf1a4246` |
| `openssl-provider-legacy_3.5.10-1~deb13u1_amd64.deb` | `15c713d20c7a6793d71cd1fc701410d4dd263ca4dd993361387dce1d48bb0bda` |
| `openssl-provider-legacy_3.5.10-1~deb13u1_arm64.deb` | `2ed2256deb20080a662c1e503c2b6000f21b11d9930c59dc93ce9b379fc76e2f` |
| `openssl_3.5.10-1~deb13u1_amd64.deb` | `e525d011b6f9911b831260b9204e421c0fc1c3bf007b0070d4928ee7f7f4b890` |
| `openssl_3.5.10-1~deb13u1_arm64.deb` | `d7ea0b39752015615fe84e30db6dd724da8d0a27a506b75f3aa83814d84cf6d4` |
| `passwd_1%3a4.17.4-2+deb13u1_amd64.deb` | `e7f364ab275542ba9cfdf0c6bec9276fbac3ef6fe27d3a65674bd29ba3d32096` |
| `passwd_1%3a4.17.4-2+deb13u1_arm64.deb` | `49acfe766c3dea4f760e330ff9f1142c052ba2198442a35ad7d22ecf65508f6f` |
