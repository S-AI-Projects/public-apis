# Course Checks — R02-T049

Standalone Python 3 (standard library only) maintenance pass checker for `public-apis`.

| Task | Script | Category | Selected Entries | Evidence |
|---|---|---|---|---|
| **R02-T049** | [`r02-t049.py`](r02-t049.py) | Entertainment (`README.md#L1029`) | `Anycrap` (`https://anycrap.shop/developers`), `Bucketlist Dream of the Day` (`https://bucketlist.nl/samenwerken?lang=en#droom-van-de-dag`), `chucknorris.io` (`https://api.chucknorris.io`) | [`work/R02-T049/`](../../work/R02-T049/) |

## Usage

### Offline Self-Test Suite
```bash
python3 tools/course_checks/r02-t049.py --self-test
```
Runs 10 deterministic offline tests across 8 fixtures and mock probe edge cases. Exits `0` on full pass; exits non-zero if any assertion fails.

### Scoped Maintenance Report (`README.md`)
```bash
python3 tools/course_checks/r02-t049.py
python3 tools/course_checks/r02-t049.py --json
```

### Bounded Sequential Live Check (Optional)
```bash
python3 tools/course_checks/r02-t049.py --live --timeout 5
```
Probes the selected documentation URLs and official API JSON endpoints sequentially with a 5-second timeout. HTTP 403 anti-bot challenges or transient errors are labelled `UNVERIFIED` and never trigger link removal.
