# Immutable release monitoring policy

[Security inspection](../.github/workflows/security.yml) has one automatic run
every night at **03:17 Europe/Berlin**, with timezone-aware scheduling.
The same run collects current-main candidate evidence and monitors the exact
immutable release. Candidate collection remains unapproved evidence; it does not
approve or publish a release.

Manual dispatch defaults to `all`; `candidate` and `released` can be selected for
a focused operator retry. Pushes, pull requests and release publication do not
start extra full inspections. Regular CI continues on its configured events.
Configure GitHub Actions email notifications to **Only notify for failed workflows**
to receive failure emails. GitHub may delay scheduled starts.

The nightly/manual released job selects the most recently published immutable
release, including prereleases. The selected tag must have a committed manifest; missing or mismatched manifests
fail instead of falling back to an older release. Monitoring downloads and
verifies both exact archives and their profiles, checks out the manifest's
source commit, and verifies its authored-source digest. The assessment comes
from the hash-verified assets of that same release, avoiding cross-version
assessment/profile mismatches.
No asset is rebuilt, overwritten or republished by monitoring.

As selected by the operator on 2026-12-05, the image gate blocks fixable
High/Critical findings and uncertain High/Critical fix states. A blocking finding
must have an existing current, hash-bound scoped disposition or the job fails.
Existing source/native/runtime profile, scanner-policy and approval-expiry checks
remain mandatory; this change does not renew or broaden a disposition.

For each architecture, `released-ARCH-policy.json` reports raw matches,
verified restricted-profile dispositions, verified backports, and findings
with no verified disposition. It reports unfixed High/Critical findings
with a verified scoped disposition separately from unresolved ones. The raw
Grype JSON preserves every scanner match. The default CLI policy is strict
(`all`); the monitoring workflow requests `fixable`.

The 2026-12-05 failure was 30 newly matched filelock 4.2.10 advisories with Low or
Medium severity, not a workflow syntax error. GitHub advisory ranges and PyPI/OSV
can differ in timing; exact-lock advisory checks remain enabled and independently
fail when those sources report findings. This change does not label filelock
unaffected or add advisory waivers. A new High/Critical fixable finding still fails.
Each release assessment retains its own expiry. Expiry remains a required
review event, not an automatically extended approval. Historical supplemental
reviews are not applied to a different release. Available supported security
updates should be installed in a new reviewed release even when an existing
restricted-profile disposition can make the monitoring gate pass.

## Scanner resource isolation

Scanner extraction and advisory databases use a private, disk-backed temporary
directory under `RUNNER_TEMP` (or `/var/tmp`), removed after each invocation.
Each scanner is limited to 2 GiB memory, no additional swap, one CPU and 256 PIDs.
The root remains read-only and the Docker socket is never mounted. Resource-limit
or scanner failures fail the job; they never become a clean result.

Do not run full-image security scans on a production host. Use the isolated CI
runners and deploy their validated inputs. In particular, never put large image
extraction/database scratch in unrestricted tmpfs: it consumes host RAM and can
trigger global OOM kills. Container limits are required even for one-off scans.

The Python advisory job explicitly uses the same High/Critical threshold.
It resolves each OSV/PyPI advisory ID against current primary OSV severity metadata;
missing/unknown severity or collection errors fail closed. Lower-severity advisories
remain in the report and summary. Known compromised versions, wheel integrity
failures and unreviewed install hooks always block regardless of severity. The
standalone audit defaults to the stricter `any` threshold unless explicitly set.

## Verified runtime backports

A vendor-version scan may continue to report a CVE after a source backport.
`fixed_by_verified_backport` is separate from restricted-profile non-applicability.
The current exceptions are limited to CVE-2026-124249 (cross-domain cookie
deletion), CVE-2026-103995 (HTTP response framing), CVE-2026-147483 (conflicting response
lengths) and CVE-2026-16052 (cookie attribute injection). Each assessment binds the corresponding installed module's
SHA-256 and its verification evidence from the exact image profile.
Missing or changed proof fails. The summary distinguishes verified backport
matches from restricted-profile dispositions.
The probe source, Dockerfile, image identity, assessment expiry and all normal
source/profile checks remain mandatory. Raw scanner matches are retained.
