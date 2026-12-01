#!/usr/bin/env python3
"""R02-T048 - Access Requirements Checker: Authentication & Authorization.

Self-contained Python 3 checker (standard library only) scoped to the
`### Authentication & Authorization` section of `README.md` for three assigned entries:
  1. Auth0: https://auth0.com
  2. GetOTP: https://otp.dev/en/docs/
  3. MojoAuth: https://mojoauth.com

Distinguishes five access-requirement dimensions with official source citations:
  A. Authentication (API key / OAuth / Username-Password / No / Unverified)
  B. Registration (Required / Optional / Unverified)
  C. Payment (Free tier / Free trial / Pay-per-use / Paid upgrades; never equates
     free registration with unrestricted free API usage)
  D. Environment requirements (Tenant/domain, headers/base URLs, templates, TLS, SDKs)
  E. Authorization (Scopes, RBAC, permissions, JWT claims vs caller API authentication)

Rules enforced:
  - Preserves original 1-based README source line numbers.
  - No credentials, tokens, or secrets are stored.
  - Unavailable or failing live probes are labelled UNVERIFIED (never free or broken).
  - Supports `--self-test` mode whose failing assertions exit with a non-zero code.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import re
import ssl
import sys
import unittest
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

TASK_ID = "R02-T048"
TARGET_SECTION = "Authentication & Authorization"
DEFAULT_README = Path("README.md")
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "r02-t048"

VALID_AUTH_VALUES = ("OAuth", "apiKey", "X-Mashape-Key", "No", "User-Agent")
VALID_HTTPS_VALUES = ("Yes", "No")
VALID_CORS_VALUES = ("Yes", "No", "Unknown")
MAX_DESCRIPTION_LENGTH = 100

ROW_LINK_RE = re.compile(r"^\[(?P<title>[^\]]+)\]\((?P<url>[^)]+)\)$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
SEPARATOR_CELL_RE = re.compile(r"^:?-{3,}:?$")

# Patterns that wrongly conflate free signup/trial with unrestricted free usage.
MISLEADING_FREE_RE = re.compile(
    r"\b(completely free|100% free|unlimited free|free forever without limits|no limits|unrestricted free)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class AccessProfile:
    """Verified official access requirements profile across A-E dimensions."""

    api_name: str
    documented_url: str
    expected_auth: str
    expected_https: str
    expected_cors: str
    authentication_type: str
    authentication_mechanism: str
    registration_requirement: str
    registration_detail: str
    payment_model: str
    free_tier_or_trial: str
    paid_plans_and_limits: str
    free_registration_equals_unrestricted_usage: bool
    environment_requirements: List[str]
    authorization_model: str
    authorization_distinct_from_auth: str
    official_citations: List[str]
    verification_status: str = "VERIFIED"
    credential_saved: bool = False


VERIFIED_PROFILES: Dict[str, AccessProfile] = {
    "Auth0": AccessProfile(
        api_name="Auth0",
        documented_url="https://auth0.com",
        expected_auth="apiKey",
        expected_https="Yes",
        expected_cors="Yes",
        authentication_type="API key / Client credentials / OAuth 2.0 Bearer Token",
        authentication_mechanism=(
            "Calls to Management API require an OAuth 2.0 Bearer access token obtained "
            "using application Client ID and Client Secret (`apiKey`/client credentials); "
            "Authentication API handles end-user login via OAuth 2.0 / OIDC / SAML."
        ),
        registration_requirement="REQUIRED",
        registration_detail=(
            "Developer/organization account and Auth0 tenant registration required via auth0.com "
            "before obtaining a domain, Client ID, Client Secret, or Management API token."
        ),
        payment_model="FREEMIUM_WITH_PAID_TIERS",
        free_tier_or_trial=(
            "Free forever developer plan up to 25,000 Monthly Active Users (MAUs), plus 22-day trial; "
            "custom domain on Free plan requires credit card verification."
        ),
        paid_plans_and_limits=(
            "Paid B2C/B2B plans (Essentials, Professional, Enterprise) required beyond 25,000 MAUs "
            "or for advanced MFA, extended log streaming, higher rate limits, and advanced RBAC."
        ),
        free_registration_equals_unrestricted_usage=False,
        environment_requirements=[
            "Provisioned Auth0 cloud tenant domain (https://{yourDomain}/)",
            "Registered Application Client ID / Client Secret and allowed callback/CORS origins",
            "Optional custom domain DNS verification (requires credit card verification on Free tier)",
            "HTTPS required for production callbacks and API traffic",
        ],
        authorization_model="RBAC_SCOPES_PERMISSIONS",
        authorization_distinct_from_auth=(
            "Authentication verifies user or client identity (OIDC/OAuth 2.0 login); "
            "Authorization is configured separately via API Permissions, Roles (RBAC), "
            "OAuth Scopes (e.g. openid, profile, email, custom API scopes), Client Grants, and Actions."
        ),
        official_citations=[
            "https://auth0.com",
            "https://auth0.com/pricing",
            "https://auth0.com/docs/api",
            "https://auth0.com/docs/manage-users/access-control/rbac",
        ],
    ),
    "GetOTP": AccessProfile(
        api_name="GetOTP",
        documented_url="https://otp.dev/en/docs/",
        expected_auth="apiKey",
        expected_https="Yes",
        expected_cors="No",
        authentication_type="API key (Custom HTTP Header)",
        authentication_mechanism=(
            "Server-side REST requests to https://api.otp.dev/v1 require a secret account "
            "API key passed in the custom HTTP header `X-OTP-Key: {YOUR_API_KEY}`."
        ),
        registration_requirement="REQUIRED",
        registration_detail=(
            "Account signup at https://dashboard.otp.dev/signup/ is required to generate an "
            "X-OTP-Key, configure sender channels, and create message templates."
        ),
        payment_model="FREE_TRIAL_PLUS_PAY_PER_USE",
        free_tier_or_trial=(
            "30-day free trial with a starting test balance (no credit card required to start); "
            "no perpetual unlimited free production tier."
        ),
        paid_plans_and_limits=(
            "Pay-per-use billing per verification sent depending on channel and destination country "
            "(e.g., Email/FlashCall from $0.005, SMS from $0.007; custom SMS sender ID registration "
            "may carry country-specific fees)."
        ),
        free_registration_equals_unrestricted_usage=False,
        environment_requirements=[
            "HTTPS REST calls to https://api.otp.dev/v1 with Accept/Content-Type application/json",
            "Approved verification template containing `{code}` placeholder and registered sender ID",
            "Channel configuration (SMS, WhatsApp, Telegram, Viber, Voice, or Email) and E.164 phone format",
            "Server-side execution recommended (CORS marked No; protects secret X-OTP-Key)",
        ],
        authorization_model="ACCOUNT_SCOPED_API_KEY",
        authorization_distinct_from_auth=(
            "The X-OTP-Key authenticates the calling developer account to send/verify OTPs "
            "and manage account templates/webhooks; GetOTP does not provide end-user RBAC "
            "roles or fine-grained OAuth scopes—role authorization remains in the caller's app."
        ),
        official_citations=[
            "https://otp.dev/en/docs/",
            "https://otp.dev/en/docs/sms-otp/",
            "https://otp.dev/en/pricing/",
        ],
    ),
    "MojoAuth": AccessProfile(
        api_name="MojoAuth",
        documented_url="https://mojoauth.com",
        expected_auth="apiKey",
        expected_https="Yes",
        expected_cors="Yes",
        authentication_type="API key (x-api-key header) + Signed JWT validation",
        authentication_mechanism=(
            "API calls to https://api.mojoauth.com authenticate via the HTTP header "
            "`x-api-key: <API_KEY>` (and secret key for server-side operations); authenticated "
            "user sessions return signed JWTs verifiable against `/.well-known/jwks.json`."
        ),
        registration_requirement="REQUIRED",
        registration_detail=(
            "Developer registration in the MojoAuth Dashboard (https://mojoauth.com) is required "
            "to create a project workspace and generate project API credentials."
        ),
        payment_model="FREEMIUM_WITH_PAID_TIERS",
        free_tier_or_trial=(
            "Free Launch plan up to 25,000 Monthly Active Users (MAUs) with no credit card required "
            "(covers magic links, Email OTP, and social login)."
        ),
        paid_plans_and_limits=(
            "Business Pro plan starts at $150/month (scaling by MAU tier) to unlock passkeys, "
            "SMS/WhatsApp OTP, and advanced MFA; Enterprise offers custom pricing and private cloud."
        ),
        free_registration_equals_unrestricted_usage=False,
        environment_requirements=[
            "MojoAuth project workspace with configured redirect URLs and allowed origins (CORS Yes)",
            "Backend storage of secret credentials (keep API secret out of public browser bundles)",
            "HTTPS connectivity to https://api.mojoauth.com and JWKS verification support",
            "Optional official client/server SDKs (Node.js, Python, Go, PHP, React)",
        ],
        authorization_model="SIGNED_JWT_APP_ENFORCED",
        authorization_distinct_from_auth=(
            "Authentication confirms passwordless user identity (OTP, Magic Link, Passkey) and "
            "apiKey authorizes the project calling MojoAuth; MojoAuth issues signed JWTs, while "
            "application-level resource permissions and roles are enforced by the host backend."
        ),
        official_citations=[
            "https://mojoauth.com",
            "https://mojoauth.com/pricing/",
            "https://mojoauth.com/docs/",
        ],
    ),
}


@dataclass
class LiveProbeResult:
    """Result of an optional bounded HTTP probe."""

    url: str
    status: str  # VERIFIED | UNVERIFIED | SKIPPED
    http_status: Optional[int]
    method: str
    note: str


@dataclass
class EntryAssessment:
    """Validation and access-requirement classification for a single entry."""

    line_number: int
    api_name: str
    url: str
    description: str
    auth_column: str
    https_column: str
    cors_column: str
    validation_status: str  # PASS | FAIL | UNVERIFIED
    verification_status: str  # VERIFIED | UNVERIFIED
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    access_requirements: Optional[Dict[str, Any]] = None
    live_probe: Optional[Dict[str, Any]] = None


@dataclass
class CheckReport:
    """Structured report for the checked section."""

    task_id: str
    category: str
    source_path: str
    section_line: Optional[int]
    header_line: Optional[int]
    total_target_entries: int
    passed_count: int
    failed_count: int
    unverified_count: int
    missing_targets: List[str]
    entries: List[EntryAssessment]
    section_errors: List[str] = field(default_factory=list)
    credential_saved: bool = False


def extract_section(
    markdown_text: str, section_name: str = TARGET_SECTION
) -> Tuple[Optional[int], Optional[int], List[Tuple[int, str]]]:
    """Return (section_heading_line, table_header_line, scoped_lines) for target section."""
    lines = markdown_text.splitlines()
    section_line: Optional[int] = None
    header_line: Optional[int] = None
    scoped: List[Tuple[int, str]] = []
    in_section = False

    for line_no, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        heading_match = HEADING_RE.match(stripped)
        if heading_match:
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            if not in_section and level == 3 and title == section_name:
                in_section = True
                section_line = line_no
                continue
            if in_section:
                break

        if in_section:
            if header_line is None and ("API" in stripped and "Description" in stripped and "|" in stripped):
                header_line = line_no
            scoped.append((line_no, raw))

    return section_line, header_line, scoped


def parse_table_cells(raw_line: str) -> Optional[List[str]]:
    """Split a Markdown table row into stripped cells, supporting leading/trailing pipes."""
    stripped = raw_line.strip()
    if "|" not in stripped:
        return None
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def is_separator_row(cells: List[str]) -> bool:
    """Return True if all cells look like Markdown table separator dashes."""
    return bool(cells) and all(SEPARATOR_CELL_RE.match(cell.replace(" ", "")) for cell in cells)


def normalize_auth_value(raw_auth: str) -> str:
    """Normalize catalogue Auth cell such as `` `apiKey` `` -> ``apiKey``."""
    cleaned = raw_auth.strip()
    if len(cleaned) >= 2 and cleaned.startswith("`") and cleaned.endswith("`"):
        return cleaned[1:-1].strip()
    return cleaned


def probe_url(
    url: str,
    timeout: float = 5.0,
    opener: Optional[Callable[..., Any]] = None,
) -> LiveProbeResult:
    """Perform a single bounded request without storing credentials.

    Any network failure, timeout, TLS handshake EOF, or bot challenge leaves the
    resource labelled UNVERIFIED rather than free or broken.
    """
    req = urllib.request.Request(
        url,
        method="HEAD",
        headers={"User-Agent": "S-AI-CourseCheck-R02-T048/1.0"},
    )
    open_fn = opener or urllib.request.urlopen

    def _attempt(request: urllib.request.Request) -> LiveProbeResult:
        try:
            with open_fn(request, timeout=timeout) as resp:
                code = getattr(resp, "status", 200)
                if 200 <= code < 400:
                    return LiveProbeResult(
                        url=url,
                        status="VERIFIED",
                        http_status=code,
                        method=request.get_method(),
                        note=f"Live {request.get_method()} succeeded with HTTP {code}.",
                    )
                return LiveProbeResult(
                    url=url,
                    status="UNVERIFIED",
                    http_status=code,
                    method=request.get_method(),
                    note=f"Received non-2xx/3xx HTTP {code}; marked UNVERIFIED (not removed).",
                )
        except urllib.error.HTTPError as exc:
            if request.get_method() == "HEAD" and exc.code in (403, 405, 501):
                get_req = urllib.request.Request(
                    url,
                    method="GET",
                    headers={"User-Agent": "Mozilla/5.0 (compatible; R02-T048-Checker/1.0)"},
                )
                return _attempt(get_req)
            return LiveProbeResult(
                url=url,
                status="UNVERIFIED",
                http_status=exc.code,
                method=request.get_method(),
                note=(
                    f"HTTP {exc.code} during {request.get_method()} probe; resource kept as "
                    "UNVERIFIED (not removed or assumed free)."
                ),
            )
        except (urllib.error.URLError, ssl.SSLError, TimeoutError, OSError, ValueError) as exc:
            return LiveProbeResult(
                url=url,
                status="UNVERIFIED",
                http_status=None,
                method=request.get_method(),
                note=(
                    f"Probe incomplete ({type(exc).__name__}); resource labelled UNVERIFIED "
                    "(not removed or assumed free)."
                ),
            )

    return _attempt(req)


def _validate_auth_claim(
    raw_auth: str,
    description: str,
    profile: Optional[AccessProfile],
    errors: List[str],
    warnings: List[str],
) -> None:
    """Validate Auth field, description accuracy, and free-tier vs unlimited claims."""
    norm_auth = normalize_auth_value(raw_auth)
    if norm_auth not in VALID_AUTH_VALUES:
        errors.append(
            f"Invalid Auth value '{raw_auth}'; expected one of {VALID_AUTH_VALUES}."
        )
    elif norm_auth != "No" and not (raw_auth.startswith("`") and raw_auth.endswith("`")) and norm_auth in (
        "apiKey",
        "OAuth",
        "X-Mashape-Key",
        "User-Agent",
    ):
        warnings.append(f"Auth value '{raw_auth}' is typically backtick-quoted (`{norm_auth}`).")

    if MISLEADING_FREE_RE.search(description):
        errors.append(
            "Description falsely equates signup/free tier with unrestricted free API usage; "
            "cite explicit limits/MAU caps/pay-per-use rates instead."
        )

    lower_desc = description.lower()
    if profile is not None:
        if norm_auth != profile.expected_auth:
            errors.append(
                f"Auth mismatch for {profile.api_name}: found '{raw_auth}', expected "
                f"`{profile.expected_auth}` per {profile.official_citations[0]}."
            )
        if norm_auth == "No" and profile.expected_auth != "No":
            errors.append(
                f"Incorrectly marks {profile.api_name} as unauthenticated ('No') despite "
                f"documented credential requirement ({profile.authentication_type})."
            )
        # Flag conflating Authentication (OTP/API key) with RBAC Authorization when docs don't support it
        if profile.api_name == "GetOTP" and ("rbac" in lower_desc or "role-based" in lower_desc or "oauth scope" in lower_desc):
            errors.append(
                "Authorization conflation: GetOTP verifies OTPs via X-OTP-Key and does not provide "
                "end-user RBAC roles/OAuth scopes."
            )
        if profile.api_name == "MojoAuth" and "rbac" in lower_desc:
            errors.append(
                "Authorization conflation: MojoAuth provides passwordless user authentication and JWTs; "
                "role authorization is enforced by the host application."
            )


def evaluate_section(
    markdown_text: str,
    source_path: str = "README.md",
    target_names: Optional[Tuple[str, ...]] = tuple(VERIFIED_PROFILES.keys()),
    live: bool = False,
    timeout: float = 5.0,
    opener: Optional[Callable[..., Any]] = None,
) -> CheckReport:
    """Parse and evaluate the Authentication & Authorization section."""
    section_line, header_line, scoped_lines = extract_section(markdown_text, TARGET_SECTION)
    section_errors: List[str] = []
    entries: List[EntryAssessment] = []

    if section_line is None:
        section_errors.append(f"Missing target H3 section '### {TARGET_SECTION}'.")
    elif header_line is None:
        section_errors.append(
            f"Line {section_line}: Missing Markdown table header inside '### {TARGET_SECTION}'."
        )

    found_targets = set()

    for line_no, raw_line in scoped_lines:
        stripped = raw_line.strip()
        if (
            not stripped
            or line_no == header_line
            or stripped.startswith("**[")
            or stripped.startswith("<br")
        ):
            continue

        cells = parse_table_cells(raw_line)
        if cells is None:
            continue
        if is_separator_row(cells):
            continue

        if len(cells) < 5 or len(cells) > 6:
            entries.append(
                EntryAssessment(
                    line_number=line_no,
                    api_name="<malformed-row>",
                    url="",
                    description="",
                    auth_column="",
                    https_column="",
                    cors_column="",
                    validation_status="FAIL",
                    verification_status="UNVERIFIED",
                    errors=[
                        f"Line {line_no}: Malformed table row has {len(cells)} columns (expected 5 or 6)."
                    ],
                )
            )
            continue

        api_cell, desc_cell, auth_cell, https_cell, cors_cell = cells[:5]
        link_match = ROW_LINK_RE.match(api_cell)
        if not link_match:
            entries.append(
                EntryAssessment(
                    line_number=line_no,
                    api_name=api_cell,
                    url="",
                    description=desc_cell,
                    auth_column=auth_cell,
                    https_column=https_cell,
                    cors_column=cors_cell,
                    validation_status="FAIL",
                    verification_status="UNVERIFIED",
                    errors=[
                        f"Line {line_no}: API column '{api_cell}' is not valid Markdown link syntax [Title](URL)."
                    ],
                )
            )
            continue

        api_name = link_match.group("title").strip()
        url = link_match.group("url").strip()

        if target_names is not None and api_name not in target_names:
            continue

        found_targets.add(api_name)
        profile = VERIFIED_PROFILES.get(api_name)
        errors: List[str] = []
        warnings: List[str] = []

        # Validate URL scheme & HTTPS consistency
        parsed_url = urllib.parse.urlparse(url)
        if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
            errors.append(f"Line {line_no}: Invalid API URL '{url}'.")

        if https_cell not in VALID_HTTPS_VALUES:
            errors.append(f"Line {line_no}: Invalid HTTPS value '{https_cell}'; expected Yes or No.")
        elif https_cell == "Yes" and parsed_url.scheme == "http":
            errors.append(f"Line {line_no}: HTTPS is 'Yes' but URL uses 'http://'.")
        elif https_cell == "No" and parsed_url.scheme == "https":
            errors.append(f"Line {line_no}: HTTPS is 'No' but URL uses 'https://'.")

        if cors_cell not in VALID_CORS_VALUES:
            errors.append(f"Line {line_no}: Invalid CORS value '{cors_cell}'; expected Yes, No, or Unknown.")

        if not desc_cell:
            errors.append(f"Line {line_no}: Description must not be empty.")
        else:
            if len(desc_cell) > MAX_DESCRIPTION_LENGTH:
                errors.append(
                    f"Line {line_no}: Description length {len(desc_cell)} exceeds {MAX_DESCRIPTION_LENGTH} characters."
                )
            if desc_cell.endswith("."):
                errors.append(f"Line {line_no}: Description must not end with a period per CONTRIBUTING.md.")

        _validate_auth_claim(auth_cell, desc_cell, profile, errors, warnings)

        if profile is not None and https_cell != profile.expected_https:
            errors.append(
                f"Line {line_no}: HTTPS mismatch for {api_name}: found '{https_cell}', "
                f"expected '{profile.expected_https}'."
            )

        live_result: Optional[LiveProbeResult] = None
        if live and parsed_url.scheme in ("http", "https") and parsed_url.netloc:
            live_result = probe_url(url, timeout=timeout, opener=opener)

        # Determine verification and validation status cleanly
        if profile is None:
            verification_status = "UNVERIFIED"
            access_dict: Dict[str, Any] = {
                "api_name": api_name,
                "documented_url": url,
                "authentication_type": "UNVERIFIED",
                "registration_requirement": "UNVERIFIED",
                "payment_model": "UNVERIFIED",
                "free_registration_equals_unrestricted_usage": None,
                "environment_requirements": ["Official documentation not yet verified offline."],
                "authorization_model": "UNVERIFIED",
                "official_citations": [url] if url else [],
                "verification_status": "UNVERIFIED",
                "credential_saved": False,
            }
            if normalize_auth_value(auth_cell) == "No":
                errors.append(
                    f"Line {line_no}: Unverified resource '{api_name}' claims Auth='No'; "
                    "cannot assume no authentication without official citation."
                )
        else:
            access_dict = asdict(profile)
            verification_status = "UNVERIFIED" if (live_result and live_result.status == "UNVERIFIED") else "VERIFIED"
            access_dict["verification_status"] = verification_status

        if errors:
            validation_status = "FAIL"
        elif verification_status == "UNVERIFIED":
            validation_status = "UNVERIFIED"
        else:
            validation_status = "PASS"

        entries.append(
            EntryAssessment(
                line_number=line_no,
                api_name=api_name,
                url=url,
                description=desc_cell,
                auth_column=auth_cell,
                https_column=https_cell,
                cors_column=cors_cell,
                validation_status=validation_status,
                verification_status=verification_status,
                errors=[e if e.startswith(f"Line {line_no}:") else f"Line {line_no}: {e}" for e in errors],
                warnings=warnings,
                access_requirements=access_dict,
                live_probe=asdict(live_result) if live_result else None,
            )
        )

    missing_targets = []
    if target_names is not None:
        missing_targets = [name for name in target_names if name not in found_targets]
        if missing_targets and section_line is not None:
            section_errors.append(
                f"Line {section_line}: Missing assigned target entries in '{TARGET_SECTION}': {missing_targets}."
            )

    passed_count = sum(1 for e in entries if e.validation_status == "PASS")
    failed_count = sum(1 for e in entries if e.validation_status == "FAIL") + len(section_errors)
    unverified_count = sum(1 for e in entries if e.validation_status == "UNVERIFIED")

    return CheckReport(
        task_id=TASK_ID,
        category=TARGET_SECTION,
        source_path=source_path,
        section_line=section_line,
        header_line=header_line,
        total_target_entries=len(entries),
        passed_count=passed_count,
        failed_count=failed_count,
        unverified_count=unverified_count,
        missing_targets=missing_targets,
        entries=entries,
        section_errors=section_errors,
        credential_saved=False,
    )


def format_human_report(report: CheckReport) -> str:
    """Format a deterministic, readable access-requirements report."""
    lines = [
        f"=== {report.task_id}: Access Requirements Report ({report.category}) ===",
        f"Source: {report.source_path} (section line: {report.section_line}, header line: {report.header_line})",
        (
            f"Summary: parsed={report.total_target_entries}, pass={report.passed_count}, "
            f"fail={report.failed_count}, unverified={report.unverified_count}, "
            f"credential_saved={report.credential_saved}"
        ),
    ]
    if report.section_errors:
        lines.append("Section Errors:")
        for err in report.section_errors:
            lines.append(f"  - {err}")

    for entry in report.entries:
        lines.append("")
        lines.append(
            f"[{entry.validation_status} | {entry.verification_status}] "
            f"{entry.api_name} (line {entry.line_number}) -> {entry.url}"
        )
        lines.append(
            f"  Catalogue fields: Auth={entry.auth_column} | HTTPS={entry.https_column} | CORS={entry.cors_column}"
        )
        acc = entry.access_requirements or {}
        if acc:
            lines.append(f"  A. Authentication : {acc.get('authentication_type')}")
            lines.append(f"  B. Registration   : {acc.get('registration_requirement')}")
            lines.append(
                f"  C. Payment        : {acc.get('payment_model')} "
                f"(free_signup==unrestricted_usage: {acc.get('free_registration_equals_unrestricted_usage')})"
            )
            lines.append(f"  D. Environment    : {'; '.join(acc.get('environment_requirements', []))}")
            lines.append(
                f"  E. Authorization  : {acc.get('authorization_model')} — "
                f"{acc.get('authorization_distinct_from_auth', 'N/A')}"
            )
            lines.append(f"  Citations         : {', '.join(acc.get('official_citations', []))}")
        if entry.live_probe:
            lp = entry.live_probe
            lines.append(f"  Live Probe        : {lp['status']} ({lp['method']} {lp['http_status']} - {lp['note']})")
        for warn in entry.warnings:
            lines.append(f"  WARNING: {warn}")
        for err in entry.errors:
            lines.append(f"  ERROR: {err}")

    return "\n".join(lines)


class R02T048SelfTest(unittest.TestCase):
    """Offline self-test suite validating all fixtures and probe fallback behavior."""

    def _read_fixture(self, name: str) -> str:
        path = FIXTURES_DIR / name
        self.assertTrue(path.exists(), f"Missing fixture file: {path}")
        return path.read_text(encoding="utf-8")

    def test_01_valid_auth_entries(self) -> None:
        report = evaluate_section(self._read_fixture("01_valid_auth_entries.md"), source_path="01_valid_auth_entries.md")
        self.assertEqual(report.passed_count, 3)
        self.assertEqual(report.failed_count, 0)
        self.assertEqual(report.unverified_count, 0)
        self.assertEqual([e.line_number for e in report.entries], [4, 5, 6])
        for entry in report.entries:
            self.assertFalse(entry.access_requirements["free_registration_equals_unrestricted_usage"])
            self.assertTrue(entry.access_requirements["official_citations"])

    def test_02_auth_mismatch_and_free_usage_claim(self) -> None:
        report = evaluate_section(
            self._read_fixture("02_auth_mismatch_free_claim.md"),
            source_path="02_auth_mismatch_free_claim.md",
        )
        self.assertEqual(report.failed_count, 3)
        self.assertTrue(any("unauthenticated ('No')" in err for err in report.entries[0].errors))
        self.assertTrue(any("unrestricted free API usage" in err for err in report.entries[1].errors))
        self.assertTrue(any("Auth mismatch" in err for err in report.entries[2].errors))

    def test_03_unverified_resource_offline(self) -> None:
        report = evaluate_section(
            self._read_fixture("03_unverified_resource_offline.md"),
            source_path="03_unverified_resource_offline.md",
            target_names=None,
        )
        self.assertEqual(report.unverified_count, 1)
        self.assertEqual(report.failed_count, 1)
        unverified_entry = report.entries[0]
        self.assertEqual(unverified_entry.validation_status, "UNVERIFIED")
        self.assertEqual(unverified_entry.verification_status, "UNVERIFIED")
        self.assertEqual(report.entries[1].validation_status, "FAIL")

    def test_04_auth_vs_authorization_conflation(self) -> None:
        report = evaluate_section(
            self._read_fixture("04_auth_vs_authz_conflation.md"),
            source_path="04_auth_vs_authz_conflation.md",
        )
        self.assertGreaterEqual(report.failed_count, 2)
        all_errors = [err for entry in report.entries for err in entry.errors]
        self.assertTrue(any("Authorization conflation" in e for e in all_errors))

    def test_05_https_and_cors_mismatch(self) -> None:
        report = evaluate_section(
            self._read_fixture("05_https_scheme_and_cors_mismatch.md"),
            source_path="05_https_scheme_and_cors_mismatch.md",
        )
        self.assertEqual(report.failed_count, 3)
        self.assertTrue(any("HTTPS mismatch" in e or "HTTPS is 'No'" in e for e in report.entries[0].errors))
        self.assertTrue(any("Invalid CORS value" in e for e in report.entries[1].errors))

    def test_06_malformed_table_row(self) -> None:
        report = evaluate_section(
            self._read_fixture("06_malformed_table_row.md"),
            source_path="06_malformed_table_row.md",
        )
        self.assertGreater(report.failed_count, 0)
        malformed = [e for e in report.entries if e.api_name == "<malformed-row>" or "not valid Markdown link" in " ".join(e.errors)]
        self.assertTrue(malformed, "Malformed row should be flagged with exact line number.")
        self.assertGreater(malformed[0].line_number, 0)

    def test_07_description_policy_violation(self) -> None:
        report = evaluate_section(
            self._read_fixture("07_description_policy_violation.md"),
            source_path="07_description_policy_violation.md",
        )
        self.assertGreaterEqual(report.failed_count, 2)
        all_errors = [err for entry in report.entries for err in entry.errors]
        self.assertTrue(any("exceeds 100 characters" in e for e in all_errors))
        self.assertTrue(any("must not end with a period" in e for e in all_errors))

    def test_08_missing_target_entry(self) -> None:
        report = evaluate_section(
            self._read_fixture("08_missing_target_entry.md"),
            source_path="08_missing_target_entry.md",
        )
        self.assertEqual(report.missing_targets, ["MojoAuth"])
        self.assertGreater(report.failed_count, 0)
        self.assertTrue(any("Missing assigned target entries" in e for e in report.section_errors))

    def test_09_probe_fallback_marks_unverified_never_broken(self) -> None:
        def failing_opener(_req: Any, timeout: float = 5.0) -> Any:
            raise urllib.error.URLError("Simulated DNS/network timeout")

        res = probe_url("https://otp.dev/en/docs/", timeout=2.0, opener=failing_opener)
        self.assertEqual(res.status, "UNVERIFIED")
        self.assertIn("UNVERIFIED", res.note)
        self.assertNotIn("broken", res.note.lower())

    def test_10_live_report_unverified_propagation(self) -> None:
        def ssl_eof_opener(_req: Any, timeout: float = 5.0) -> Any:
            raise ssl.SSLEOFError("EOF occurred in violation of protocol")

        report = evaluate_section(
            self._read_fixture("01_valid_auth_entries.md"),
            source_path="01_valid_auth_entries.md",
            live=True,
            opener=ssl_eof_opener,
        )
        self.assertEqual(report.failed_count, 0)
        self.assertEqual(report.unverified_count, 3)
        for entry in report.entries:
            self.assertEqual(entry.validation_status, "UNVERIFIED")
            self.assertEqual(entry.verification_status, "UNVERIFIED")


def run_self_test() -> int:
    """Run offline self-test suite and return 0 iff all tests pass."""
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(R02T048SelfTest)
    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="R02-T048 Authentication & Authorization access-requirements checker"
    )
    parser.add_argument("readme", nargs="?", type=Path, default=DEFAULT_README, help="Path to README.md")
    parser.add_argument("--self-test", action="store_true", help="Run offline fixture self-tests")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--live", action="store_true", help="Perform bounded sequential live URL probes")
    parser.add_argument("--timeout", type=float, default=5.0, help="HTTP timeout in seconds for --live")
    parser.add_argument("--all-in-section", action="store_true", help="Check all rows in section")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    if not args.readme.exists():
        print(f"ERROR: Target file not found: {args.readme}", file=sys.stderr)
        return 2

    targets = None if args.all_in_section else tuple(VERIFIED_PROFILES.keys())
    report = evaluate_section(
        args.readme.read_text(encoding="utf-8"),
        source_path=str(args.readme),
        target_names=targets,
        live=args.live,
        timeout=args.timeout,
    )

    if args.json:
        print(json.dumps(asdict(report), indent=2, ensure_ascii=False))
    else:
        print(format_human_report(report))

    return 1 if report.failed_count > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
