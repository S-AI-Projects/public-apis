# Course Checks

This directory contains standalone Python 3 checks for individual catalogue tasks. Each check uses standard library modules only and operates completely offline with network sockets disabled during self-tests.

## Checks Overview

| Task | Script | Category | Target Entries | Evidence |
|---|---|---|---|---|
| **R02-T047** | [`r02-t047.py`](r02-t047.py) | Sports & Fitness (L2352) | `5DollarFootball`, `AcesAPI`, `API-FOOTBALL` | [`work/R02-T047/`](../../work/R02-T047/) |

## Running Checks

### Self-Test Suite (Offline):
```bash
python3 tools/course_checks/r02-t047.py --self-test
```
Exits 0 on success; exits non-zero on any assertion failure.

### Real README Verification:
```bash
python3 tools/course_checks/r02-t047.py
```
Validates the `### Sports & Fitness` category entries in `README.md`.
