# Course Checks

This directory contains standalone Python 3 checks for individual catalogue tasks. Each check uses standard library modules only and operates completely offline with network sockets disabled during self-tests.

## Checks Overview

| Task | Script | Category | Target Entries | Evidence |
|---|---|---|---|---|
| **R02-T045** | [`r02-t045.py`](r02-t045.py) | Music (L2013) | `7digital`, `AI Mastering`, `Audiomack` | [`work/R02-T045/`](../../work/R02-T045/) |

## Running Checks

### Self-Test Suite (Offline):
```bash
python3 tools/course_checks/r02-t045.py --self-test
```
Exits 0 on success; exits 1 on any assertion failure.

### Real README Verification:
```bash
python3 tools/course_checks/r02-t045.py
```
Validates the `### Music` category entries in `README.md`.
