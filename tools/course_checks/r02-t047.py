#!/usr/bin/env python3
"""R02-T047 - Formatting & Ordering Checker: Sports & Fitness.

Self-contained checker using only the Python standard library to parse and
validate Markdown formatting, table structure, link syntax, heading hierarchy,
Unicode preservation, and alphabetical ordering in the Sports & Fitness section:
  1. 5DollarFootball: https://5dollarfootballapi.com/
  2. AcesAPI: https://acesapi.com/docs
  3. API-FOOTBALL: https://www.api-football.com/documentation-v3

Requirements:
- Markdown table structure (delimiters, 5 columns, padding, separator).
- Markdown link syntax [Title](URL) with Unicode & special character preservation.
- Heading hierarchy (must be H3 '### Sports & Fitness').
- Alphabetical ordering validation using case-insensitive title comparisons.
- Description length constraint (<= 100 characters).
- Preserves original 1-based source line numbers.
- Offline self-test suite covering 10 distinct fixtures.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unittest
import urllib.parse
from dataclasses import asdict, dataclass, field
from pathlib import Path
from string import punctuation
from typing import Any, Dict, List, Optional, Tuple

TASK_ID = "R02-T047"
CATEGORY_NAME = "Sports & Fitness"
SELECTED_APIS = ("5DollarFootball", "AcesAPI", "API-FOOTBALL")

REQUIRED_COLUMNS = 5
MAX_DESCRIPTION_LENGTH = 100
AUTH_KEYS = ("apiKey", "OAuth", "X-Mashape-Key", "No", "User-Agent")
HTTPS_KEYS = ("Yes", "No")
CORS_KEYS = ("Yes", "No", "Unknown")

FORBIDDEN_TRAILING_PUNCTUATION = set(punctuation.replace("()", ""))

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_README = REPO_ROOT / "README.md"
FIXTURES_DIR = REPO_ROOT / "work" / TASK_ID / "fixtures"


@dataclass
class ParsedEntry:
    """Represents a row parsed from the Sports & Fitness table."""

    line_number: int
    raw_line: str
    api_name: str = ""
    url: str = ""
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
        return asdict(self)


@dataclass
class FormattingReport:
    """Detailed validation report of the section."""

    category: str
    heading_valid: bool
    ordering_valid: bool
    total_entries: int
    selected_entries_found: int
    valid_selected_entries: int
    entries: List[ParsedEntry] = field(default_factory=list)
    global_errors: List[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        if not self.heading_valid or not self.ordering_valid or self.global_errors:
            return False
        if self.selected_entries_found < len(SELECTED_APIS):
            return False
        return all(e.is_valid for e in self.entries if e.is_selected)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": TASK_ID,
            "category": self.category,
            "passed": self.passed,
            "heading_valid": self.heading_valid,
            "ordering_valid": self.ordering_valid,
            "total_entries": self.total_entries,
            "selected_entries_found": self.selected_entries_found,
            "valid_selected_entries": self.valid_selected_entries,
            "global_errors": self.global_errors,
            "entries": [e.to_dict() for e in self.entries],
        }


def error_msg(line: int, msg: str) -> str:
    """Format standard error string with 1-based source line number."""
    return f"(L{line:04d}) {msg}"


# --------------------------------------------------------------------------
# Validation Functions (STEP 2 & 3)
# --------------------------------------------------------------------------


def validate_heading_hierarchy(content: str) -> Tuple[Optional[int], Optional[int], bool, List[str]]:
    """Validate that the category heading is strictly an H3 '### Sports & Fitness'.

    Returns: (start_idx, end_idx, heading_valid, errors)
    """
    lines = content.splitlines()
    start_idx: Optional[int] = None
    end_idx: Optional[int] = None
    errors: List[str] = []
    heading_valid = False

    # Look for any heading mentioning Sports & Fitness
    any_heading_re = re.compile(r"^(#{1,6})\s+Sports\s+&\s+Fitness\b", re.IGNORECASE)
    next_heading_re = re.compile(r"^#{2,3}\s+\w+")

    for i, line in enumerate(lines):
        m = any_heading_re.match(line.strip())
        if m:
            start_idx = i
            line_no = i + 1
            hashes = m.group(1)
            if hashes == "###":
                heading_valid = True
            else:
                heading_valid = False
                errors.append(
                    error_msg(
                        line_no,
                        f"Heading hierarchy violation: category must use H3 ('###'), found '{hashes}' ({len(hashes)} hashes)",
                    )
                )
            break

    if start_idx is None:
        errors.append(f"Category '{CATEGORY_NAME}' heading not found in document")
        return None, None, False, errors

    # Find end of section
    for i in range(start_idx + 1, len(lines)):
        if next_heading_re.match(lines[i].strip()):
            end_idx = i
            break

    if end_idx is None:
        end_idx = len(lines)

    return start_idx, end_idx, heading_valid, errors


def validate_table_delimiters(raw_line: str, line_no: int) -> List[str]:
    """Validate table row starts and ends with '|'."""
    errors: List[str] = []
    stripped = raw_line.strip()
    if not stripped.startswith("|"):
        errors.append(error_msg(line_no, "Row must start with '|'"))
    if not stripped.endswith("|"):
        errors.append(error_msg(line_no, "Row must end with '|'"))
    return errors


def validate_columns(segments: List[str], line_no: int) -> List[str]:
    """Validate table row contains exactly 5 columns."""
    errors: List[str] = []
    if len(segments) != REQUIRED_COLUMNS:
        errors.append(
            error_msg(
                line_no,
                f"Row has {len(segments)} columns, expected exactly {REQUIRED_COLUMNS}",
            )
        )
    return errors


def validate_cell_padding(raw_line: str, line_no: int) -> List[str]:
    """Validate that every table cell starts and ends with exactly 1 space."""
    errors: List[str] = []
    stripped = raw_line.strip()
    if not (stripped.startswith("|") and stripped.endswith("|")):
        return errors

    cells = raw_line.split("|")[1:-1]
    for idx, cell in enumerate(cells):
        if not cell.strip():
            continue
        left_spaces = len(cell) - len(cell.lstrip())
        right_spaces = len(cell) - len(cell.rstrip())
        if left_spaces != 1 or right_spaces != 1:
            errors.append(
                error_msg(
                    line_no,
                    f"Column {idx + 1} must start and end with exactly 1 space (found {left_spaces} leading, {right_spaces} trailing)",
                )
            )
    return errors


def parse_markdown_link(text: str) -> Optional[Tuple[str, str]]:
    """Parse '[Title](URL)' preserving non-ASCII Unicode and complex URLs."""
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


def validate_markdown_link_syntax(raw_title: str, line_no: int) -> Tuple[Optional[str], Optional[str], List[str]]:
    """Validate Markdown link syntax and reject invalid structures."""
    errors: List[str] = []
    parsed = parse_markdown_link(raw_title)
    if not parsed:
        errors.append(
            error_msg(
                line_no,
                f"Invalid Markdown link syntax for entry title: '{raw_title}'. Expected format '[Title](URL)'",
            )
        )
        return None, None, errors

    title, url = parsed
    if title.upper().endswith(" API"):
        errors.append(
            error_msg(
                line_no,
                f"Entry title '{title}' must not end with '... API'",
            )
        )

    # Basic URL sanity check (spaces must be encoded)
    if " " in url:
        errors.append(
            error_msg(
                line_no,
                f"URL '{url}' contains unencoded spaces; spaces must be percent-encoded",
            )
        )

    return title, url, errors


def validate_description(description: str, line_no: int) -> List[str]:
    """Validate description length <= 100 chars, capitalized first char, no forbidden punctuation."""
    errors: List[str] = []
    if not description:
        errors.append(error_msg(line_no, "Description cannot be empty"))
        return errors

    first_char = description[0]
    if first_char.upper() != first_char:
        errors.append(
            error_msg(
                line_no,
                f"First character of description '{first_char}' is not capitalized",
            )
        )

    desc_len = len(description)
    if desc_len > MAX_DESCRIPTION_LENGTH:
        errors.append(
            error_msg(
                line_no,
                f"Description length ({desc_len}) exceeds limit of {MAX_DESCRIPTION_LENGTH} characters",
            )
        )

    last_char = description[-1]
    if last_char in FORBIDDEN_TRAILING_PUNCTUATION:
        errors.append(
            error_msg(
                line_no,
                f"Description should not end with punctuation mark '{last_char}'",
            )
        )

    return errors


def validate_auth(auth: str, line_no: int) -> List[str]:
    """Validate Auth option and backtick enclosure."""
    errors: List[str] = []
    if not auth:
        errors.append(error_msg(line_no, "Auth column cannot be empty"))
        return errors

    backtick = "`"
    if auth == "No":
        clean_auth = "No"
    else:
        if not (auth.startswith(backtick) and auth.endswith(backtick) and len(auth) >= 3):
            errors.append(
                error_msg(
                    line_no,
                    f"Auth value '{auth}' is not enclosed in `backticks`",
                )
            )
        clean_auth = auth.replace(backtick, "").strip()

    if clean_auth not in AUTH_KEYS:
        errors.append(
            error_msg(
                line_no,
                f"Invalid Auth option '{clean_auth}'. Accepted: {', '.join(AUTH_KEYS)}",
            )
        )

    return errors


def validate_https(https: str, line_no: int) -> List[str]:
    """Validate HTTPS option."""
    errors: List[str] = []
    if https not in HTTPS_KEYS:
        errors.append(
            error_msg(
                line_no,
                f"Invalid HTTPS option '{https}'. Accepted: {', '.join(HTTPS_KEYS)}",
            )
        )
    return errors


def validate_cors(cors: str, line_no: int) -> List[str]:
    """Validate CORS option."""
    errors: List[str] = []
    if cors not in CORS_KEYS:
        errors.append(
            error_msg(
                line_no,
                f"Invalid CORS option '{cors}'. Accepted: {', '.join(CORS_KEYS)}",
            )
        )
    return errors


def validate_alphabetical_ordering(entries: List[Tuple[int, str]]) -> Tuple[bool, List[str]]:
    """Validate alphabetical ordering of entries using repository's case-insensitive rule.

    entries is a list of (line_no, title).
    """
    errors: List[str] = []
    if len(entries) <= 1:
        return True, errors

    # CONTRIBUTING.md / scripts/validate/format.py rule: title.upper()
    keys = [t.upper() for _, t in entries]
    is_ordered = True

    for i in range(1, len(entries)):
        prev_line, prev_title = entries[i - 1]
        curr_line, curr_title = entries[i]
        if keys[i] < keys[i - 1]:
            is_ordered = False
            errors.append(
                error_msg(
                    curr_line,
                    f"Alphabetical ordering violation: '{curr_title}' should not appear after '{prev_title}' (line {prev_line})",
                )
            )

    return is_ordered, errors


# --------------------------------------------------------------------------
# Main Section Parser
# --------------------------------------------------------------------------


def parse_sports_and_fitness_section(content: str) -> FormattingReport:
    """Parse and validate the Sports & Fitness section in the provided Markdown content."""
    start_idx, end_idx, heading_valid, heading_errors = validate_heading_hierarchy(content)

    if start_idx is None or end_idx is None:
        return FormattingReport(
            category=CATEGORY_NAME,
            heading_valid=False,
            ordering_valid=False,
            total_entries=0,
            selected_entries_found=0,
            valid_selected_entries=0,
            global_errors=heading_errors,
        )

    lines = content.splitlines()[start_idx:end_idx]
    global_errors: List[str] = list(heading_errors)

    header_found = False
    delimiter_found = False
    table_lines: List[Tuple[int, str]] = []

    for rel_idx, line in enumerate(lines):
        abs_line_no = start_idx + rel_idx + 1
        stripped = line.strip()

        if "[⬆ Back to Index]" in stripped or stripped.startswith("<br"):
            continue

        if not header_found:
            if "API" in stripped and "Description" in stripped and "Auth" in stripped:
                header_found = True
            continue

        if not delimiter_found:
            if stripped.startswith("|") and "---" in stripped:
                delimiter_found = True
                continue
            elif stripped.startswith("|"):
                delimiter_found = True
                table_lines.append((abs_line_no, line))
        else:
            if stripped.startswith("|"):
                table_lines.append((abs_line_no, line))

    if not header_found:
        global_errors.append(
            error_msg(start_idx + 1, f"Table header missing in category '{CATEGORY_NAME}'")
        )
        return FormattingReport(
            category=CATEGORY_NAME,
            heading_valid=heading_valid,
            ordering_valid=False,
            total_entries=0,
            selected_entries_found=0,
            valid_selected_entries=0,
            global_errors=global_errors,
        )

    entries: List[ParsedEntry] = []
    titles_for_ordering: List[Tuple[int, str]] = []

    for line_no, raw_line in table_lines:
        entry = ParsedEntry(line_number=line_no, raw_line=raw_line)

        # Check delimiters
        delim_errs = validate_table_delimiters(raw_line, line_no)
        entry.errors.extend(delim_errs)

        # Check padding
        padding_errs = validate_cell_padding(raw_line, line_no)
        entry.errors.extend(padding_errs)

        raw_segments = raw_line.split("|")
        if raw_line.strip().startswith("|") and raw_line.strip().endswith("|"):
            segments = [s.strip() for s in raw_segments[1:-1]]
        else:
            segments = [s.strip() for s in raw_segments if s.strip()]

        col_errs = validate_columns(segments, line_no)
        if col_errs:
            entry.errors.extend(col_errs)
            entries.append(entry)
            continue

        raw_title, desc, auth, https_val, cors = segments[:5]
        entry.description = desc
        entry.auth = auth
        entry.https = https_val
        entry.cors = cors

        title, url, link_errs = validate_markdown_link_syntax(raw_title, line_no)
        entry.errors.extend(link_errs)

        if title:
            entry.api_name = title
            entry.url = url or ""
            titles_for_ordering.append((line_no, title))
            if title in SELECTED_APIS:
                entry.is_selected = True

        entry.errors.extend(validate_description(desc, line_no))
        entry.errors.extend(validate_auth(auth, line_no))
        entry.errors.extend(validate_https(https_val, line_no))
        entry.errors.extend(validate_cors(cors, line_no))

        entries.append(entry)

    # Validate alphabetical ordering
    ordering_valid, ordering_errors = validate_alphabetical_ordering(titles_for_ordering)
    global_errors.extend(ordering_errors)

    selected_entries = [e for e in entries if e.is_selected]
    valid_selected = [e for e in selected_entries if e.is_valid]

    # Verify all 3 assigned entries are found
    found_names = {e.api_name for e in selected_entries}
    for req_name in SELECTED_APIS:
        if req_name not in found_names:
            global_errors.append(
                f"Assigned API entry '{req_name}' was not found in the '{CATEGORY_NAME}' table"
            )

    return FormattingReport(
        category=CATEGORY_NAME,
        heading_valid=heading_valid,
        ordering_valid=ordering_valid,
        total_entries=len(entries),
        selected_entries_found=len(selected_entries),
        valid_selected_entries=len(valid_selected),
        entries=entries,
        global_errors=global_errors,
    )


def render_report(report: FormattingReport) -> str:
    """Format validation results into a human-readable text report."""
    lines: List[str] = []
    lines.append("=" * 76)
    lines.append(f"{TASK_ID} - FORMATTING & ORDERING REPORT: {CATEGORY_NAME.upper()}")
    lines.append("=" * 76)
    lines.append(f"Category:                {report.category}")
    lines.append(f"Heading Hierarchy:       {'VALID (H3)' if report.heading_valid else 'INVALID'}")
    lines.append(f"Alphabetical Ordering:   {'VALID' if report.ordering_valid else 'INVALID'}")
    lines.append(f"Total Entries Checked:   {report.total_entries}")
    lines.append(f"Selected Entries Found:  {report.selected_entries_found} of {len(SELECTED_APIS)}")
    lines.append(f"Valid Selected Entries:  {report.valid_selected_entries}")
    lines.append(f"Overall Status:          {'PASS' if report.passed else 'FAIL'}")
    lines.append("-" * 76)

    if report.global_errors:
        lines.append("Section & Ordering Errors:")
        for err in report.global_errors:
            lines.append(f"  [!] {err}")
        lines.append("-" * 76)

    lines.append("Selected Entries Status:")
    selected = [e for e in report.entries if e.is_selected]
    if not selected:
        lines.append("  (No selected entries found)")
    else:
        for e in selected:
            status = "VALID" if e.is_valid else "INVALID"
            lines.append(f"  • Line {e.line_number:04d} | {e.api_name:<20} | Status: {status}")
            lines.append(f"    URL:         {e.url}")
            lines.append(f"    Description: {e.description}")
            lines.append(f"    Auth:        {e.auth} | HTTPS: {e.https} | CORS: {e.cors}")
            if e.errors:
                for err in e.errors:
                    lines.append(f"    ERROR:   {err}")
    lines.append("=" * 76)
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Offline Self-Test Suite (STEP 4 & 5)
# --------------------------------------------------------------------------


class OfflineFormattingTestSuite(unittest.TestCase):
    """Test suite running offline against all 10 focused fixtures."""

    def load_fixture(self, filename: str) -> str:
        filepath = FIXTURES_DIR / filename
        self.assertTrue(filepath.exists(), f"Missing fixture file: {filepath}")
        return filepath.read_text(encoding="utf-8")

    def test_01_valid_table(self) -> None:
        """Fixture 1: Valid Markdown table must pass all validations."""
        content = self.load_fixture("01_valid_table.md")
        report = parse_sports_and_fitness_section(content)
        self.assertTrue(report.passed, f"Errors: {report.global_errors}")
        self.assertEqual(report.selected_entries_found, 3)
        self.assertEqual(report.valid_selected_entries, 3)
        self.assertTrue(report.heading_valid)
        self.assertTrue(report.ordering_valid)

    def test_02_malformed_row(self) -> None:
        """Fixture 2: Malformed row missing closing pipe must be rejected."""
        content = self.load_fixture("02_malformed_row.md")
        report = parse_sports_and_fitness_section(content)
        self.assertFalse(report.passed)
        all_errs = [err for e in report.entries for err in e.errors] + report.global_errors
        self.assertTrue(any("Row must end with '|'" in err for err in all_errs))

    def test_03_wrong_column_count(self) -> None:
        """Fixture 3: Row with 4 columns instead of 5 must be rejected."""
        content = self.load_fixture("03_wrong_column_count.md")
        report = parse_sports_and_fitness_section(content)
        self.assertFalse(report.passed)
        all_errs = [err for e in report.entries for err in e.errors] + report.global_errors
        self.assertTrue(any("expected exactly 5" in err for err in all_errs))

    def test_04_invalid_markdown_link(self) -> None:
        """Fixture 4: Malformed link syntax must be rejected."""
        content = self.load_fixture("04_invalid_markdown_link.md")
        report = parse_sports_and_fitness_section(content)
        self.assertFalse(report.passed)
        all_errs = [err for e in report.entries for err in e.errors]
        self.assertTrue(any("Invalid Markdown link syntax" in err for err in all_errs))

    def test_05_valid_markdown_links(self) -> None:
        """Fixture 5: Valid links with complex queries and fragments must pass."""
        content = self.load_fixture("05_valid_markdown_links.md")
        report = parse_sports_and_fitness_section(content)
        self.assertTrue(report.passed, f"Errors: {report.global_errors}")
        self.assertEqual(report.valid_selected_entries, 3)

    def test_06_unicode_text(self) -> None:
        """Fixture 6: Non-English Unicode text (Portuguese, German, etc.) must be preserved and valid."""
        content = self.load_fixture("06_unicode_text.md")
        report = parse_sports_and_fitness_section(content)
        self.assertTrue(report.passed, f"Errors: {report.global_errors}")
        names = {e.api_name for e in report.entries}
        # Check non-English unicode text preservation
        self.assertTrue(any("Fútbol" in e.description or "Fundação" in e.api_name for e in report.entries))

    def test_07_incorrect_heading_hierarchy(self) -> None:
        """Fixture 7: Heading with ## instead of ### must trigger heading violation."""
        content = self.load_fixture("07_incorrect_heading_hierarchy.md")
        report = parse_sports_and_fitness_section(content)
        self.assertFalse(report.passed)
        self.assertFalse(report.heading_valid)
        self.assertTrue(any("Heading hierarchy violation" in err for err in report.global_errors))

    def test_08_correct_alphabetical_ordering(self) -> None:
        """Fixture 8: Correct alphabetical order (5DollarFootball, AcesAPI, API-FOOTBALL) passes."""
        content = self.load_fixture("08_correct_alphabetical_ordering.md")
        report = parse_sports_and_fitness_section(content)
        self.assertTrue(report.ordering_valid)

    def test_09_incorrect_alphabetical_ordering(self) -> None:
        """Fixture 9: Out-of-order entries must be rejected with source line numbers."""
        content = self.load_fixture("09_incorrect_alphabetical_ordering.md")
        report = parse_sports_and_fitness_section(content)
        self.assertFalse(report.passed)
        self.assertFalse(report.ordering_valid)
        self.assertTrue(any("Alphabetical ordering violation" in err for err in report.global_errors))

    def test_10_description_too_long(self) -> None:
        """Fixture 10: Description exceeding 100 characters must be rejected."""
        content = self.load_fixture("10_description_too_long.md")
        report = parse_sports_and_fitness_section(content)
        self.assertFalse(report.passed)
        all_errs = [err for e in report.entries for err in e.errors]
        self.assertTrue(any("exceeds limit of 100 characters" in err for err in all_errs))

    def test_11_live_readme_section(self) -> None:
        """Verify repository README.md contains valid Sports & Fitness entries."""
        if not DEFAULT_README.exists():
            self.skipTest("README.md not found")
        content = DEFAULT_README.read_text(encoding="utf-8")
        report = parse_sports_and_fitness_section(content)
        self.assertTrue(report.heading_valid)
        self.assertEqual(report.selected_entries_found, 3)
        self.assertEqual(report.valid_selected_entries, 3)


def run_self_tests() -> int:
    """Run all offline unit tests and return exit code."""
    suite = unittest.TestLoader().loadTestsFromTestCase(OfflineFormattingTestSuite)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


# --------------------------------------------------------------------------
# CLI Interface
# --------------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"{TASK_ID} - Sports & Fitness Formatting & Ordering Checker"
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Execute offline fixture test suite",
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
        help="Output structured report in JSON format",
    )

    args = parser.parse_args(argv)

    if args.self_test:
        print(f"[*] Running {TASK_ID} offline self-tests...")
        return run_self_tests()

    if not args.readme.exists():
        sys.stderr.write(f"Error: Specified README file not found: {args.readme}\n")
        return 1

    content = args.readme.read_text(encoding="utf-8")
    report = parse_sports_and_fitness_section(content)

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(render_report(report))

    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
