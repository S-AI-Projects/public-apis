#!/usr/bin/env python3
"""R02-T045 - Offline Music Catalogue Checker.

Self-contained checker using only the Python standard library to parse and
validate the three selected Music API entries in README.md:
  1. 7digital: https://docs.7digital.com/reference
  2. AI Mastering: https://aimastering.com/api_docs/
  3. Audiomack: https://www.audiomack.com/data-api/docs

Features:
- Preserves 1-based source line numbers.
- Robust Markdown table parsing scoped strictly to the ### Music section.
- Explicit validation of table structure, columns, title link syntax,
  documentation URLs, descriptions, Auth, HTTPS, CORS, and duplicates.
- Full offline self-test suite covering 9 focused fixtures with a strict network guard.
- Deterministic structured output (plain text and JSON).
- Optional, separate live verification mode with low concurrency and timeout.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import socket
import sys
import unittest
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from string import punctuation
from typing import Any, Dict, Iterator, List, Optional, Set, Tuple

# --------------------------------------------------------------------------
# Constants & Configuration
# --------------------------------------------------------------------------

TASK_ID = "R02-T045"
CATEGORY_NAME = "Music"
SELECTED_APIS = ("7digital", "AI Mastering", "Audiomack")

AUTH_KEYS = ("OAuth", "apiKey", "X-Mashape-Key", "No", "User-Agent")
HTTPS_KEYS = ("Yes", "No")
CORS_KEYS = ("Yes", "No", "Unknown")
REQUIRED_NUM_COLUMNS = 5
MAX_DESCRIPTION_LENGTH = 100

# Forbidden trailing punctuation in description (adapted from repo format rules)
FORBIDDEN_TRAILING_PUNCTUATION = set(punctuation.replace("()", ""))

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_README = REPO_ROOT / "README.md"
FIXTURES_DIR = REPO_ROOT / "work" / TASK_ID / "fixtures"

# --------------------------------------------------------------------------
# Data Structures
# --------------------------------------------------------------------------


@dataclass
class ParsedEntry:
    """Represents a parsed row from an API markdown table."""

    line_number: int
    raw_line: str
    api_name: str = ""
    doc_url: str = ""
    description: str = ""
    auth: str = ""
    https: str = ""
    cors: str = ""
    is_selected: bool = False
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "line_number": self.line_number,
            "api_name": self.api_name,
            "doc_url": self.doc_url,
            "description": self.description,
            "auth": self.auth,
            "https": self.https,
            "cors": self.cors,
            "is_selected": self.is_selected,
            "is_valid": self.is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
        }


@dataclass
class ValidationReport:
    """Structured report produced by the checker."""

    category: str
    total_entries_found: int
    selected_entries_found: int
    valid_selected_entries: int
    error_count: int
    warning_count: int
    entries: List[ParsedEntry] = field(default_factory=list)
    global_errors: List[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        if self.global_errors:
            return False
        if self.selected_entries_found < len(SELECTED_APIS):
            return False
        return all(e.is_valid for e in self.entries if e.is_selected)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": TASK_ID,
            "category": self.category,
            "passed": self.passed,
            "total_entries_found": self.total_entries_found,
            "selected_entries_found": self.selected_entries_found,
            "valid_selected_entries": self.valid_selected_entries,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "global_errors": self.global_errors,
            "entries": [e.to_dict() for e in self.entries],
        }


# --------------------------------------------------------------------------
# Separate Validation Functions (Requirement B & C)
# --------------------------------------------------------------------------


def error_msg(line: int, msg: str) -> str:
    """Format an error message with 1-based source line number."""
    return f"(L{line:04d}) {msg}"


def validate_table_structure(raw_line: str, line_number: int) -> List[str]:
    """Validate table row boundaries and basic markdown piping."""
    errors: List[str] = []
    stripped = raw_line.strip()
    if not stripped.startswith("|"):
        errors.append(error_msg(line_number, "Row must begin with '|'"))
    if not stripped.endswith("|"):
        errors.append(error_msg(line_number, "Row must end with '|'"))
    return errors


def validate_columns(segments: List[str], line_number: int) -> List[str]:
    """Validate required number of columns."""
    errors: List[str] = []
    if len(segments) != REQUIRED_NUM_COLUMNS:
        errors.append(
            error_msg(
                line_number,
                f"Entry must have exactly {REQUIRED_NUM_COLUMNS} columns "
                f"(found {len(segments)} columns)",
            )
        )
    return errors


def parse_markdown_link(text: str) -> Optional[Tuple[str, str]]:
    """Robustly parse a markdown link '[Title](URL)' with balanced parenthesis handling."""
    s = text.strip()
    if not (s.startswith("[") and s.endswith(")")):
        return None
    bracket_idx = s.find("](")
    if bracket_idx == -1:
        return None
    title = s[1:bracket_idx].strip()
    url = s[bracket_idx + 2 : -1].strip()
    if not title or not url:
        return None
    return title, url


def validate_api_name(title: str, line_number: int) -> List[str]:
    """Validate API title naming conventions."""
    errors: List[str] = []
    if not title:
        errors.append(error_msg(line_number, "API title cannot be empty"))
        return errors

    if title.upper().endswith(" API"):
        errors.append(
            error_msg(
                line_number,
                f"API title '{title}' must not end with '... API' (all entries are APIs)",
            )
        )
    return errors


def validate_doc_url(url: str, https_value: str, line_number: int) -> List[str]:
    """Validate documentation URL format and legal character handling.

    Explicitly supports query parameters, fragments, percent-encoded
    characters, ampersands, parentheses, and trailing slashes. Rejects
    spaces, raw pipes, non-HTTP(S) schemes, or HTTP when HTTPS is 'Yes'.
    """
    errors: List[str] = []
    if not url:
        errors.append(error_msg(line_number, "Documentation URL cannot be empty"))
        return errors

    # Check for illegal raw characters inside URL
    if " " in url or "\t" in url:
        errors.append(
            error_msg(
                line_number,
                f"URL '{url}' contains unencoded whitespace; spaces must be percent-encoded (%20)",
            )
        )
        return errors

    if "|" in url:
        errors.append(
            error_msg(
                line_number,
                f"URL '{url}' contains unescaped pipe '|' which breaks markdown table syntax",
            )
        )
        return errors

    try:
        parsed = urllib.parse.urlsplit(url)
    except Exception as exc:
        errors.append(error_msg(line_number, f"Malformed URL '{url}': {exc}"))
        return errors

    if parsed.scheme not in ("http", "https"):
        errors.append(
            error_msg(
                line_number,
                f"Invalid URL scheme '{parsed.scheme}://' in '{url}'; only 'http' and 'https' are allowed",
            )
        )
        return errors

    if not parsed.netloc:
        errors.append(
            error_msg(line_number, f"URL '{url}' is missing a valid domain/host")
        )
        return errors

    # Check requirement: HTTP instead of HTTPS where HTTPS documentation is expected
    if https_value == "Yes" and parsed.scheme != "https":
        errors.append(
            error_msg(
                line_number,
                f"URL '{url}' uses 'http://' scheme while HTTPS is marked 'Yes'",
            )
        )

    return errors


def validate_description(description: str, line_number: int) -> List[str]:
    """Validate description formatting, capitalization, length, and punctuation."""
    errors: List[str] = []
    if not description:
        errors.append(error_msg(line_number, "Description cannot be empty"))
        return errors

    first_char = description[0]
    if first_char.upper() != first_char:
        errors.append(
            error_msg(
                line_number,
                f"First character of description '{first_char}' is not capitalized",
            )
        )

    desc_len = len(description)
    if desc_len > MAX_DESCRIPTION_LENGTH:
        errors.append(
            error_msg(
                line_number,
                f"Description length ({desc_len}) exceeds limit of {MAX_DESCRIPTION_LENGTH} characters",
            )
        )

    last_char = description[-1]
    if last_char in FORBIDDEN_TRAILING_PUNCTUATION:
        errors.append(
            error_msg(
                line_number,
                f"Description should not end with punctuation mark '{last_char}'",
            )
        )

    return errors


def validate_auth(auth: str, line_number: int) -> List[str]:
    """Validate Auth value and required backtick enclosures."""
    errors: List[str] = []
    if not auth:
        errors.append(error_msg(line_number, "Auth column cannot be empty"))
        return errors

    backtick = "`"
    if auth == "No":
        clean_auth = "No"
    else:
        if not (auth.startswith(backtick) and auth.endswith(backtick) and len(auth) >= 3):
            errors.append(
                error_msg(
                    line_number,
                    f"Auth value '{auth}' is not enclosed in `backticks`",
                )
            )
        clean_auth = auth.replace(backtick, "").strip()

    if clean_auth not in AUTH_KEYS:
        errors.append(
            error_msg(
                line_number,
                f"Invalid Auth option '{clean_auth}'. Accepted: {', '.join(AUTH_KEYS)}",
            )
        )

    return errors


def validate_https(https: str, line_number: int) -> List[str]:
    """Validate HTTPS column value."""
    errors: List[str] = []
    if https not in HTTPS_KEYS:
        errors.append(
            error_msg(
                line_number,
                f"Invalid HTTPS option '{https}'. Accepted: {', '.join(HTTPS_KEYS)}",
            )
        )
    return errors


def validate_cors(cors: str, line_number: int) -> List[str]:
    """Validate CORS column value."""
    errors: List[str] = []
    if cors not in CORS_KEYS:
        errors.append(
            error_msg(
                line_number,
                f"Invalid CORS option '{cors}'. Accepted: {', '.join(CORS_KEYS)}",
            )
        )
    return errors


def validate_duplicate_selected(entries: List[ParsedEntry]) -> List[str]:
    """Detect duplicate selected entries within the parsed category."""
    errors: List[str] = []
    seen: Dict[str, int] = {}
    for entry in entries:
        if not entry.api_name:
            continue
        if entry.api_name in SELECTED_APIS:
            if entry.api_name in seen:
                orig_line = seen[entry.api_name]
                errors.append(
                    error_msg(
                        entry.line_number,
                        f"Duplicate selected entry '{entry.api_name}' "
                        f"(previously defined on line {orig_line})",
                    )
                )
            else:
                seen[entry.api_name] = entry.line_number
    return errors


# --------------------------------------------------------------------------
# Markdown Table Parser (Requirement A)
# --------------------------------------------------------------------------


def parse_music_table(markdown_text: str) -> ValidationReport:
    """Locate the Music category, parse table, and validate entries."""
    lines = markdown_text.splitlines()

    # Step 1: Locate the ### Music section
    music_start_idx: Optional[int] = None
    music_end_idx: Optional[int] = None

    category_regex = re.compile(r"^#{2,3}\s+Music\b", re.IGNORECASE)
    next_header_regex = re.compile(r"^#{2,3}\s+\w+")

    for idx, line in enumerate(lines):
        if music_start_idx is None:
            if category_regex.match(line.strip()):
                music_start_idx = idx
        else:
            if next_header_regex.match(line.strip()):
                music_end_idx = idx
                break

    if music_start_idx is None:
        return ValidationReport(
            category=CATEGORY_NAME,
            total_entries_found=0,
            selected_entries_found=0,
            valid_selected_entries=0,
            error_count=1,
            warning_count=0,
            global_errors=[f"Category '{CATEGORY_NAME}' not found in markdown content"],
        )

    if music_end_idx is None:
        music_end_idx = len(lines)

    section_lines = lines[music_start_idx:music_end_idx]

    # Step 2: Identify table header and delimiter inside the Music section
    header_found = False
    delimiter_found = False
    table_lines: List[Tuple[int, str]] = []

    for rel_idx, line in enumerate(section_lines):
        abs_line_num = music_start_idx + rel_idx + 1
        stripped = line.strip()

        # Stop if we hit back to index or non-table footer
        if "[⬆ Back to Index]" in stripped or stripped.startswith("<br"):
            continue

        if not header_found:
            # Check for header row
            if "API" in stripped and "Description" in stripped and "Auth" in stripped:
                header_found = True
                continue
        elif not delimiter_found:
            # Delimiter row e.g. |:---|:---|:---|:---|:---|
            if stripped.startswith("|") and ("---" in stripped or ":---" in stripped):
                delimiter_found = True
                continue
            elif stripped.startswith("|"):
                # Missing delimiter row, straight to data row
                delimiter_found = True
                table_lines.append((abs_line_num, line))
        else:
            if stripped.startswith("|"):
                table_lines.append((abs_line_num, line))

    if not header_found:
        return ValidationReport(
            category=CATEGORY_NAME,
            total_entries_found=0,
            selected_entries_found=0,
            valid_selected_entries=0,
            error_count=1,
            warning_count=0,
            global_errors=[
                error_msg(
                    music_start_idx + 1,
                    f"Table header missing or invalid in category '{CATEGORY_NAME}'",
                )
            ],
        )

    # Step 3: Parse and validate each row
    entries: List[ParsedEntry] = []
    total_errors: List[str] = []

    for abs_line_num, raw_line in table_lines:
        entry = ParsedEntry(line_number=abs_line_num, raw_line=raw_line)

        # Validate row structure
        struct_errs = validate_table_structure(raw_line, abs_line_num)
        if struct_errs:
            entry.errors.extend(struct_errs)

        # Extract segments
        raw_segments = raw_line.split("|")
        # Standard markdown table line with leading & trailing pipes splits to ['', col1, ..., colN, '']
        if raw_line.strip().startswith("|") and raw_line.strip().endswith("|"):
            segments = [s.strip() for s in raw_segments[1:-1]]
        else:
            segments = [s.strip() for s in raw_segments if s.strip()]

        col_errs = validate_columns(segments, abs_line_num)
        if col_errs:
            entry.errors.extend(col_errs)
            entries.append(entry)
            continue

        raw_title = segments[0]
        desc = segments[1]
        auth = segments[2]
        https = segments[3]
        cors = segments[4]

        entry.description = desc
        entry.auth = auth
        entry.https = https
        entry.cors = cors

        link_parsed = parse_markdown_link(raw_title)
        if link_parsed is None:
            entry.errors.append(
                error_msg(
                    abs_line_num,
                    f"Title '{raw_title}' must be formatted as a Markdown link '[Name](URL)'",
                )
            )
            entry.api_name = raw_title
        else:
            title, url = link_parsed
            entry.api_name = title
            entry.doc_url = url
            entry.errors.extend(validate_api_name(title, abs_line_num))
            entry.errors.extend(validate_doc_url(url, https, abs_line_num))

        # Check if selected
        if entry.api_name in SELECTED_APIS:
            entry.is_selected = True

        entry.errors.extend(validate_description(desc, abs_line_num))
        entry.errors.extend(validate_auth(auth, abs_line_num))
        entry.errors.extend(validate_https(https, abs_line_num))
        entry.errors.extend(validate_cors(cors, abs_line_num))

        entries.append(entry)

    # Step 4: Duplicate validation across parsed entries
    dup_errors = validate_duplicate_selected(entries)
    for err in dup_errors:
        total_errors.append(err)
        # Mark error on the offending duplicate entries
        for e in entries:
            if e.is_selected and err.endswith(f"(previously defined on line {e.line_number})"):
                pass
            elif f"on line {e.line_number}" in err:
                e.errors.append(err)

    selected_entries = [e for e in entries if e.is_selected]
    valid_selected = [e for e in selected_entries if e.is_valid]

    # Check if any selected API was missing entirely from the section
    found_names = {e.api_name for e in selected_entries}
    missing_apis = [name for name in SELECTED_APIS if name not in found_names]
    for m in missing_apis:
        total_errors.append(
            f"Required API '{m}' was not found in the '{CATEGORY_NAME}' category table"
        )

    all_err_count = sum(len(e.errors) for e in entries) + len(total_errors)
    all_warn_count = sum(len(e.warnings) for e in entries)

    return ValidationReport(
        category=CATEGORY_NAME,
        total_entries_found=len(entries),
        selected_entries_found=len(selected_entries),
        valid_selected_entries=len(valid_selected),
        error_count=all_err_count,
        warning_count=all_warn_count,
        entries=entries,
        global_errors=total_errors,
    )


# --------------------------------------------------------------------------
# Text Reporting (Requirement D)
# --------------------------------------------------------------------------


def render_report(report: ValidationReport) -> str:
    """Format validation results into a clean, deterministic text report."""
    lines: List[str] = []
    lines.append("=" * 70)
    lines.append(f"{TASK_ID} - MUSIC CATALOGUE CHECK REPORT")
    lines.append("=" * 70)
    lines.append(f"Category Checked:        {report.category}")
    lines.append(f"Total Entries Found:     {report.total_entries_found}")
    lines.append(f"Selected Entries Found:  {report.selected_entries_found} of {len(SELECTED_APIS)}")
    lines.append(f"Valid Selected Entries:  {report.valid_selected_entries}")
    lines.append(f"Total Errors Detected:   {report.error_count}")
    lines.append(f"Overall Status:          {'PASS' if report.passed else 'FAIL'}")
    lines.append("-" * 70)

    if report.global_errors:
        lines.append("Global / Category Errors:")
        for err in report.global_errors:
            lines.append(f"  [!] {err}")
        lines.append("-" * 70)

    lines.append("Selected Entries Status:")
    selected = [e for e in report.entries if e.is_selected]
    if not selected:
        lines.append("  (No selected entries found)")
    else:
        for e in selected:
            status = "VALID" if e.is_valid else "INVALID"
            lines.append(f"  • Line {e.line_number:04d} | {e.api_name:<15} | Status: {status}")
            lines.append(f"    URL:         {e.doc_url}")
            lines.append(f"    Description: {e.description}")
            lines.append(f"    Auth:        {e.auth} | HTTPS: {e.https} | CORS: {e.cors}")
            if e.errors:
                for err in e.errors:
                    lines.append(f"    ERROR:   {err}")
            if e.warnings:
                for warn in e.warnings:
                    lines.append(f"    WARNING: {warn}")

    lines.append("=" * 70)
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Optional Live Verification (Requirement 5)
# --------------------------------------------------------------------------


def run_live_verification(entries: List[ParsedEntry], timeout: int = 5) -> List[Dict[str, Any]]:
    """Optional informational probe of documentation URLs.

    Never deletes or alters entries. Network errors produce warnings,
    not catalogue disqualification.
    """
    results: List[Dict[str, Any]] = []
    headers = {"User-Agent": "Public-APIs-Offline-Checker/1.0 (+https://github.com/public-apis)"}

    selected = [e for e in entries if e.is_selected]
    for e in selected:
        status_code: Optional[int] = None
        message = ""
        try:
            req = urllib.request.Request(e.doc_url, headers=headers, method="HEAD")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = resp.status
                message = "Reachable (HEAD)"
        except urllib.error.HTTPError as http_err:
            status_code = http_err.code
            message = f"HTTP {http_err.code}"
        except urllib.error.URLError as url_err:
            message = f"URL Error: {url_err.reason}"
        except Exception as exc:
            message = f"Request error: {exc}"

        results.append({
            "name": e.api_name,
            "url": e.doc_url,
            "status_code": status_code,
            "message": message,
            "action": "none (informational only; one failed request never removes a link)",
        })

    return results


# --------------------------------------------------------------------------
# Network Guard for Offline Self-Test (Requirement 4)
# --------------------------------------------------------------------------


class NetworkDisabled(RuntimeError):
    """Raised whenever a network connection is attempted while the guard is active."""

    pass


@contextlib.contextmanager
def network_disabled() -> Iterator[None]:
    """Disable socket connections and DNS lookups for offline testing."""

    def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise NetworkDisabled("Network access attempted during offline check")

    saved_socket_connect = socket.socket.connect
    saved_socket_connect_ex = socket.socket.connect_ex
    saved_create_connection = socket.create_connection
    saved_getaddrinfo = socket.getaddrinfo
    saved_gethostbyname = socket.gethostbyname

    socket.socket.connect = refuse  # type: ignore[assignment]
    socket.socket.connect_ex = refuse  # type: ignore[assignment]
    socket.create_connection = refuse  # type: ignore[assignment]
    socket.getaddrinfo = refuse  # type: ignore[assignment]
    socket.gethostbyname = refuse  # type: ignore[assignment]

    try:
        yield
    finally:
        socket.socket.connect = saved_socket_connect
        socket.socket.connect_ex = saved_socket_connect_ex
        socket.create_connection = saved_create_connection
        socket.getaddrinfo = saved_getaddrinfo
        socket.gethostbyname = saved_gethostbyname


# --------------------------------------------------------------------------
# Offline Self-Test Suite (Requirement 4)
# --------------------------------------------------------------------------


class OfflineTestSuite(unittest.TestCase):
    """Test suite executing offline fixtures with strict assertions."""

    def setUp(self) -> None:
        if not FIXTURES_DIR.exists():
            self.fail(f"Fixtures directory not found: {FIXTURES_DIR}")

    def load_fixture(self, filename: str) -> str:
        filepath = FIXTURES_DIR / filename
        self.assertTrue(filepath.exists(), f"Missing fixture file: {filepath}")
        return filepath.read_text(encoding="utf-8")

    def test_01_valid_music_fixture(self) -> None:
        """Fixture 1: Valid Music table with 3 assigned entries must pass."""
        text = self.load_fixture("01_valid_music.md")
        with network_disabled():
            report = parse_music_table(text)
        self.assertTrue(report.passed, f"Expected pass, got errors: {report.global_errors}")
        self.assertEqual(report.selected_entries_found, 3)
        self.assertEqual(report.valid_selected_entries, 3)
        self.assertEqual(report.error_count, 0)

    def test_02_malformed_table_fixture(self) -> None:
        """Fixture 2: Malformed row missing closing pipe must be rejected."""
        text = self.load_fixture("02_malformed_table.md")
        with network_disabled():
            report = parse_music_table(text)
        self.assertFalse(report.passed)
        self.assertTrue(report.error_count > 0)
        # Check that unclosed pipe is identified
        all_errors = [err for e in report.entries for err in e.errors] + report.global_errors
        self.assertTrue(any("Row must end with '|'" in err for err in all_errors))

    def test_03_missing_column_fixture(self) -> None:
        """Fixture 3: Rows with missing columns (4 instead of 5) must be rejected."""
        text = self.load_fixture("03_missing_column.md")
        with network_disabled():
            report = parse_music_table(text)
        self.assertFalse(report.passed)
        all_errors = [err for e in report.entries for err in e.errors]
        self.assertTrue(any("must have exactly 5 columns" in err for err in all_errors))

    def test_04_invalid_auth_fixture(self) -> None:
        """Fixture 4: Invalid auth options and missing backticks must be rejected."""
        text = self.load_fixture("04_invalid_auth.md")
        with network_disabled():
            report = parse_music_table(text)
        self.assertFalse(report.passed)
        all_errors = [err for e in report.entries for err in e.errors]
        self.assertTrue(any("Invalid Auth option" in err for err in all_errors))
        self.assertTrue(any("is not enclosed in `backticks`" in err for err in all_errors))

    def test_05_invalid_https_cors_fixture(self) -> None:
        """Fixture 5: Invalid HTTPS and CORS values must be rejected."""
        text = self.load_fixture("05_invalid_https_cors.md")
        with network_disabled():
            report = parse_music_table(text)
        self.assertFalse(report.passed)
        all_errors = [err for e in report.entries for err in e.errors]
        self.assertTrue(any("Invalid HTTPS option" in err for err in all_errors))
        self.assertTrue(any("Invalid CORS option" in err for err in all_errors))

    def test_06_duplicate_entry_fixture(self) -> None:
        """Fixture 6: Duplicate selected entry (7digital) must be rejected."""
        text = self.load_fixture("06_duplicate_entry.md")
        with network_disabled():
            report = parse_music_table(text)
        self.assertFalse(report.passed)
        all_errors = report.global_errors + [err for e in report.entries for err in e.errors]
        self.assertTrue(any("Duplicate selected entry '7digital'" in err for err in all_errors))

    def test_07_invalid_url_fixture(self) -> None:
        """Fixture 7: HTTP instead of HTTPS, invalid scheme, unencoded spaces must be rejected."""
        text = self.load_fixture("07_invalid_url.md")
        with network_disabled():
            report = parse_music_table(text)
        self.assertFalse(report.passed)
        all_errors = [err for e in report.entries for err in e.errors]
        self.assertTrue(any("uses 'http://' scheme while HTTPS is marked 'Yes'" in err for err in all_errors))
        self.assertTrue(any("Invalid URL scheme" in err for err in all_errors))
        self.assertTrue(any("unencoded whitespace" in err for err in all_errors))

    def test_08_unusual_url_fixture(self) -> None:
        """Fixture 8: Legal unusual URL characters (queries, fragments, parens, %-encodings) must pass."""
        text = self.load_fixture("08_unusual_url.md")
        with network_disabled():
            report = parse_music_table(text)
        self.assertTrue(report.passed, f"Expected pass, got errors: {[e.errors for e in report.entries]}")
        self.assertEqual(report.valid_selected_entries, 3)

    def test_09_empty_or_missing_category_fixture(self) -> None:
        """Fixture 9: Missing Music category must report category missing error."""
        text = self.load_fixture("09_empty_or_missing_category.md")
        with network_disabled():
            report = parse_music_table(text)
        self.assertFalse(report.passed)
        self.assertTrue(any("not found" in err for err in report.global_errors))

    def test_network_guard_active(self) -> None:
        """Verify that any attempt to make network calls in self-test triggers NetworkDisabled."""
        with network_disabled():
            with self.assertRaises(NetworkDisabled):
                urllib.request.urlopen("https://example.com", timeout=1)

    def test_live_readme_selection(self) -> None:
        """Verify that the repository README.md contains valid entries for all three selected APIs."""
        if not DEFAULT_README.exists():
            self.skipTest(f"README.md not found at {DEFAULT_README}")
        content = DEFAULT_README.read_text(encoding="utf-8")
        with network_disabled():
            report = parse_music_table(content)
        self.assertTrue(report.passed, f"README validation failed: {report.global_errors}")
        self.assertEqual(report.selected_entries_found, 3)
        self.assertEqual(report.valid_selected_entries, 3)


def run_self_tests() -> int:
    """Execute all self-tests and return appropriate exit code."""
    suite = unittest.TestLoader().loadTestsFromTestCase(OfflineTestSuite)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


# --------------------------------------------------------------------------
# Main CLI Interface
# --------------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"{TASK_ID} - Offline Music Category Table Checker for public-apis"
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run offline test suite against fixtures with network disabled",
    )
    parser.add_argument(
        "--readme",
        type=Path,
        default=DEFAULT_README,
        help=f"Path to README.md file (default: {DEFAULT_README})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output structured validation results in JSON format",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run optional informational network probe for selected URLs",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=5,
        help="Timeout in seconds for optional live requests (default: 5)",
    )

    args = parser.parse_args(argv)

    if args.self_test:
        print(f"[*] Running {TASK_ID} offline self-tests with network disabled...")
        return run_self_tests()

    if not args.readme.exists():
        sys.stderr.write(f"Error: Specified README file not found: {args.readme}\n")
        return 1

    content = args.readme.read_text(encoding="utf-8")
    report = parse_music_table(content)

    if args.live:
        live_results = run_live_verification(report.entries, timeout=args.timeout)
        if args.json:
            out_data = report.to_dict()
            out_data["live_verification"] = live_results
            print(json.dumps(out_data, indent=2, ensure_ascii=False))
        else:
            print(render_report(report))
            print("\nOptional Live Verification Results (Informational Only):")
            print("-" * 70)
            for item in live_results:
                print(f"  • {item['name']}: {item['message']} ({item['url']})")
            print("-" * 70)
    else:
        if args.json:
            print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        else:
            print(render_report(report))

    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
