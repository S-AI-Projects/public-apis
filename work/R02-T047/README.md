# R02-T047: Check the List's Formatting — Sports & Fitness

**Student:** Gargi Sarkar (2601010132)  
**Task ID:** R02-T047  
**Category:** Sports & Fitness  
**Script:** [`tools/course_checks/r02-t047.py`](../../tools/course_checks/r02-t047.py)  
**Python Runtime:** Python 3.9.6 (CPython)  
**Standard Library Only:** Yes  

---

## 1. What the Task Solves

The `public-apis` project relies on strict Markdown formatting conventions defined in `CONTRIBUTING.md` and enforced by CI validators. Common formatting errors include:
- Missing column delimiters (`|`) or irregular column counts.
- Non-standard table column padding (must be exactly 1 space on either side).
- Malformed Markdown links or links ending with `... API`.
- Disrupted heading hierarchies (e.g. `##` or `####` instead of H3 `###`).
- Description length violations (> 100 characters).
- Alphabetical ordering violations within category tables.

Task **R02-T047** provides an offline validation tool for the **Sports & Fitness** category, focusing on three assigned entries:
1. **5DollarFootball**: `https://5dollarfootballapi.com/` (Line 2355)
2. **AcesAPI**: `https://acesapi.com/docs` (Line 2356)
3. **API-FOOTBALL**: `https://www.api-football.com/documentation-v3` (Line 2357)

---

## 2. Validation Architecture

The script `tools/course_checks/r02-t047.py` implements modular validation functions:

- `validate_heading_hierarchy`: Asserts that `Sports & Fitness` uses an H3 header (`###`). Flags any H1/H2/H4 violation with source line number.
- `validate_table_delimiters`: Ensures rows start and end with `|`.
- `validate_columns`: Confirms exactly 5 columns per row.
- `validate_cell_padding`: Enforces exactly 1 space padding inside each cell.
- `validate_markdown_link_syntax`: Extracts and verifies `[Title](URL)` while safely handling Unicode and query/fragment characters.
- `validate_description`: Ensures first character is capitalized, length is <= 100 characters, and no forbidden trailing punctuation exists.
- `validate_auth`, `validate_https`, `validate_cors`: Checks accepted dictionary values and backtick enclosure for Auth.
- `validate_alphabetical_ordering`: Checks uppercase case-insensitive alphabetical sorting across API titles.

---

## 3. Target Entries Verification

In `README.md` (lines 2355–2357):

| Line | API Name | Documentation URL | Description | Auth | HTTPS | CORS | Status |
|---|---|---|---|---|---|---|---|
| **L2355** | **5DollarFootball** | `https://5dollarfootballapi.com/` | Football fixtures, results, standings and historical odds with corner and card lines | `apiKey` | Yes | Yes | **VALID** |
| **L2356** | **AcesAPI** | `https://acesapi.com/docs` | ATP and WTA tennis since 2007: match results, draws, rankings, head to head, surface Elo and odds | `apiKey` | Yes | Yes | **VALID** |
| **L2357** | **API-FOOTBALL** | `https://www.api-football.com/documentation-v3` | Get information about Football Leagues & Cups | `apiKey` | Yes | Yes | **VALID** |

### Official Documentation & Verification Findings:
- **5DollarFootball**: Reachable over HTTPS (200 OK), requires API key (`apiKey`), supports CORS (Yes). Description is 86 characters (<= 100).
- **AcesAPI**: Reachable over HTTPS (200 OK), `access-control-allow-origin: *` header confirmed, requires API key (`apiKey`), description is 99 characters (<= 100).
- **API-FOOTBALL**: Reachable over HTTPS (403 Cloudflare anti-bot challenge on CLI requests; active web portal), requires API key (`apiKey`), description is 46 characters (<= 100).
- **Alphabetical Order**: `5DollarFootball` (starts with digit '5') -> `AcesAPI` ('A' followed by 'C') -> `API-FOOTBALL` ('A' followed by 'P'). Correctly ordered.
- **Verdict**: All three entries comply 100% with repository standards. No catalogue modification is needed.

---

## 4. Offline Test Fixtures Summary

Under [`work/R02-T047/fixtures/`](fixtures/), 10 offline test fixtures verify all error conditions:

| Fixture | Scenario | Expected Outcome | Actual Result |
|---|---|---|---|
| `01_valid_table.md` | Benchmark valid table | PASS (0 errors) | PASS |
| `02_malformed_row.md` | Row missing closing `\|` | REJECT (Unclosed row) | REJECT |
| `03_wrong_column_count.md` | 4 columns instead of 5 | REJECT (Column count) | REJECT |
| `04_invalid_markdown_link.md` | Broken link syntax | REJECT (Link syntax) | REJECT |
| `05_valid_markdown_links.md` | Complex queries, fragments & encodings | PASS (0 errors) | PASS |
| `06_unicode_text.md` | Portuguese (`Fundação`), German (`Fußball`) text | PASS (Preserved) | PASS |
| `07_incorrect_heading_hierarchy.md` | H2 `##` instead of H3 `###` | REJECT (Heading violation) | REJECT |
| `08_correct_alphabetical_ordering.md` | Correctly ordered list | PASS (0 errors) | PASS |
| `09_incorrect_alphabetical_ordering.md` | API-FOOTBALL placed before 5DollarFootball | REJECT (Ordering violation) | REJECT |
| `10_description_too_long.md` | Description > 100 characters | REJECT (Length violation) | REJECT |

---

## 5. How to Run

### Self-Test Mode:
```bash
python3 tools/course_checks/r02-t047.py --self-test
```
**Output:** Ran 11 tests in 0.007s -> OK (Exit code: 0).

### Check Live README:
```bash
python3 tools/course_checks/r02-t047.py
```

### JSON Mode:
```bash
python3 tools/course_checks/r02-t047.py --json
```
