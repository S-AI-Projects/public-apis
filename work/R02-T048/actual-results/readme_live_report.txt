=== R02-T048: Access Requirements Report (Authentication & Authorization) ===
Source: README.md (section line: 340, header line: 341)
Summary: parsed=3, pass=2, fail=0, unverified=1, credential_saved=False

[PASS | VERIFIED] Auth0 (line 343) -> https://auth0.com
  Catalogue fields: Auth=`apiKey` | HTTPS=Yes | CORS=Yes
  A. Authentication : API key / Client credentials / OAuth 2.0 Bearer Token
  B. Registration   : REQUIRED
  C. Payment        : FREEMIUM_WITH_PAID_TIERS (free_signup==unrestricted_usage: False)
  D. Environment    : Provisioned Auth0 cloud tenant domain (https://{yourDomain}/); Registered Application Client ID / Client Secret and allowed callback/CORS origins; Optional custom domain DNS verification (requires credit card verification on Free tier); HTTPS required for production callbacks and API traffic
  E. Authorization  : RBAC_SCOPES_PERMISSIONS — Authentication verifies user or client identity (OIDC/OAuth 2.0 login); Authorization is configured separately via API Permissions, Roles (RBAC), OAuth Scopes (e.g. openid, profile, email, custom API scopes), Client Grants, and Actions.
  Citations         : https://auth0.com, https://auth0.com/pricing, https://auth0.com/docs/api, https://auth0.com/docs/manage-users/access-control/rbac
  Live Probe        : VERIFIED (HEAD 200 - Live HEAD succeeded with HTTP 200.)

[UNVERIFIED | UNVERIFIED] GetOTP (line 345) -> https://otp.dev/en/docs/
  Catalogue fields: Auth=`apiKey` | HTTPS=Yes | CORS=No
  A. Authentication : API key (Custom HTTP Header)
  B. Registration   : REQUIRED
  C. Payment        : FREE_TRIAL_PLUS_PAY_PER_USE (free_signup==unrestricted_usage: False)
  D. Environment    : HTTPS REST calls to https://api.otp.dev/v1 with Accept/Content-Type application/json; Approved verification template containing `{code}` placeholder and registered sender ID; Channel configuration (SMS, WhatsApp, Telegram, Viber, Voice, or Email) and E.164 phone format; Server-side execution recommended (CORS marked No; protects secret X-OTP-Key)
  E. Authorization  : ACCOUNT_SCOPED_API_KEY — The X-OTP-Key authenticates the calling developer account to send/verify OTPs and manage account templates/webhooks; GetOTP does not provide end-user RBAC roles or fine-grained OAuth scopes—role authorization remains in the caller's app.
  Citations         : https://otp.dev/en/docs/, https://otp.dev/en/docs/sms-otp/, https://otp.dev/en/pricing/
  Live Probe        : UNVERIFIED (HEAD None - Probe incomplete (URLError); resource labelled UNVERIFIED (not removed or assumed free).)

[PASS | VERIFIED] MojoAuth (line 346) -> https://mojoauth.com
  Catalogue fields: Auth=`apiKey` | HTTPS=Yes | CORS=Yes
  A. Authentication : API key (x-api-key header) + Signed JWT validation
  B. Registration   : REQUIRED
  C. Payment        : FREEMIUM_WITH_PAID_TIERS (free_signup==unrestricted_usage: False)
  D. Environment    : MojoAuth project workspace with configured redirect URLs and allowed origins (CORS Yes); Backend storage of secret credentials (keep API secret out of public browser bundles); HTTPS connectivity to https://api.mojoauth.com and JWKS verification support; Optional official client/server SDKs (Node.js, Python, Go, PHP, React)
  E. Authorization  : SIGNED_JWT_APP_ENFORCED — Authentication confirms passwordless user identity (OTP, Magic Link, Passkey) and apiKey authorizes the project calling MojoAuth; MojoAuth issues signed JWTs, while application-level resource permissions and roles are enforced by the host backend.
  Citations         : https://mojoauth.com, https://mojoauth.com/pricing/, https://mojoauth.com/docs/
  Live Probe        : VERIFIED (HEAD 200 - Live HEAD succeeded with HTTP 200.)
