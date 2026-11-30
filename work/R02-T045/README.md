# R02-T045: Offline Music Catalogue Checker

**Task ID:** R02-T045  
**Coursework Category:** Music  
**Repository:** `public-apis`  
**Assigned Student Branch:** `student/2601010132`  
**Working Branch:** `R02-T045`  
**Tool Script:** [`tools/course_checks/r02-t045.py`](../../tools/course_checks/r02-t045.py)  
**Standard Library Only:** Yes (Python 3.8+ standard library, no external dependencies)  

---

## 1. What the Task Solves

The `public-apis` catalogue is a curated list of APIs maintained in `README.md`. Automated CI checks often rely on network calls to test documentation links, which can suffer from flaky network connections, transient HTTP rate limits, temporary DNS outages, or CI IP bans.

Task **R02-T045** provides a completely deterministic, offline Python checker focused on the `### Music` category and specifically three assigned API entries:
1. **7digital** (`https://docs.7digital.com/reference`)
2. **AI Mastering** (`https://aimastering.com/api_docs/`)
3. **Audiomack** (`https://www.audiomack.com/data-api/docs`)

It ensures syntax correctness, column count, valid title formatting, legal URL characters (including complex queries, percent-encodings, fragments, and parentheses), valid Auth/HTTPS/CORS options, and duplicate prevention—all strictly offline with zero network reliance.

---

## 2. The Three Selected APIs

In the repository `README.md` (around lines 2016–2018), the entries under test are:

| API | Line | Documentation URL | Description | Auth | HTTPS | CORS |
|---|---|---|---|---|---|---|
| **7digital** | 2016 | `https://docs.7digital.com/reference` | Api of Music store 7digital | `OAuth` | Yes | Unknown |
| **AI Mastering** | 2017 | `https://aimastering.com/api_docs/` | Automated Music Mastering | `apiKey` | Yes | Yes |
| **Audiomack** | 2018 | `https://www.audiomack.com/data-api/docs` | Api of the streaming music hub Audiomack | `OAuth` | Yes | Unknown |

### Catalogue Verification Notes:
* **7digital**: Documentation uses HTTPS (`https://docs.7digital.com/reference`), authentication requires `OAuth`. CORS is set to `Unknown` (unconfirmed browser support without server preflight headers).
* **AI Mastering**: Documentation uses HTTPS (`https://aimastering.com/api_docs/`), authentication requires API key (`apiKey`), CORS is `Yes` (confirmed `Access-Control-Allow-Origin: *` header).
* **Audiomack**: Documentation uses HTTPS (`https://www.audiomack.com/data-api/docs`), authentication uses `OAuth`, CORS is `Unknown`.
* **Conclusion**: All three entries are syntactically and semantically valid per `CONTRIBUTING.md`. No speculative edits or deletions are required.

---

## 3. How the Checker Works

The checker script `tools/course_checks/r02-t045.py` operates as follows:
1. **Source Loading**: Reads the target Markdown file (default: repository `README.md`).
2. **Category Scoping**: Dynamically searches for `### Music` (ignoring line number drift) and terminates at the next category header (`### News`). It does not mistakenly parse entries from other categories.
3. **Header & Delimiter Recognition**: Validates that the table header (`API | Description | Auth | HTTPS | CORS`) and Markdown delimiter row exist.
4. **Row Parsing**: Extracts each row while tracking exact 1-based source line numbers.
5. **Validation Pipeline**: Dispatches each cell to specialized validator functions.
6. **Reporting**: Outputs structured plain text or JSON with deterministic exit codes (`0` for PASS, `1` for FAIL).

---

## 4. Parser and Validation Design

The validation pipeline implements separate, modular functions according to repository rules:

* **`validate_table_structure`**: Verifies that each row opens and closes with `|`.
* **`validate_columns`**: Asserts exactly 5 table columns (`API`, `Description`, `Auth`, `HTTPS`, `CORS`).
* **`validate_api_name`**: Ensures the title is formatted as a Markdown link `[Title](URL)` and does not end with `... API` (case-insensitive).
* **`validate_doc_url`**:
  * Enforces `http` or `https` schemes with non-empty hostnames.
  * Rejects unencoded whitespace and unescaped pipes `|`.
  * Checks that if `HTTPS` is marked `Yes`, the scheme must be `https://` (flagging HTTP instead of HTTPS).
  * Accepts unusual but legal URL characters: query parameters (`?k=v&b=1`), URL fragments (`#section`), percent-encoded strings (`%20`), balanced parentheses (`(v1)`), and trailing slashes (`/`).
* **`validate_description`**:
  * Asserts length is at most 100 characters.
  * Requires the first character to be capitalized.
  * Rejects forbidden trailing punctuation (periods, commas, etc.).
* **`validate_auth`**:
  * Accepts only `OAuth`, `apiKey`, `X-Mashape-Key`, `No`, and `User-Agent`.
  * If not `No`, mandates single backtick enclosure (e.g., `` `OAuth` ``).
* **`validate_https`**: Accepts only `Yes` or `No`.
* **`validate_cors`**: Accepts only `Yes`, `No`, or `Unknown`.
* **`validate_duplicate_selected`**: Flags any duplicate instances of the selected APIs within the category table.

---

## 5. How Source Line Numbers are Preserved

When reading the input file, the parser preserves line indexing:
```python
lines = markdown_text.splitlines()
# lines[idx] corresponds to source line number (idx + 1)
```
When errors or warnings are generated, they are tagged with `(L<line_number>)` format (e.g., `(L2016)`), pinpointing the exact line in `README.md`.

---

## 6. Fixture Structure

The offline test suite uses 9 focused fixtures under `work/R02-T045/fixtures/`:

| Fixture File | Scenario | Purpose | Expected Outcome |
|---|---|---|---|
| `01_valid_music.md` | Valid 3 Entries | Benchmark valid category table | PASS (3 valid entries, 0 errors) |
| `02_malformed_table.md` | Malformed Row | Row missing closing pipe delimiter | REJECT (`Row must end with '\|'`) |
| `03_missing_column.md` | Missing Columns | Rows with only 4 columns | REJECT (`must have exactly 5 columns`) |
| `04_invalid_auth.md` | Invalid Auth | Bad option (`BearerToken`), unquoted `apiKey` | REJECT (`Invalid Auth option`, `not enclosed in backticks`) |
| `05_invalid_https_cors.md` | Invalid HTTPS/CORS | Non-standard values (`Maybe`, `True`, `Disallowed`) | REJECT (`Invalid HTTPS option`, `Invalid CORS option`) |
| `06_duplicate_entry.md` | Duplicate Entry | `7digital` defined on multiple rows | REJECT (`Duplicate selected entry '7digital'`) |
| `07_invalid_url.md` | Invalid URLs | HTTP with HTTPS=Yes, `ftp://`, spaces in URL | REJECT (scheme error, unencoded whitespace) |
| `08_unusual_url.md` | Unusual URL Characters | Queries (`?q=1&v=2`), fragments (`#hash`), `%20`, `()` | PASS (all legal unusual characters accepted) |
| `09_empty_or_missing_category.md` | Missing Category | `### Music` header missing from document | REJECT (`Category 'Music' not found`) |

---

## 7. How Offline Operation is Guaranteed

Offline execution is mathematically guaranteed during self-tests using a Python context manager `network_disabled()`:
```python
@contextlib.contextmanager
def network_disabled():
    def refuse(*args, **kwargs):
        raise NetworkDisabled("Network access attempted during offline check")
    saved = (socket.socket.connect, socket.socket.connect_ex,
             socket.create_connection, socket.getaddrinfo, socket.gethostbyname)
    socket.socket.connect = refuse
    socket.socket.connect_ex = refuse
    socket.create_connection = refuse
    socket.getaddrinfo = refuse
    socket.gethostbyname = refuse
    try:
        yield
    finally:
        ...
```
Any accidental attempt to create a network socket or perform a DNS lookup immediately raises `NetworkDisabled` and causes the test suite to fail. The unit test `test_network_guard_active` explicitly verifies that this guard is active.

---

## 8. How to Run the Checker

### Normal Execution (Validating repository README.md):
```bash
python3 tools/course_checks/r02-t045.py
```

### JSON Output Mode:
```bash
python3 tools/course_checks/r02-t045.py --json
```

### Checking a Custom File:
```bash
python3 tools/course_checks/r02-t045.py --readme work/R02-T045/fixtures/01_valid_music.md
```

### Optional Live Informational Probe (Internet Required):
```bash
python3 tools/course_checks/r02-t045.py --live --timeout 5
```
*(Live mode is strictly optional and informational; network errors produce warnings and never delete catalogue entries.)*

---

## 9. How to Execute Self-Tests

Execute the complete offline test suite:
```bash
python3 tools/course_checks/r02-t045.py --self-test
```

**Expected output:**
```
[*] Running R02-T045 offline self-tests with network disabled...
test_01_valid_music_fixture (__main__.OfflineTestSuite) ... ok
test_02_malformed_table_fixture (__main__.OfflineTestSuite) ... ok
test_03_missing_column_fixture (__main__.OfflineTestSuite) ... ok
test_04_invalid_auth_fixture (__main__.OfflineTestSuite) ... ok
test_05_invalid_https_cors_fixture (__main__.OfflineTestSuite) ... ok
test_06_duplicate_entry_fixture (__main__.OfflineTestSuite) ... ok
test_07_invalid_url_fixture (__main__.OfflineTestSuite) ... ok
test_08_unusual_url_fixture (__main__.OfflineTestSuite) ... ok
test_09_empty_or_missing_category_fixture (__main__.OfflineTestSuite) ... ok
test_live_readme_selection (__main__.OfflineTestSuite) ... ok
test_network_guard_active (__main__.OfflineTestSuite) ... ok

----------------------------------------------------------------------
Ran 11 tests in 0.011s

OK
```
Exit code is `0` when all assertions pass, and non-zero (`1`) if any test fails.

---

## 10. Known Limitations

1. **Category Scope**: The checker is scoped strictly to the `### Music` category to isolate validation. It does not validate syntax of unrelated sections (e.g. `### Anime`, `### Vehicle`).
2. **Offline CORS Verification**: Without network access to retrieve live CORS headers (`Access-Control-Allow-Origin`), offline validation checks against schema rules (`Yes`, `No`, `Unknown`) but does not speculate on unknown live endpoints.
