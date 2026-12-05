# Immutable release monitoring policy

The daily/manual released job still downloads and verifies both exact 0.1.0a4
archives and their profiles from the trusted immutable release manifest, checks
out the exact released source, and verifies its commit and authored-source digest.
No asset is rebuilt, overwritten or republished by monitoring.

As selected by the operator on 2026-12-05, the image gate blocks fixable
High/Critical findings and uncertain High/Critical fix states. A blocking finding
must have an existing current, hash-bound scoped disposition or the job fails.
Existing source/native/runtime profile, scanner-policy and approval-expiry checks
remain mandatory; this change does not renew or broaden a disposition.

Unfixed High/Critical findings remain unresolved and are counted in the Actions
summary. Lower findings remain in the full raw Grype JSON. For each architecture,
`released-ARCH-policy.json` distinguishes raw matches, verified dispositions,
fixable High/Critical matches with dispositions and unresolved unfixed matches.
No clean-image claim is made. The default CLI policy remains strict (`all`);
the monitoring workflow explicitly requests `fixable`.

The 2026-12-05 failure was 30 newly matched filelock 4.2.10 advisories with Low or
Medium severity, not a workflow syntax error. GitHub advisory ranges and PyPI/OSV
can differ in timing; exact-lock advisory checks remain enabled and independently
fail when those sources report findings. This change does not label filelock
unaffected or add advisory waivers. A new High/Critical fixable finding still fails.
The original release assessment expires on 2026-12-08; expiry remains a required
review event, not an automatically extended approval.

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
