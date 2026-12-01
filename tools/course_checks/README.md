# Course Checks — R02-T048

Standalone Python 3 (standard library only) catalogue verification scripts.

| Task | Script | Category | Selected Entries | Evidence |
|---|---|---|---|---|
| **R02-T048** | [`r02-t048.py`](r02-t048.py) | Authentication & Authorization (`README.md#L340`, pinned `L303`) | `Auth0` (`https://auth0.com`), `GetOTP` (`https://otp.dev/en/docs/`), `MojoAuth` (`https://mojoauth.com`) | [`work/R02-T048/`](../../work/R02-T048/) |

## Running R02-T048 Checks

### Offline Self-Test Suite
```bash
python3 tools/course_checks/r02-t048.py --self-test
```
Runs 10 offline unit/fixture tests covering valid entries, Auth mismatches, misleading unlimited-free claims, unverified offline resources, authentication-vs-authorization conflation, HTTPS/CORS errors, malformed Markdown rows, description policy violations, missing target entries, and simulated live-probe fallback to `UNVERIFIED`. Exits `0` on full pass and non-zero if any assertion fails.

### Validate Live `README.md` (Offline Profile & Schema Check)
```bash
python3 tools/course_checks/r02-t048.py
python3 tools/course_checks/r02-t048.py --json
```

### Bounded Live Reachability Probe (Optional)
```bash
python3 tools/course_checks/r02-t048.py --live --timeout 5
```
Executes sequential bounded probes only for the three assigned entries without saving any credentials. Any failed or blocked live probe is labelled `UNVERIFIED` rather than `FREE` or `BROKEN`, and no catalogue entry is removed on probe failure.
