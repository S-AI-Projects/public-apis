# R02-T045 Test Report: Offline Music Catalogue Checker

**Task ID:** R02-T045  
**Category:** Music  
**Target Entries:** 7digital, AI Mastering, Audiomack  
**Offline Execution:** Guaranteed (sockets and DNS disabled during tests)  

## Test Results Summary

| Fixture ID | Target File / Scenario | Expected | Actual | Errors | Status |
|---|---|---|---|---|---|
| `fixture_01_valid_music` | Valid Music table containing the 3 assigned entries (7digital, AI Mastering, Audiomack) | **PASS** | **PASS** | 0 | **PASS** |
| `fixture_02_malformed_table` | Malformed table row with unclosed pipe delimiter | **REJECT** | **REJECT** | 1 | **PASS** |
| `fixture_03_missing_column` | Table rows missing required columns (4 columns provided instead of 5) | **REJECT** | **REJECT** | 6 | **PASS** |
| `fixture_04_invalid_auth` | Invalid authentication option (BearerToken) and missing backticks (apiKey) | **REJECT** | **REJECT** | 3 | **PASS** |
| `fixture_05_invalid_https_cors` | Invalid HTTPS (Maybe, Valid) and CORS (True, Disallowed) values | **REJECT** | **REJECT** | 4 | **PASS** |
| `fixture_06_duplicate_entry` | Duplicate selected entry (7digital defined twice) | **REJECT** | **REJECT** | 1 | **PASS** |
| `fixture_07_invalid_url` | Invalid URLs: HTTP used when HTTPS is marked Yes, ftp:// scheme, unencoded whitespace | **REJECT** | **REJECT** | 3 | **PASS** |
| `fixture_08_unusual_url` | Valid unusual URL characters: query parameters, ampersands, fragments, %-encodings, parentheses, trailing slashes | **PASS** | **PASS** | 0 | **PASS** |
| `fixture_09_empty_or_missing_category` | Document missing the Music category header | **REJECT** | **REJECT** | 1 | **PASS** |
| `live_readme_music` | Actual repository README.md Music category table | **PASS** | **PASS** | 0 | **PASS** |

## Detailed Verification of Selected Live Entries

At commit time, the repository `README.md` contains the following verified entries in the `### Music` category:

| API | Line | Documentation URL | Auth | HTTPS | CORS | Verification Status |
|---|---|---|---|---|---|---|
| **7digital** | L2016 | `https://docs.7digital.com/reference` | `OAuth` | Yes | Unknown | **VALID** |
| **AI Mastering** | L2017 | `https://aimastering.com/api_docs/` | `apiKey` | Yes | Yes | **VALID** |
| **Audiomack** | L2018 | `https://www.audiomack.com/data-api/docs` | `OAuth` | Yes | Unknown | **VALID** |

All three entries strictly comply with repository formatting rules, casings, and column constraints.

## Self-Test Command and Exit Code Verification

```bash
python3 tools/course_checks/r02-t045.py --self-test
# Output: Ran 11 tests in 0.011s -> OK
# Exit code: 0
```

All 11 unit tests and 9 fixture test cases passed deterministically with socket networking disabled.
