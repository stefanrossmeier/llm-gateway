# Changelog

## 0.1.0a11 — 2026-12-26

- Update SQLite to upstream 3.55.0 and ship the ledger library without optional full-text, R-Tree or session modules.
- Install the reviewed CPython 3.12 fix for conflicting HTTP response lengths.
- Report verified dispositions separately from unresolved findings and validate release evidence against its pinned source.
- Require canonical base64 for opt-in inline chat images.

## Unreleased

- Enable bounded inline chat images per model alias through configuration. Text-only
  aliases stay the default, and image-bearing requests keep receipts without content
  retention.

## 0.1.0a10 — 2026-12-26

- Republish the v0.1.0a9 renewal evidence from a source commit that includes all
  five disposition documents. No application code change.

## 0.1.0a9 — 2026-12-26

- Renew the restricted-profile review for the v0.1.0a8 evidence, recording four
  owner-approved dispositions: CVE-2026-119586, CVE-2026-154739,
  CVE-2026-154740 (`libsqlite3-0`), and CVE-2026-120664
  (`libssl3t64`/`openssl`/`openssl-provider-legacy`). No code change.

## 0.1.0a8 — 2026-12-12

- Remove unused login/PAM, Perl, mount, terminal and package-management runtime
  packages while retaining required Python/SDK native libraries and package metadata.
- Backport CPython's exact 3.12 fixes for cross-domain cookie deletion,
  malformed HTTP response framing and cookie-attribute injection. Each module
  is pinned by source commit/SHA-256 and checked with an image-level regression.
- Bind the backport and package-removal proof into both exact native profiles;
  distinguish a verified patch from a restricted-profile applicability disposition.

## 0.1.0a7 — 2026-12-12

- Install the available Debian OpenSSL and shadow security updates instead of
  carrying restricted-profile dispositions for already-fixed packages.
- Monitor the actual published release and its own hash-verified assessment;
  reject unknown release manifests and preserve immutable release protection.
- Recover the unavailable a6 release under a fresh version, retaining the
  request-size guard correction.

## 0.1.0a6

- The request-size guard no longer compares byte size against a token bound;
  byte limits bound bytes, and the token bound applies during preparation/reservation.

## 0.1.0a5

- Fix glibc CVE-2026-136270 (High, CVSS 7.8): pin `libc6` and `libc-bin` to
  `2.41-12+deb13u6` and assert the security floor at build time.
- Persist request rejection reasons in ledger schema v4 (`feat(ledger): persist
  why a request failed`).

## 0.1.0a4

- Resolve model alias and provider definitions from explicit local files; ship
  OpenAI and OpenRouter provider definitions as versioned package data.
- Configure HTTPS provider endpoints, authentication and approved free routes;
  add an anonymous/bearer OpenAI-compatible chat adapter.
- Derive project egress destinations from resolved configuration, reject private
  DNS results, and retain complete resolved definitions in immutable snapshots.
- Add a Docker example using the released image and the `kilo-auto-free` model
  alias; the Python client accepts a prompt and prints the gateway response.
- Preserve legacy inline configuration and gateway-v5 historical snapshots.
- Include bundled provider data in exact-artifact source identity checks.
- Install the reviewed fixed Zstandard package and refresh exact-image advisory evidence.

## 0.1.0a3

- Preserve prior gateway-v4 configuration snapshots when upgrading existing state.
- Add the previous-revision recovery regression and architecture documentation.
- Replace the initial public artifact set with fresh exact-image evidence.

0.1.0a2 cannot activate existing gateway-v4 state; use 0.1.0a3 for that upgrade.

## 0.1.0a2

- Correct native-X billing to fetched post/profile rates and cumulative token usage;
  require explicit risk acceptance and distinguish allowances from enforced bounds.
- Preserve measured costs and uncertainty independently of output validation.
- Report consumed cost through authenticated API windows and local day/month grouping.
- Support explicitly authorized durable client run IDs with calendar-budget protection.
- Recover dashboard results by the original invocation ID after transport loss.
- Refresh public documentation, quickstart, deployment templates and release/security checks.

This is an alpha release. Exact artifact evidence and scoped live outcomes accompany
its release. It is not a claim of universal model/provider conformance or LTS support.
