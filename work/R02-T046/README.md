# R02-T046: Classify Failures Correctly — Dictionaries

**Student:** Gargi Sarkar (2601010132)  
**Task ID:** R02-T046  
**Category:** Dictionaries  
**Target Repository:** `public-apis`  
**Tool Script:** [`tools/course_checks/r02-t046.py`](../../tools/course_checks/r02-t046.py)  
**Runtime:** Python 3.9.6 (CPython) on macOS-27.2.1-arm64-arm-64bit  
**Dependencies:** Python standard library only  

---

## 1. What the Task Solves

Automated link checkers in public-apis often suffer from false positives: flagging an API as "broken" or "missing" simply because a server blocks `HEAD` requests (HTTP 405/501), blocks non-browser bots with a Cloudflare WAF challenge (HTTP 403), rate-limits excessive queries (HTTP 429), or encounters a temporary DNS/timeout hiccup.

Task **R02-T046** builds an intelligent HTTP response and failure classification tool for the **Dictionaries** category. It reliably distinguishes true 404 missing resources from active endpoints requiring authentication, WAF challenges, rate limits, or `GET` fallbacks.

### Golden Rules Implemented:
1. **Never remove for 403 Forbidden**: Access controls or Cloudflare challenges confirm the resource exists and is hosted.
2. **Never remove for 429 Rate Limited**: Rate limiting confirms the API is live and protecting its quota.
3. **Never remove for Timeout or DNS Failure**: Transient network anomalies do not indicate a defunct API.
4. **Always attempt GET fallback**: If `HEAD` returns 405 (Method Not Allowed) or 501 (Not Implemented), immediately try `GET`. If `GET` returns 200, classify as `SUCCESS_GET_FALLBACK`.
5. **Only propose removal on human confirmation of 404/410**: Single automated failures never trigger catalogue deletion.

---

## 2. Selected Dictionary APIs Under Test

In `README.md` (Lines 1017–1019), the three assigned entries are:

| Line | API Name | Documentation URL | Auth | HTTPS | CORS |
|---|---|---|---|---|---|
| **L1017** | **Chinese Character Web** | `http://ccdb.hemiola.com/` | `No` | `No` | `No` |
| **L1018** | **Chinese Text Project** | `https://ctext.org/tools/api` | `No` | `Yes` | `Unknown` |
| **L1019** | **Collins** | `https://api.collinsdictionary.com/api/v1/documentation/html/` | `apiKey` | `Yes` | `Unknown` |

---

## 3. Failure Classification Taxonomy

| Code / State | Classification | Description | Action Recommendation |
|---|---|---|---|
| HTTP 200 | `SUCCESS` | Normal active endpoint reached via `HEAD` | `KEEP (active)` |
| HTTP 403 | `FORBIDDEN` | WAF/anti-bot protection or access restriction | `KEEP (access requirement/WAF)` |
| HTTP 404 / 410 | `MISSING_RESOURCE` | Resource not found | `MANUAL_REVIEW (verify before removal)` |
| HTTP 429 | `RATE_LIMITED` | Transient rate limiting triggered | `KEEP (transient rate limit)` |
| HEAD 405/501 -> GET 200 | `SUCCESS_GET_FALLBACK` | Server forbids `HEAD` but accepts `GET` | `KEEP (active, responds to GET)` |
| Socket / HTTP Timeout | `TIMEOUT` | Request timed out (slow server or network) | `KEEP (transient timeout)` |
| DNS / gaierror | `DNS_FAILURE` | Domain failed to resolve | `KEEP (transient DNS issue)` |
| HTTP 5xx / other | `OTHER_HTTP_ERROR` | Server error | `KEEP (transient server error)` |
| Connection Refused / Reset | `NETWORK_ERROR` | TCP transport failure | `KEEP (network error)` |

---

## 4. How the Checker and HEAD/GET Fallback Work

1. **Extraction**: `extract_dictionary_entries()` parses `README.md`, locates `### Dictionaries`, identifies the table header, and extracts the 3 target entries with their exact 1-based source line numbers (`(L1017)`, `(L1018)`, `(L1019)`).
2. **HEAD First**: The checker initiates an HTTP `HEAD` request with standard browser headers (`User-Agent`).
3. **GET Fallback**:
   - If the server replies with `405 Method Not Allowed` or `501 Not Implemented`, many web frameworks (e.g. Flask, Express, Django) or CDNs reject `HEAD` by design.
   - The checker intercepts this and re-issues a single `GET` request.
   - If the `GET` request yields HTTP 200, the entry is classified as `SUCCESS_GET_FALLBACK`.
4. **Classification & Action**: The response is mapped into the strict taxonomy with a deterministic action recommendation.

---

## 5. Offline Fixtures and Self-Test

Under [`work/R02-T046/fixtures/`](fixtures/), 9 mock scenarios cover all required conditions:
- `scenario_01_http_200.json`: 200 -> `SUCCESS`
- `scenario_02_http_403.json`: 403 -> `FORBIDDEN`
- `scenario_03_http_404.json`: 404 -> `MISSING_RESOURCE`
- `scenario_04_http_429.json`: 429 -> `RATE_LIMITED`
- `scenario_05_head_405_get_200.json`: 405+200 -> `SUCCESS_GET_FALLBACK`
- `scenario_06_timeout.json`: Timeout -> `TIMEOUT`
- `scenario_07_dns_failure.json`: DNS failure -> `DNS_FAILURE`
- `scenario_08_other_http_error.json`: 500 -> `OTHER_HTTP_ERROR`
- `scenario_09_network_error.json`: Connection refused -> `NETWORK_ERROR`

### Running Self-Tests:
```bash
python3 tools/course_checks/r02-t046.py --self-test
```
During self-tests, `network_disabled()` replaces socket and DNS functions with an interceptor, mathematically guaranteeing 0 external network requests.
**Result:** 12/12 unit tests pass in 0.007s with exit code 0.

---

## 6. Live Check Results

Running the live check against the repository `README.md`:
```bash
python3 tools/course_checks/r02-t046.py --live
```

**Actual Findings:**
1. **Chinese Character Web** (L1017, `http://ccdb.hemiola.com/`):
   - Status: HTTP 200 via `HEAD`
   - Classification: `SUCCESS`
   - Action: `KEEP (active)`
2. **Chinese Text Project** (L1018, `https://ctext.org/tools/api`):
   - Status: HTTP 200 via `HEAD`
   - Classification: `SUCCESS`
   - Action: `KEEP (active)`
3. **Collins** (L1019, `https://api.collinsdictionary.com/api/v1/documentation/html/`):
   - Status: HTTP 403 via `HEAD` (Cloudflare Bot Management Challenge: `cf-mitigated: challenge`)
   - Classification: `FORBIDDEN`
   - Action: `KEEP (do not remove for 403; access requirement/WAF)`

---

## 7. README Catalogue Verdict

All 3 assigned entries are active and properly documented. The 403 response for Collins is caused by Cloudflare's browser challenge for bot traffic; the portal itself requires an API key (`apiKey`), matching the README metadata. No link removal or table modification is warranted. `README.md` is preserved as-is.
