# R02-T048: Access Requirements Verification — Authentication & Authorization

- **Student:** Gargi Sarkar (`2601010132`)
- **Task ID:** `R02-T048` (Task 4 of 5)
- **GitHub Issue:** [s-and-ai-ru-4/public-apis#14](https://github.com/s-and-ai-ru-4/public-apis/issues/14)
- **Target Section:** `### Authentication & Authorization` (`README.md#L340` on current `master`; `L303` at pinned commit `2676ca49`)
- **Tool:** [`tools/course_checks/r02-t048.py`](../../tools/course_checks/r02-t048.py) (Python 3 standard library only)

---

## 1. Selected Entries & Access Classification Matrix

| API | Line | URL | Auth | HTTPS | CORS | Registration | Payment Model | Authorization vs Authentication |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Auth0** | `343` | https://auth0.com | `` `apiKey` `` | `Yes` | `Yes` | **Required** (developer account & tenant) | **Freemium** (Free up to 25,000 MAUs; 22-day trial; credit card needed for custom domain; paid plans above 25k MAU / pro features) | Auth verifies identity (OIDC/OAuth 2.0); **Authorization** uses separate RBAC Roles, API Permissions, OAuth Scopes, and Client Grants |
| **GetOTP** | `345` | https://otp.dev/en/docs/ | `` `apiKey` `` | `Yes` | `No` | **Required** (signup at `dashboard.otp.dev/signup/`) | **30-Day Trial + Pay-Per-Use** (starting test balance, no card to start; production billed per message from \$0.005 Email/FlashCall, \$0.007 SMS) | `X-OTP-Key` header authenticates developer account for OTP delivery/verification; **no built-in end-user RBAC roles/scopes** (app-level authorization remains external) |
| **MojoAuth** | `346` | https://mojoauth.com | `` `apiKey` `` | `Yes` | `Yes` | **Required** (MojoAuth Dashboard project workspace) | **Freemium** (Free Launch plan up to 25,000 MAUs, no card required; Business Pro from \$150/mo for MFA/passkeys/SMS OTP; Enterprise custom) | `x-api-key` authenticates project calls; issues **signed JWTs** verifiable via JWKS (`/.well-known/jwks.json`), while resource authorization is enforced by host backend |

### Official Citations & Important Distinctions
1. **Free registration ≠ unrestricted free API usage:** All three APIs allow free developer signup, yet every provider enforces concrete production limits (MAU caps for Auth0/MojoAuth or finite 30-day test credits followed by per-message billing for GetOTP).
2. **Authentication ≠ Authorization:**
   - **Auth0:** `https://auth0.com/docs/api`, `https://auth0.com/docs/manage-users/access-control/rbac`, `https://auth0.com/pricing`
   - **GetOTP:** `https://otp.dev/en/docs/`, `https://otp.dev/en/docs/sms-otp/`, `https://otp.dev/en/pricing/`
   - **MojoAuth:** `https://mojoauth.com/docs/`, `https://mojoauth.com/pricing/`
3. **Credential Hygiene & Unavailable Resources:** No API keys, tokens, or credentials are saved in code or fixtures. When Python's standard `urllib` probe encountered a TLS EOF (`URLError`) on `https://otp.dev/en/docs/` (whereas HTTP/2 `curl -I` returned `200 OK`), the checker strictly labelled the live probe `UNVERIFIED` rather than `FREE` or `BROKEN` and did not remove or alter the link.
4. **Catalogue Preservation Verdict:** All three target rows in `README.md` (`L343`, `L345`, `L346`) already conform to `CONTRIBUTING.md` (`apiKey` auth, accurate HTTPS/CORS values, no trailing periods, descriptions ≤ 100 chars). Therefore, `README.md` was preserved untouched.

---

## 2. Offline Fixtures & Verification Evidence

- **Fixtures (`work/R02-T048/fixtures/` & `tools/course_checks/fixtures/r02-t048/`):**
  1. `01_valid_auth_entries.md` — Valid baseline entries matching schema and official access metadata.
  2. `02_auth_mismatch_free_claim.md` — Rejects misleading `"No"` auth and `"completely free unlimited"` claims.
  3. `03_unverified_resource_offline.md` — Verifies unknown/offline documentation entries become `UNVERIFIED` rather than free/broken, while rejecting unverified `Auth=No` assumptions.
  4. `04_auth_vs_authz_conflation.md` — Catches claims conflating OTP/passwordless authentication with built-in RBAC authorization.
  5. `05_https_scheme_and_cors_mismatch.md` — Detects `HTTPS`/`http://` mismatches and invalid `CORS` values.
  6. `06_malformed_table_row.md` — Reports exact line numbers for broken column counts and invalid `[Title](URL)` syntax.
  7. `07_description_policy_violation.md` — Enforces `CONTRIBUTING.md` 100-char limit and no trailing period.
  8. `08_missing_target_entry.md` — Flags omitted target APIs within the scoped category.
- **Self-Test Command:**
  ```bash
  python3 tools/course_checks/r02-t048.py --self-test
  ```
  Result: **10/10 tests PASS (exit code 0)**.
