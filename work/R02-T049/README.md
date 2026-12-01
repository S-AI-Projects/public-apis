# R02-T049: Repeatable Maintenance Pass — Entertainment

- **Student:** Gargi Sarkar (`2601010132`)
- **Task ID:** `R02-T049` (Task 5 of 5)
- **GitHub Issue:** [s-and-ai-ru-4/public-apis#15](https://github.com/s-and-ai-ru-4/public-apis/issues/15)
- **Target Section:** `### Entertainment` (`README.md#L1170` on current `master`, `L1029` at pinned commit `2676ca49`)
- **Maintenance Tool:** [`tools/course_checks/r02-t049.py`](../../tools/course_checks/r02-t049.py) (Python 3 standard library only)

---

## 1. Before-and-After Metadata Comparison & Verification Decisions

| Entry | Line (`master` / pinned) | BEFORE (`README.md`) | Observed First-Party Facts | Manual Decision | Proposed AFTER Metadata | Supporting Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Anycrap** | `1173` / `1032` | `https://anycrap.shop/developers` \| `` `apiKey` `` \| `Yes` \| `Yes` | Automated `curl` returns `HTTP/2 403` (`Attention Required! | Cloudflare`); row passes schema, URL format, 86-char description rule. | `HOLD_UNVERIFIED` | **Unchanged** (`` `apiKey` `` \| `Yes` \| `Yes`) — do not remove solely on Cloudflare 403. | `https://anycrap.shop/developers` (HTTP 403 Cloudflare challenge) |
| **Bucketlist Dream of the Day** | `1174` / `1033` | `https://bucketlist.nl/samenwerken?lang=en#droom-van-de-dag` \| `No` \| `Yes` \| `Yes` | Docs return `HTTP/2 200`; OpenAPI 3.1.0 confirms `security: []`; JSON endpoint returns `HTTP/2 200` `application/json` + `access-control-allow-origin: *`. | `KEEP_VERIFIED` | **Unchanged** (`No` \| `Yes` \| `Yes`) — fragment `#droom-van-de-dag` and metadata match live API. | `https://bucketlist.nl/samenwerken?lang=en#droom-van-de-dag`, `https://bucketlist.nl/brand/droom-van-de-dag.openapi.json`, `https://bucketlist.nl/api/droom-van-de-dag?scope=nederland&lang=en` |
| **chucknorris.io** | `1175` / `1034` | `https://api.chucknorris.io` \| `No` \| `Yes` \| `Unknown` | Landing page returns `HTTP/2 200`; live endpoint `/jokes/random` with `Origin: https://example.com` returns `HTTP/2 200` JSON + `access-control-allow-origin: *`. | `RECOMMEND_CORS_UPDATE` | **CORS:** `Unknown` → `Yes` (`No` \| `Yes` \| `Yes`). `README.md` preserved unmodified on tooling branch. | `https://api.chucknorris.io`, `https://api.chucknorris.io/jokes/random` |

### Key Separation Principles Observed
- **Observed facts vs assumptions:** Live CORS verification was tested directly against JSON API endpoints (`/api/droom-van-de-dag` and `/jokes/random`), not guessed from HTTPS availability or HTML pages.
- **Automated 403 safety:** `Anycrap` receives Cloudflare `HTTP 403`; the maintenance pass labels it `UNVERIFIED` (`HOLD_UNVERIFIED`) rather than deleting or marking it dead.

---

## 2. Offline Fixtures & Reproduction

- **Self-Test Command:**
  ```bash
  python3 tools/course_checks/r02-t049.py --self-test
  ```
  Verified **10/10 offline tests pass (exit code 0)** covering valid schema preservation, URL/scheme errors, malformed table rows, invalid `Auth`/`HTTPS`/`CORS` values, description limits, missing targets, duplicate entries, missing sections, deterministic JSON output, and WAF/network fallback handling.
- **Evidence Directory:** `work/R02-T049/` (`fixtures/`, `expected-results/`, `actual-results/`, `environment.txt`, `README.md`).
