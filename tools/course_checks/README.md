# Course Checks

This directory contains standalone Python 3 checks for individual catalogue tasks. Each check uses standard library modules only and operates completely offline with network sockets disabled during self-tests.

## Checks Overview

| Task | Script | Category | Target Entries | Evidence |
|---|---|---|---|---|
| **R02-T046** | [`r02-t046.py`](r02-t046.py) | Dictionaries (L1014) | `Chinese Character Web`, `Chinese Text Project`, `Collins` | [`work/R02-T046/`](../../work/R02-T046/) |

## Running Checks

### Self-Test Suite (Offline):
```bash
python3 tools/course_checks/r02-t046.py --self-test
```
Exits 0 on success; exits 1 on any assertion failure.

### Real README Target Extraction:
```bash
python3 tools/course_checks/r02-t046.py
```
Validates and extracts the `### Dictionaries` category entries in `README.md`.

### Live HTTP Verification:
```bash
python3 tools/course_checks/r02-t046.py --live
```
