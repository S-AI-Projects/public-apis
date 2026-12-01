#!/usr/bin/env python3
"""R02-T049 - Repeatable Maintenance Pass Checker: Entertainment.

Self-contained Python 3 maintenance checker (standard library only) scoped to the
`### Entertainment` section of `README.md` for three assigned entries:
  1. Anycrap: https://anycrap.shop/developers
  2. Bucketlist Dream of the Day: https://bucketlist.nl/samenwerken?lang=en#droom-van-de-dag
  3. chucknorris.io: https://api.chucknorris.io

Generates a deterministic maintenance report containing:
  - Original 1-based README source line numbers
  - BEFORE metadata (verbatim catalogue row)
  - OBSERVED FACTS (verified table syntax, first-party docs/API/CORS checks)
  - ASSUMPTIONS AVOIDED (website 200 != working API; HTTPS != CORS; 403 WAF != broken)
  - MANUAL VERIFICATION DECISIONS & RECOMMENDATIONS
  - AFTER metadata (verified or proposed post-maintenance state)

Supports `--self-test` (exits non-zero on assertion failure), `--json`, and `--live`.
"""

from __future__ import annotations

import argparse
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

TASK_ID = "R02-T049"
TARGET_SECTION = "Entertainment"
DEFAULT_README = Path("README.md")
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "r02-t049"

VALID_AUTH_VALUES = ("OAuth", "apiKey", "X-Mashape-Key", "No", "User-Agent")
VALID_HTTPS_VALUES = ("Yes", "No")
VALID_CORS_VALUES = ("Yes", "No", "Unknown")
MAX_DESCRIPTION_LENGTH = 100

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
LINK_RE = re.compile(r"^\[(?P<title>[^\]]+)\]\((?P<url>[^)]+)\)$")
SEPARATOR_CELL_RE = re.compile(r"^:?-{3,}:?$")


@dataclass(frozen=True)
class MaintenanceBaseline:
    """Verified baseline facts and manual maintenance decision for a target API."""

    api_name: str
    expected_url: str
    verification_endpoint: Optional[str]
    expected_auth: str
    expected_https: str
    verified_cors: str
    documentation_status: str
    maintenance_status: str
    documented_restrictions: List[str]
    observed_verification_notes: List[str]
    assumptions_avoided: List[str]
    manual_decision: str
    recommendations: List[str]
    evidence_urls: List[str]


BASELINE_SPECS: Dict[str, MaintenanceBaseline] = {
    "Anycrap": MaintenanceBaseline(
        api_name="Anycrap",
        expected_url="https://anycrap.shop/developers",
        verification_endpoint=None,
        expected_auth="apiKey",
        expected_https="Yes",
        verified_cors="UNVERIFIED",
        documentation_status="WAF_CHALLENGE_HTTP_403",
        maintenance_status="UNVERIFIED (gated behind Cloudflare anti-bot challenge)",
        documented_restrictions=[
            "Automated requests to https://anycrap.shop/developers receive HTTP 403 Cloudflare challenge.",
            "API requires developer key authentication (`apiKey`) per existing listing.",
        ],
        observed_verification_notes=[
            "Documentation URL returned HTTP/2 403 (`Attention Required! | Cloudflare`) to non-browser clients.",
            "Catalogue formatting complies with CONTRIBUTING.md (86-char description, no period, valid `apiKey` backticks).",
        ],
        assumptions_avoided=[
            "Did not assume the API is dead/broken solely from a Cloudflare 403 challenge.",
            "Did not assume `CORS` or `Auth` changed without readable first-party developer documentation.",
            "Did not equate website domain TLS presence with unrestricted API access.",
        ],
        manual_decision="HOLD_UNVERIFIED",
        recommendations=[
            "Retain entry unchanged (`apiKey`, HTTPS=Yes, CORS=Yes) until manual browser inspection confirms any change.",
            "Never remove or overwrite the link based solely on an automated 403 anti-bot response.",
        ],
        evidence_urls=["https://anycrap.shop/developers"],
    ),
    "Bucketlist Dream of the Day": MaintenanceBaseline(
        api_name="Bucketlist Dream of the Day",
        expected_url="https://bucketlist.nl/samenwerken?lang=en#droom-van-de-dag",
        verification_endpoint="https://bucketlist.nl/api/droom-van-de-dag?scope=nederland&lang=en",
        expected_auth="No",
        expected_https="Yes",
        verified_cors="Yes",
        documentation_status="AVAILABLE_HTTP_200",
        maintenance_status="ACTIVE (daily rotating JSON API + published OpenAPI 3.1.0 spec)",
        documented_restrictions=[
            "Daily selection changes once per day in Europe/Amsterdam time zone.",
            "Responses include Cache-Control headers (`public, max-age=300, s-maxage=3600`); callers should respect caching.",
        ],
        observed_verification_notes=[
            "Documentation section `#droom-van-de-dag` reachable at HTTP 200 on bucketlist.nl/samenwerken?lang=en.",
            "OpenAPI 3.1.0 spec (`/brand/droom-van-de-dag.openapi.json`) states `security: []` (no authentication) and CORS enabled.",
            "JSON API `/api/droom-van-de-dag?scope=nederland&lang=en` returned HTTP 200 `application/json` and `access-control-allow-origin: *`.",
        ],
        assumptions_avoided=[
            "Did not rely only on the HTML docs page returning 200; directly verified the JSON API endpoint and OpenAPI spec.",
            "Did not infer CORS from HTTPS; explicitly confirmed `access-control-allow-origin: *` on `/api/droom-van-de-dag`.",
        ],
        manual_decision="KEEP_VERIFIED",
        recommendations=[
            "No README correction required: existing fields (`No`, `Yes`, `Yes`) and URL fragment `#droom-van-de-dag` match live behavior.",
        ],
        evidence_urls=[
            "https://bucketlist.nl/samenwerken?lang=en#droom-van-de-dag",
            "https://bucketlist.nl/brand/droom-van-de-dag.openapi.json",
            "https://bucketlist.nl/api/droom-van-de-dag?scope=nederland&lang=en",
        ],
    ),
    "chucknorris.io": MaintenanceBaseline(
        api_name="chucknorris.io",
        expected_url="https://api.chucknorris.io",
        verification_endpoint="https://api.chucknorris.io/jokes/random",
        expected_auth="No",
        expected_https="Yes",
        verified_cors="Yes",
        documentation_status="AVAILABLE_HTTP_200",
        maintenance_status="ACTIVE (JSON API responds 200 OK via Heroku/Cloudflare)",
        documented_restrictions=[
            "Unauthenticated public JSON endpoints; read-only joke retrieval.",
        ],
        observed_verification_notes=[
            "Documentation/root page `https://api.chucknorris.io` returned HTTP 200 HTML (`Chuck Norris Jokes Api`).",
            "JSON endpoint `https://api.chucknorris.io/jokes/random` tested with `Origin: https://example.com` returned HTTP 200 JSON and `access-control-allow-origin: *`.",
        ],
        assumptions_avoided=[
            "Did not infer CORS support from HTTPS availability or the HTML landing page.",
            "Verified actual CORS response header (`access-control-allow-origin: *`) directly on the `/jokes/random` JSON endpoint.",
        ],
        manual_decision="RECOMMEND_CORS_UPDATE",
        recommendations=[
            "Optional evidence-backed correction: update `CORS` column from `Unknown` to `Yes` backed by `access-control-allow-origin: *`.",
            "Keep `Auth=No`, `HTTPS=Yes`, description, and URL unchanged.",
        ],
        evidence_urls=[
            "https://api.chucknorris.io",
            "https://api.chucknorris.io/jokes/random",
        ],
    ),
}


@dataclass
class LiveProbeSnapshot:
    """Bounded sequential probe observation (never asserts deletion on single failure)."""

    url: str
    probe_status: str  # OK_HTTP_2XX | WAF_BLOCKED_UNVERIFIED | NETWORK_UNVERIFIED
    http_status: Optional[int]
    content_type: str
    cors_header: str
    note: str


@dataclass
class EntryMaintenanceReport:
    """Structured before/after maintenance report for one catalogue row."""

    line_number: int
    api_name: str
    validation_status: str  # PASS | FAIL | UNVERIFIED
    before_metadata: Dict[str, Any]
    after_metadata: Dict[str, Any]
    observed_facts: Dict[str, Any]
    assumptions_avoided: List[str]
    manual_decision: str
    recommendations: List[str]
    evidence: List[str]
    errors: List[str] = field(default_factory=list)
    live_probes: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class MaintenancePassReport:
    """Full deterministic maintenance pass report scoped to Entertainment."""

    task_id: str
    category: str
    source_path: str
    section_line: Optional[int]
    header_line: Optional[int]
    entries_checked: int
    passed_count: int
    failed_count: int
    unverified_count: int
    missing_targets: List[str]
    section_errors: List[str]
    entries: List[EntryMaintenanceReport]


def extract_section_lines(
    markdown_text: str, section_name: str = TARGET_SECTION
) -> Tuple[Optional[int], Optional[int], List[Tuple[int, str]]]:
    """Locate `### <section_name>` and return (section_line, header_line, scoped_lines)."""
    lines = markdown_text.splitlines()
    section_line: Optional[int] = None
    header_line: Optional[int] = None
    scoped: List[Tuple[int, str]] = []
    in_section = False

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        heading_match = HEADING_RE.match(stripped)
        if heading_match:
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            if not in_section and level == 3 and title == section_name:
                in_section = True
                section_line = idx
                continue
            if in_section:
                break

        if in_section:
            if header_line is None and "API" in stripped and "Description" in stripped and "|" in stripped:
                header_line = idx
            scoped.append((idx, line))

    return section_line, header_line, scoped


def parse_row_cells(raw_line: str) -> Optional[List[str]]:
    """Split a Markdown table row into stripped cells cleanly."""
    stripped = raw_line.strip()
    if "|" not in stripped:
        return None
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [c.strip() for c in stripped.split("|")]


def is_separator_row(cells: List[str]) -> bool:
    """Return True if row is a Markdown table alignment separator."""
    return bool(cells) and all(SEPARATOR_CELL_RE.match(cell.replace(" ", "")) for cell in cells)


def normalize_auth(raw_auth: str) -> str:
    """Strip backticks around Auth field values such as `` `apiKey` ``."""
    trimmed = raw_auth.strip()
    if len(trimmed) >= 2 and trimmed.startswith("`") and trimmed.endswith("`"):
        return trimmed[1:-1].strip()
    return trimmed


def probe_endpoint(
    url: str,
    timeout: float = 5.0,
    opener: Optional[Callable[..., Any]] = None,
) -> LiveProbeSnapshot:
    """Perform one bounded GET request with Origin header to observe real status and CORS."""
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "User-Agent": "S-AI-CourseCheck-R02-T049/1.0",
            "Origin": "https://example.com",
        },
    )
    open_fn = opener or urllib.request.urlopen

    try:
        with open_fn(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            headers = getattr(resp, "headers", {}) or {}
            ctype = str(headers.get("content-type", "") or headers.get("Content-Type", ""))
            acao = str(
                headers.get("access-control-allow-origin", "")
                or headers.get("Access-Control-Allow-Origin", "")
            )
            return LiveProbeSnapshot(
                url=url,
                probe_status="OK_HTTP_2XX" if 200 <= status < 300 else "NETWORK_UNVERIFIED",
                http_status=status,
                content_type=ctype,
                cors_header=acao,
                note=f"Live GET returned HTTP {status}.",
            )
    except urllib.error.HTTPError as exc:
        if exc.code == 403:
            return LiveProbeSnapshot(
                url=url,
                probe_status="WAF_BLOCKED_UNVERIFIED",
                http_status=403,
                content_type=str(exc.headers.get("content-type", "")) if exc.headers else "",
                cors_header="",
                note="HTTP 403 challenge (likely WAF/Cloudflare); labelled UNVERIFIED (never removed solely on 403).",
            )
        return LiveProbeSnapshot(
            url=url,
            probe_status="NETWORK_UNVERIFIED",
            http_status=exc.code,
            content_type="",
            cors_header="",
            note=f"HTTP {exc.code} observed; resource retained as UNVERIFIED.",
        )
    except (urllib.error.URLError, ssl.SSLError, TimeoutError, OSError, ValueError) as exc:
        return LiveProbeSnapshot(
            url=url,
            probe_status="NETWORK_UNVERIFIED",
            http_status=None,
            content_type="",
            cors_header="",
            note=f"Probe failed ({type(exc).__name__}); resource labelled UNVERIFIED and retained.",
        )


def generate_maintenance_report(
    markdown_text: str,
    source_path: str = "README.md",
    target_names: Optional[Tuple[str, ...]] = tuple(BASELINE_SPECS.keys()),
    live: bool = False,
    timeout: float = 5.0,
    opener: Optional[Callable[..., Any]] = None,
) -> MaintenancePassReport:
    """Build a deterministic maintenance report scoped strictly to Entertainment."""
    section_line, header_line, scoped_lines = extract_section_lines(markdown_text, TARGET_SECTION)
    section_errors: List[str] = []
    entries: List[EntryMaintenanceReport] = []

    if section_line is None:
        section_errors.append(f"Missing required H3 heading '### {TARGET_SECTION}'.")
    elif header_line is None:
        section_errors.append(f"Line {section_line}: Missing Markdown table header inside '### {TARGET_SECTION}'.")

    seen_targets: Dict[str, int] = {}

    for line_no, raw_line in scoped_lines:
        stripped = raw_line.strip()
        if not stripped or line_no == header_line or stripped.startswith("**[") or stripped.startswith("<br"):
            continue

        cells = parse_row_cells(raw_line)
        if cells is None or is_separator_row(cells):
            continue

        if len(cells) < 5 or len(cells) > 6:
            entries.append(
                EntryMaintenanceReport(
                    line_number=line_no,
                    api_name="<malformed-row>",
                    validation_status="FAIL",
                    before_metadata={"raw_line": raw_line, "column_count": len(cells)},
                    after_metadata={"action": "REQUIRES_FIX"},
                    observed_facts={"table_columns": len(cells)},
                    assumptions_avoided=["Did not guess missing columns from surrounding rows."],
                    manual_decision="REQUIRES_FIX",
                    recommendations=[f"Fix line {line_no}: expected 5 or 6 Markdown table columns, found {len(cells)}."],
                    evidence=[],
                    errors=[f"Line {line_no}: Malformed table row with {len(cells)} columns."],
                )
            )
            continue

        api_cell, desc_cell, auth_cell, https_cell, cors_cell = cells[:5]
        link_match = LINK_RE.match(api_cell)
        if not link_match:
            entries.append(
                EntryMaintenanceReport(
                    line_number=line_no,
                    api_name=api_cell,
                    validation_status="FAIL",
                    before_metadata={"api_cell": api_cell, "description": desc_cell},
                    after_metadata={"action": "REQUIRES_FIX"},
                    observed_facts={"link_syntax_valid": False},
                    assumptions_avoided=["Did not extract an unformatted link URL by guessing."],
                    manual_decision="REQUIRES_FIX",
                    recommendations=[f"Format column 1 on line {line_no} as [API Name](https://...)."],
                    evidence=[],
                    errors=[f"Line {line_no}: Invalid Markdown link '{api_cell}'."],
                )
            )
            continue

        api_name = link_match.group("title").strip()
        url = link_match.group("url").strip()

        if target_names is not None and api_name not in target_names:
            continue

        errors: List[str] = []
        if api_name in seen_targets:
            errors.append(
                f"Line {line_no}: Duplicate selected entry '{api_name}' (first seen on line {seen_targets[api_name]})."
            )
        else:
            seen_targets[api_name] = line_no

        parsed_url = urllib.parse.urlparse(url)
        if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
            errors.append(f"Line {line_no}: Invalid URL '{url}' (expected http/https with valid host).")

        norm_auth = normalize_auth(auth_cell)
        if norm_auth not in VALID_AUTH_VALUES:
            errors.append(f"Line {line_no}: Invalid Auth value '{auth_cell}'; accepted: {VALID_AUTH_VALUES}.")

        if https_cell not in VALID_HTTPS_VALUES:
            errors.append(f"Line {line_no}: Invalid HTTPS value '{https_cell}'; accepted: {VALID_HTTPS_VALUES}.")
        elif https_cell == "Yes" and parsed_url.scheme == "http":
            errors.append(f"Line {line_no}: HTTPS is 'Yes' but URL uses 'http://'.")
        elif https_cell == "No" and parsed_url.scheme == "https":
            errors.append(f"Line {line_no}: HTTPS is 'No' but URL uses 'https://'.")

        if cors_cell not in VALID_CORS_VALUES:
            errors.append(f"Line {line_no}: Invalid CORS value '{cors_cell}'; accepted: {VALID_CORS_VALUES}.")

        if not desc_cell:
            errors.append(f"Line {line_no}: Description must not be empty.")
        else:
            if len(desc_cell) > MAX_DESCRIPTION_LENGTH:
                errors.append(
                    f"Line {line_no}: Description length {len(desc_cell)} exceeds {MAX_DESCRIPTION_LENGTH} chars."
                )
            if desc_cell.endswith("."):
                errors.append(f"Line {line_no}: Description must not end with a period per CONTRIBUTING.md.")

        before_meta = {
            "line_number": line_no,
            "api_name": api_name,
            "url": url,
            "description": desc_cell,
            "auth": auth_cell,
            "https": https_cell,
            "cors": cors_cell,
        }

        baseline = BASELINE_SPECS.get(api_name)
        live_snapshots: List[LiveProbeSnapshot] = []
        if live and baseline is not None and parsed_url.scheme in ("http", "https") and parsed_url.netloc:
            live_snapshots.append(probe_endpoint(url, timeout=timeout, opener=opener))
            if baseline.verification_endpoint:
                live_snapshots.append(
                    probe_endpoint(baseline.verification_endpoint, timeout=timeout, opener=opener)
                )

        if baseline is not None:
            proposed_cors = baseline.verified_cors if baseline.verified_cors in VALID_CORS_VALUES else cors_cell
            after_meta = {
                "line_number": line_no,
                "api_name": api_name,
                "url": baseline.expected_url,
                "description": desc_cell,
                "auth": f"`{baseline.expected_auth}`" if baseline.expected_auth != "No" else "No",
                "https": baseline.expected_https,
                "cors": proposed_cors,
                "changed_fields": (
                    ["cors"]
                    if (cors_cell != proposed_cors and baseline.verified_cors in VALID_CORS_VALUES)
                    else []
                ),
            }
            observed_facts: Dict[str, Any] = {
                "url_fragment_preserved": bool(parsed_url.fragment),
                "url_query_preserved": bool(parsed_url.query),
                "description_length": len(desc_cell),
                "documentation_status": baseline.documentation_status,
                "maintenance_status": baseline.maintenance_status,
                "documented_restrictions": baseline.documented_restrictions,
                "verification_notes": baseline.observed_verification_notes,
            }
            assumptions_avoided = baseline.assumptions_avoided
            manual_decision = baseline.manual_decision
            recommendations = [
                f"Line {line_no}: {rec}" if i == 0 and "Optional evidence-backed correction" in rec else rec
                for i, rec in enumerate(baseline.recommendations)
            ]
            evidence = baseline.evidence_urls
        else:
            after_meta = {**before_meta, "changed_fields": []}
            observed_facts = {"description_length": len(desc_cell), "documentation_status": "UNVERIFIED"}
            assumptions_avoided = ["No external assumptions made for unlisted entry."]
            manual_decision = "UNVERIFIED"
            recommendations = ["Manually verify documentation, auth, HTTPS, and CORS before updating."]
            evidence = [url] if url else []

        if errors:
            validation_status = "FAIL"
            manual_decision = "REQUIRES_FIX"
        elif baseline is None or baseline.verified_cors == "UNVERIFIED" or any(
            snap.probe_status != "OK_HTTP_2XX" for snap in live_snapshots
        ):
            validation_status = "UNVERIFIED"
        else:
            validation_status = "PASS"

        entries.append(
            EntryMaintenanceReport(
                line_number=line_no,
                api_name=api_name,
                validation_status=validation_status,
                before_metadata=before_meta,
                after_metadata=after_meta,
                observed_facts=observed_facts,
                assumptions_avoided=assumptions_avoided,
                manual_decision=manual_decision,
                recommendations=recommendations,
                evidence=evidence,
                errors=errors,
                live_probes=[asdict(s) for s in live_snapshots],
            )
        )

    missing_targets: List[str] = []
    if target_names is not None:
        missing_targets = [name for name in target_names if name not in seen_targets]
        if missing_targets and section_line is not None:
            section_errors.append(
                f"Line {section_line}: Missing target entries in '### {TARGET_SECTION}': {missing_targets}."
            )

    passed = sum(1 for e in entries if e.validation_status == "PASS")
    failed = sum(1 for e in entries if e.validation_status == "FAIL") + len(section_errors)
    unverified = sum(1 for e in entries if e.validation_status == "UNVERIFIED")

    return MaintenancePassReport(
        task_id=TASK_ID,
        category=TARGET_SECTION,
        source_path=source_path,
        section_line=section_line,
        header_line=header_line,
        entries_checked=len(entries),
        passed_count=passed,
        failed_count=failed,
        unverified_count=unverified,
        missing_targets=missing_targets,
        section_errors=section_errors,
        entries=entries,
    )


def format_human_report(report: MaintenancePassReport) -> str:
    """Format a deterministic human-readable maintenance report."""
    lines = [
        f"=== {report.task_id}: Scoped Maintenance Pass Report ({report.category}) ===",
        f"Source: {report.source_path} (section line: {report.section_line}, header line: {report.header_line})",
        (
            f"Summary: checked={report.entries_checked}, pass={report.passed_count}, "
            f"fail={report.failed_count}, unverified={report.unverified_count}"
        ),
    ]
    if report.section_errors:
        lines.append("Section Errors:")
        for err in report.section_errors:
            lines.append(f"  - {err}")

    for item in report.entries:
        b = item.before_metadata
        a = item.after_metadata
        lines.append("")
        lines.append(f"[{item.validation_status} | {item.manual_decision}] {item.api_name} (line {item.line_number})")
        lines.append(
            f"  BEFORE : URL={b.get('url')} | Auth={b.get('auth')} | HTTPS={b.get('https')} | CORS={b.get('cors')}"
        )
        lines.append(
            f"  AFTER  : URL={a.get('url')} | Auth={a.get('auth')} | HTTPS={a.get('https')} | CORS={a.get('cors')}"
            + (f" (proposed changes: {a.get('changed_fields')})" if a.get("changed_fields") else " (unchanged)")
        )
        obs = item.observed_facts
        lines.append(f"  FACTS  : docs={obs.get('documentation_status')} | maintenance={obs.get('maintenance_status')}")
        for note in obs.get("verification_notes", []):
            lines.append(f"           - {note}")
        lines.append("  AVOIDED ASSUMPTIONS:")
        for av in item.assumptions_avoided:
            lines.append(f"           - {av}")
        lines.append("  RECOMMENDATIONS:")
        for rec in item.recommendations:
            lines.append(f"           - {rec}")
        if item.evidence:
            lines.append(f"  EVIDENCE: {', '.join(item.evidence)}")
        if item.live_probes:
            for probe in item.live_probes:
                lines.append(
                    f"  LIVE PROBE ({probe['url']}): {probe['probe_status']} "
                    f"(HTTP {probe['http_status']}, ACAO={probe['cors_header'] or 'none'}) - {probe['note']}"
                )
        for err in item.errors:
            lines.append(f"  ERROR: {err}")

    return "\n".join(lines)


class R02T049SelfTest(unittest.TestCase):
    """Offline test suite verifying maintenance parsing, comparisons, and invariants."""

    def _read_fixture(self, filename: str) -> str:
        path = FIXTURES_DIR / filename
        self.assertTrue(path.exists(), f"Missing fixture: {path}")
        return path.read_text(encoding="utf-8")

    def test_01_valid_entertainment_and_before_after(self) -> None:
        rep = generate_maintenance_report(self._read_fixture("01_valid_entertainment.md"), source_path="01_valid_entertainment.md")
        self.assertEqual(rep.entries_checked, 3)
        self.assertEqual(rep.failed_count, 0)
        self.assertEqual([e.line_number for e in rep.entries], [4, 5, 6])
        self.assertEqual(rep.entries[0].validation_status, "UNVERIFIED")  # Anycrap WAF 403
        self.assertEqual(rep.entries[1].validation_status, "PASS")
        self.assertTrue(rep.entries[1].observed_facts["url_fragment_preserved"])
        self.assertEqual(rep.entries[2].before_metadata["cors"], "Unknown")
        self.assertEqual(rep.entries[2].after_metadata["cors"], "Yes")
        self.assertEqual(rep.entries[2].after_metadata["changed_fields"], ["cors"])

    def test_02_invalid_url_and_scheme(self) -> None:
        rep = generate_maintenance_report(self._read_fixture("02_invalid_url_and_scheme.md"), source_path="02_invalid_url_and_scheme.md")
        self.assertGreaterEqual(rep.failed_count, 2)
        all_errs = " ".join(err for e in rep.entries for err in e.errors)
        self.assertIn("Invalid URL", all_errs)

    def test_03_malformed_table_row(self) -> None:
        rep = generate_maintenance_report(self._read_fixture("03_malformed_table_row.md"), source_path="03_malformed_table_row.md")
        self.assertGreater(rep.failed_count, 0)
        malformed = [e for e in rep.entries if e.manual_decision == "REQUIRES_FIX"]
        self.assertTrue(malformed)
        self.assertTrue(all(e.line_number > 0 for e in malformed))

    def test_04_invalid_auth_https_cors(self) -> None:
        rep = generate_maintenance_report(self._read_fixture("04_invalid_auth_https_cors.md"), source_path="04_invalid_auth_https_cors.md")
        self.assertEqual(rep.failed_count, 3)
        all_errs = " ".join(err for e in rep.entries for err in e.errors)
        self.assertIn("Invalid Auth value", all_errs)
        self.assertIn("Invalid HTTPS value", all_errs)
        self.assertIn("Invalid CORS value", all_errs)

    def test_05_description_violations(self) -> None:
        rep = generate_maintenance_report(self._read_fixture("05_description_violations.md"), source_path="05_description_violations.md")
        self.assertGreaterEqual(rep.failed_count, 2)
        all_errs = " ".join(err for e in rep.entries for err in e.errors)
        self.assertIn("exceeds 100 chars", all_errs)
        self.assertIn("must not end with a period", all_errs)

    def test_06_missing_target_entry(self) -> None:
        rep = generate_maintenance_report(self._read_fixture("06_missing_target_entries.md"), source_path="06_missing_target_entries.md")
        self.assertEqual(rep.missing_targets, ["chucknorris.io"])
        self.assertGreater(rep.failed_count, 0)

    def test_07_duplicate_target_entry(self) -> None:
        rep = generate_maintenance_report(self._read_fixture("07_duplicate_target_entry.md"), source_path="07_duplicate_target_entry.md")
        self.assertGreater(rep.failed_count, 0)
        all_errs = " ".join(err for e in rep.entries for err in e.errors)
        self.assertIn("Duplicate selected entry", all_errs)

    def test_08_wrong_or_missing_category(self) -> None:
        rep = generate_maintenance_report(self._read_fixture("08_wrong_or_missing_category.md"), source_path="08_wrong_or_missing_category.md")
        self.assertIsNone(rep.section_line)
        self.assertGreater(rep.failed_count, 0)

    def test_09_deterministic_output(self) -> None:
        text = self._read_fixture("01_valid_entertainment.md")
        first = json.dumps(asdict(generate_maintenance_report(text)), sort_keys=True)
        second = json.dumps(asdict(generate_maintenance_report(text)), sort_keys=True)
        self.assertEqual(first, second)

    def test_10_live_probe_waf_403_retained_as_unverified(self) -> None:
        def fake_opener(req: Any, timeout: float = 5.0) -> Any:
            if "anycrap.shop" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)
            raise urllib.error.URLError("Simulated network timeout")

        snap = probe_endpoint("https://anycrap.shop/developers", opener=fake_opener)
        self.assertEqual(snap.probe_status, "WAF_BLOCKED_UNVERIFIED")
        self.assertEqual(snap.http_status, 403)
        self.assertIn("UNVERIFIED", snap.note)
        snap_net = probe_endpoint("https://api.chucknorris.io", opener=fake_opener)
        self.assertEqual(snap_net.probe_status, "NETWORK_UNVERIFIED")


def run_self_test() -> int:
    """Run offline self-test suite; exits non-zero if any assertion fails."""
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(R02T049SelfTest)
    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="R02-T049 Scoped Maintenance Pass Checker for Entertainment")
    parser.add_argument("readme", nargs="?", type=Path, default=DEFAULT_README, help="Path to README.md")
    parser.add_argument("--self-test", action="store_true", help="Run offline fixture self-tests")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report")
    parser.add_argument("--live", action="store_true", help="Perform bounded sequential live HTTP checks")
    parser.add_argument("--timeout", type=float, default=5.0, help="HTTP timeout in seconds")
    parser.add_argument("--all-in-section", action="store_true", help="Check all entries in Entertainment")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    if not args.readme.exists():
        print(f"ERROR: File not found: {args.readme}", file=sys.stderr)
        return 2

    targets = None if args.all_in_section else tuple(BASELINE_SPECS.keys())
    report = generate_maintenance_report(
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
