=== R02-T049: Scoped Maintenance Pass Report (Entertainment) ===
Source: README.md (section line: 1170, header line: 1171)
Summary: checked=3, pass=2, fail=0, unverified=1

[UNVERIFIED | HOLD_UNVERIFIED] Anycrap (line 1173)
  BEFORE : URL=https://anycrap.shop/developers | Auth=`apiKey` | HTTPS=Yes | CORS=Yes
  AFTER  : URL=https://anycrap.shop/developers | Auth=`apiKey` | HTTPS=Yes | CORS=Yes (unchanged)
  FACTS  : docs=WAF_CHALLENGE_HTTP_403 | maintenance=UNVERIFIED (gated behind Cloudflare anti-bot challenge)
           - Documentation URL returned HTTP/2 403 (`Attention Required! | Cloudflare`) to non-browser clients.
           - Catalogue formatting complies with CONTRIBUTING.md (86-char description, no period, valid `apiKey` backticks).
  AVOIDED ASSUMPTIONS:
           - Did not assume the API is dead/broken solely from a Cloudflare 403 challenge.
           - Did not assume `CORS` or `Auth` changed without readable first-party developer documentation.
           - Did not equate website domain TLS presence with unrestricted API access.
  RECOMMENDATIONS:
           - Retain entry unchanged (`apiKey`, HTTPS=Yes, CORS=Yes) until manual browser inspection confirms any change.
           - Never remove or overwrite the link based solely on an automated 403 anti-bot response.
  EVIDENCE: https://anycrap.shop/developers
  LIVE PROBE (https://anycrap.shop/developers): OK_HTTP_2XX (HTTP 200, ACAO=none) - Live GET returned HTTP 200.

[PASS | KEEP_VERIFIED] Bucketlist Dream of the Day (line 1174)
  BEFORE : URL=https://bucketlist.nl/samenwerken?lang=en#droom-van-de-dag | Auth=No | HTTPS=Yes | CORS=Yes
  AFTER  : URL=https://bucketlist.nl/samenwerken?lang=en#droom-van-de-dag | Auth=No | HTTPS=Yes | CORS=Yes (unchanged)
  FACTS  : docs=AVAILABLE_HTTP_200 | maintenance=ACTIVE (daily rotating JSON API + published OpenAPI 3.1.0 spec)
           - Documentation section `#droom-van-de-dag` reachable at HTTP 200 on bucketlist.nl/samenwerken?lang=en.
           - OpenAPI 3.1.0 spec (`/brand/droom-van-de-dag.openapi.json`) states `security: []` (no authentication) and CORS enabled.
           - JSON API `/api/droom-van-de-dag?scope=nederland&lang=en` returned HTTP 200 `application/json` and `access-control-allow-origin: *`.
  AVOIDED ASSUMPTIONS:
           - Did not rely only on the HTML docs page returning 200; directly verified the JSON API endpoint and OpenAPI spec.
           - Did not infer CORS from HTTPS; explicitly confirmed `access-control-allow-origin: *` on `/api/droom-van-de-dag`.
  RECOMMENDATIONS:
           - No README correction required: existing fields (`No`, `Yes`, `Yes`) and URL fragment `#droom-van-de-dag` match live behavior.
  EVIDENCE: https://bucketlist.nl/samenwerken?lang=en#droom-van-de-dag, https://bucketlist.nl/brand/droom-van-de-dag.openapi.json, https://bucketlist.nl/api/droom-van-de-dag?scope=nederland&lang=en
  LIVE PROBE (https://bucketlist.nl/samenwerken?lang=en#droom-van-de-dag): OK_HTTP_2XX (HTTP 200, ACAO=none) - Live GET returned HTTP 200.
  LIVE PROBE (https://bucketlist.nl/api/droom-van-de-dag?scope=nederland&lang=en): OK_HTTP_2XX (HTTP 200, ACAO=*) - Live GET returned HTTP 200.

[PASS | RECOMMEND_CORS_UPDATE] chucknorris.io (line 1175)
  BEFORE : URL=https://api.chucknorris.io | Auth=No | HTTPS=Yes | CORS=Unknown
  AFTER  : URL=https://api.chucknorris.io | Auth=No | HTTPS=Yes | CORS=Yes (proposed changes: ['cors'])
  FACTS  : docs=AVAILABLE_HTTP_200 | maintenance=ACTIVE (JSON API responds 200 OK via Heroku/Cloudflare)
           - Documentation/root page `https://api.chucknorris.io` returned HTTP 200 HTML (`Chuck Norris Jokes Api`).
           - JSON endpoint `https://api.chucknorris.io/jokes/random` tested with `Origin: https://example.com` returned HTTP 200 JSON and `access-control-allow-origin: *`.
  AVOIDED ASSUMPTIONS:
           - Did not infer CORS support from HTTPS availability or the HTML landing page.
           - Verified actual CORS response header (`access-control-allow-origin: *`) directly on the `/jokes/random` JSON endpoint.
  RECOMMENDATIONS:
           - Line 1175: Optional evidence-backed correction: update `CORS` column from `Unknown` to `Yes` backed by `access-control-allow-origin: *`.
           - Keep `Auth=No`, `HTTPS=Yes`, description, and URL unchanged.
  EVIDENCE: https://api.chucknorris.io, https://api.chucknorris.io/jokes/random
  LIVE PROBE (https://api.chucknorris.io): OK_HTTP_2XX (HTTP 200, ACAO=*) - Live GET returned HTTP 200.
  LIVE PROBE (https://api.chucknorris.io/jokes/random): OK_HTTP_2XX (HTTP 200, ACAO=*) - Live GET returned HTTP 200.
