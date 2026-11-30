#!/usr/bin/env python3
"""R02-T046 - Failure Classification Checker: Dictionaries.

Standard-library-only checker to parse, inspect, and correctly classify HTTP
response outcomes and failure modes for the three assigned dictionary APIs:
  1. Chinese Character Web: http://ccdb.hemiola.com/
  2. Chinese Text Project: https://ctext.org/tools/api
  3. Collins: https://api.collinsdictionary.com/api/v1/documentation/html/

Failure Classifications:
  - SUCCESS (HTTP 200)
  - FORBIDDEN (HTTP 403, e.g. Cloudflare/firewall challenge)
  - MISSING_RESOURCE (HTTP 404/410)
  - RATE_LIMITED (HTTP 429)
  - SUCCESS_GET_FALLBACK (HEAD 405/501 followed by GET 200)
  - TIMEOUT (Request timeout)
  - DNS_FAILURE (Domain resolution failure)
  - OTHER_HTTP_ERROR (Other HTTP status codes, e.g. 5xx)
  - NETWORK_ERROR (Other transport/connection errors)

Requirements:
  - Start with HEAD request; if 405/501, retry with GET.
  - A 403, 429, timeout, or DNS failure must never be classified as missing resource.
  - Retain 1-based README source line numbers.
  - Full offline self-test suite with socket/DNS network guard.
  - Separate live-check mode for the 3 selected entries.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import socket
import ssl
import sys
import unittest
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

TASK_ID = "R02-T046"
CATEGORY_NAME = "Dictionaries"
SELECTED_APIS = {
    "Chinese Character Web": "http://ccdb.hemiola.com/",
    "Chinese Text Project": "https://ctext.org/tools/api",
    "Collins": "https://api.collinsdictionary.com/api/v1/documentation/html/",
}

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_README = REPO_ROOT / "README.md"
FIXTURES_DIR = REPO_ROOT / "work" / TASK_ID / "fixtures"

USER_AGENT = "Public-APIs-Failure-Classifier/1.0 (+https://github.com/public-apis)"

# --------------------------------------------------------------------------
# Failure Classifications
# --------------------------------------------------------------------------

CLASSIFICATION_SUCCESS = "SUCCESS"
CLASSIFICATION_FORBIDDEN = "FORBIDDEN"
CLASSIFICATION_MISSING = "MISSING_RESOURCE"
CLASSIFICATION_RATE_LIMITED = "RATE_LIMITED"
CLASSIFICATION_GET_FALLBACK = "SUCCESS_GET_FALLBACK"
CLASSIFICATION_TIMEOUT = "TIMEOUT"
CLASSIFICATION_DNS_FAILURE = "DNS_FAILURE"
CLASSIFICATION_OTHER_HTTP = "OTHER_HTTP_ERROR"
CLASSIFICATION_NETWORK_ERROR = "NETWORK_ERROR"

ALL_CLASSIFICATIONS = (
    CLASSIFICATION_SUCCESS,
    CLASSIFICATION_FORBIDDEN,
    CLASSIFICATION_MISSING,
    CLASSIFICATION_RATE_LIMITED,
    CLASSIFICATION_GET_FALLBACK,
    CLASSIFICATION_TIMEOUT,
    CLASSIFICATION_DNS_FAILURE,
    CLASSIFICATION_OTHER_HTTP,
    CLASSIFICATION_NETWORK_ERROR,
)


@dataclass
class CheckResult:
    """Detailed result of checking a single URL."""

    api_name: str
    url: str
    line_number: int
    classification: str
    status_code: Optional[int]
    method_used: str
    fallback_used: bool
    detail: str
    action_recommendation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DictionaryEntry:
    """Represents a row parsed from the Dictionaries section."""

    line_number: int
    api_name: str
    url: str
    description: str
    auth: str
    https: str
    cors: str
    is_selected: bool = False


# --------------------------------------------------------------------------
# Markdown Parsing (Section 2 & 8)
# --------------------------------------------------------------------------


def parse_markdown_link(text: str) -> Optional[Tuple[str, str]]:
    """Extract (title, url) from '[Title](URL)' handling parenthesis safely."""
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


def extract_dictionary_entries(content: str) -> List[DictionaryEntry]:
    """Locate the ### Dictionaries section and extract entries with source line numbers."""
    lines = content.splitlines()
    dict_start: Optional[int] = None
    dict_end: Optional[int] = None

    category_regex = re.compile(r"^#{2,3}\s+Dictionaries\b", re.IGNORECASE)
    next_header_regex = re.compile(r"^#{2,3}\s+\w+")

    for i, line in enumerate(lines):
        if dict_start is None:
            if category_regex.match(line.strip()):
                dict_start = i
        else:
            if next_header_regex.match(line.strip()):
                dict_end = i
                break

    if dict_start is None:
        return []

    if dict_end is None:
        dict_end = len(lines)

    entries: List[DictionaryEntry] = []
    header_found = False

    for idx in range(dict_start, dict_end):
        line = lines[idx]
        abs_line = idx + 1
        stripped = line.strip()

        if not header_found:
            if "API" in stripped and "Description" in stripped:
                header_found = True
            continue

        if not stripped.startswith("|"):
            continue

        # Skip separator line (e.g. |:---|:---|)
        if "---" in stripped:
            continue

        parts = [p.strip() for p in stripped.split("|")[1:-1]]
        if len(parts) < 5:
            continue

        raw_title, desc, auth, https_val, cors = parts[:5]
        link_info = parse_markdown_link(raw_title)
        if not link_info:
            continue

        name, url = link_info
        is_sel = name in SELECTED_APIS
        entries.append(
            DictionaryEntry(
                line_number=abs_line,
                api_name=name,
                url=url,
                description=desc,
                auth=auth,
                https=https_val,
                cors=cors,
                is_selected=is_sel,
            )
        )

    return entries


# --------------------------------------------------------------------------
# HTTP Request & Failure Classification (Section 3)
# --------------------------------------------------------------------------

# Type alias for custom mock transport in offline tests:
# transport_fn(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]
TransportCallable = Callable[[str, str], Tuple[int, Dict[str, str], Optional[Exception]]]


def default_transport(url: str, method: str, timeout: int) -> Tuple[int, Dict[str, str], Optional[Exception]]:
    """Live HTTP transport using urllib.request with redirects and headers."""
    headers = {"User-Agent": USER_AGENT}
    req = urllib.request.Request(url, headers=headers, method=method)
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            resp_headers = dict(resp.headers.items())
            return resp.status, resp_headers, None
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers.items()), err
    except Exception as exc:
        return 0, {}, exc


def classify_response(
    status_code: int,
    method: str,
    fallback_used: bool,
    exc: Optional[Exception],
) -> Tuple[str, str, str]:
    """Classify response into one of the 9 strict categories with actionable recommendation.

    Returns: (classification, detail_message, action_recommendation)
    """
    if exc is None:
        if status_code == 200:
            if fallback_used:
                return (
                    CLASSIFICATION_GET_FALLBACK,
                    f"HTTP 200 via {method} fallback (HEAD returned 405/501)",
                    "KEEP (active, responds to GET)",
                )
            return (
                CLASSIFICATION_SUCCESS,
                f"HTTP 200 OK via {method}",
                "KEEP (active)",
            )
        # Catch unexpected 2xx/3xx returned as success
        if 200 <= status_code < 400:
            return (
                CLASSIFICATION_SUCCESS,
                f"HTTP {status_code} via {method}",
                "KEEP (reachable)",
            )

    # Handle HTTP Error statuses
    if status_code == 403:
        return (
            CLASSIFICATION_FORBIDDEN,
            "HTTP 403 Forbidden (access restricted or WAF/anti-bot challenge; resource exists)",
            "KEEP (do not remove for 403; access requirement/WAF)",
        )

    if status_code in (404, 410):
        return (
            CLASSIFICATION_MISSING,
            f"HTTP {status_code} Not Found (missing resource)",
            "MANUAL_REVIEW (verify manually before proposing catalogue removal)",
        )

    if status_code == 429:
        return (
            CLASSIFICATION_RATE_LIMITED,
            "HTTP 429 Too Many Requests (rate limited; resource exists)",
            "KEEP (do not remove for 429; transient rate limit)",
        )

    if status_code > 0:
        return (
            CLASSIFICATION_OTHER_HTTP,
            f"HTTP {status_code} Error",
            "KEEP (transient server/HTTP error; do not remove)",
        )

    # Handle Exception types
    if exc is not None:
        err_str = str(exc).lower()

        # Timeout handling
        if isinstance(exc, (socket.timeout, TimeoutError)):
            return (
                CLASSIFICATION_TIMEOUT,
                f"Request timed out: {exc}",
                "KEEP (transient timeout; never remove on single timeout)",
            )

        if isinstance(exc, urllib.error.URLError):
            reason = exc.reason
            if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in str(reason).lower():
                return (
                    CLASSIFICATION_TIMEOUT,
                    f"Request timed out: {reason}",
                    "KEEP (transient timeout; never remove on single timeout)",
                )

            # DNS failure handling
            if isinstance(reason, socket.gaierror) or any(
                p in str(reason).lower()
                for p in ("nodename nor servname", "name or service not known", "dns", "getaddrinfo failed")
            ):
                return (
                    CLASSIFICATION_DNS_FAILURE,
                    f"DNS resolution failure: {reason}",
                    "KEEP (transient DNS issue; never remove on single DNS failure)",
                )

            return (
                CLASSIFICATION_NETWORK_ERROR,
                f"Network/URLError: {reason}",
                "KEEP (network error; verify manually)",
            )

        if isinstance(exc, socket.gaierror):
            return (
                CLASSIFICATION_DNS_FAILURE,
                f"DNS resolution failure: {exc}",
                "KEEP (transient DNS issue; never remove on single DNS failure)",
            )

        return (
            CLASSIFICATION_NETWORK_ERROR,
            f"Transport/Network error ({type(exc).__name__}): {exc}",
            "KEEP (network error; verify manually)",
        )

    return (
        CLASSIFICATION_NETWORK_ERROR,
        "Unknown network failure",
        "KEEP",
    )


def check_api_entry(
    name: str,
    url: str,
    line_number: int,
    timeout: int = 5,
    transport: Optional[TransportCallable] = None,
) -> CheckResult:
    """Inspect an API endpoint starting with HEAD, with fallback to GET on 405/501."""

    def do_request(req_method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
        if transport is not None:
            return transport(url, req_method)
        return default_transport(url, req_method, timeout)

    # Step 1: Start with HEAD
    method = "HEAD"
    fallback = False
    status, headers, exc = do_request(method)

    # Step 2: Check for HEAD unsupported (405 or 501) -> GET Fallback
    if status in (405, 501):
        method = "GET"
        fallback = True
        get_status, get_headers, get_exc = do_request(method)
        status, headers, exc = get_status, get_headers, get_exc

    classification, detail, action = classify_response(status, method, fallback, exc)

    return CheckResult(
        api_name=name,
        url=url,
        line_number=line_number,
        classification=classification,
        status_code=status if status > 0 else None,
        method_used=method,
        fallback_used=fallback,
        detail=detail,
        action_recommendation=action,
    )


# --------------------------------------------------------------------------
# Network Guard for Offline Testing
# --------------------------------------------------------------------------


class NetworkDisabled(RuntimeError):
    """Raised whenever a network connection is attempted during offline test."""

    pass


@contextlib.contextmanager
def network_disabled() -> Iterator[None]:
    """Disable all sockets and DNS lookups."""

    def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise NetworkDisabled("Network connection attempted during offline test")

    saved = (
        socket.socket.connect,
        socket.socket.connect_ex,
        socket.create_connection,
        socket.getaddrinfo,
        socket.gethostbyname,
    )

    socket.socket.connect = refuse  # type: ignore[assignment]
    socket.socket.connect_ex = refuse  # type: ignore[assignment]
    socket.create_connection = refuse  # type: ignore[assignment]
    socket.getaddrinfo = refuse  # type: ignore[assignment]
    socket.gethostbyname = refuse  # type: ignore[assignment]

    try:
        yield
    finally:
        (
            socket.socket.connect,
            socket.socket.connect_ex,
            socket.create_connection,
            socket.getaddrinfo,
            socket.gethostbyname,
        ) = saved


# --------------------------------------------------------------------------
# Offline Fixture Suite & Self-Test (Section 4 & 5)
# --------------------------------------------------------------------------


class OfflineFailureClassificationTests(unittest.TestCase):
    """Test all failure scenarios offline using controlled test doubles."""

    def test_01_http_200_success(self) -> None:
        """HTTP 200 via HEAD must be classified as SUCCESS."""
        def transport(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
            return 200, {}, None

        with network_disabled():
            res = check_api_entry("Test 200", "http://example.com/200", 10, transport=transport)
        self.assertEqual(res.classification, CLASSIFICATION_SUCCESS)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.method_used, "HEAD")
        self.assertFalse(res.fallback_used)
        self.assertIn("KEEP", res.action_recommendation)

    def test_02_http_403_forbidden(self) -> None:
        """HTTP 403 must be classified as FORBIDDEN and NEVER missing resource."""
        def transport(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
            err = urllib.error.HTTPError(url, 403, "Forbidden", {}, None)  # type: ignore
            return 403, {}, err

        with network_disabled():
            res = check_api_entry("Collins", "https://api.collinsdictionary.com", 1019, transport=transport)
        self.assertEqual(res.classification, CLASSIFICATION_FORBIDDEN)
        self.assertEqual(res.status_code, 403)
        self.assertNotEqual(res.classification, CLASSIFICATION_MISSING)
        self.assertIn("KEEP", res.action_recommendation)

    def test_03_http_404_missing_resource(self) -> None:
        """HTTP 404 must be classified as MISSING_RESOURCE."""
        def transport(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
            err = urllib.error.HTTPError(url, 404, "Not Found", {}, None)  # type: ignore
            return 404, {}, err

        with network_disabled():
            res = check_api_entry("Test 404", "http://example.com/404", 10, transport=transport)
        self.assertEqual(res.classification, CLASSIFICATION_MISSING)
        self.assertEqual(res.status_code, 404)
        self.assertIn("MANUAL_REVIEW", res.action_recommendation)

    def test_04_http_429_rate_limited(self) -> None:
        """HTTP 429 must be classified as RATE_LIMITED and NEVER missing resource."""
        def transport(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
            err = urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)  # type: ignore
            return 429, {}, err

        with network_disabled():
            res = check_api_entry("Test 429", "http://example.com/429", 10, transport=transport)
        self.assertEqual(res.classification, CLASSIFICATION_RATE_LIMITED)
        self.assertEqual(res.status_code, 429)
        self.assertNotEqual(res.classification, CLASSIFICATION_MISSING)
        self.assertIn("KEEP", res.action_recommendation)

    def test_05_head_405_get_200_fallback(self) -> None:
        """HEAD returning 405 followed by GET returning 200 must be SUCCESS_GET_FALLBACK."""
        def transport(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
            if method == "HEAD":
                err = urllib.error.HTTPError(url, 405, "Method Not Allowed", {}, None)  # type: ignore
                return 405, {}, err
            elif method == "GET":
                return 200, {}, None
            return 400, {}, Exception("Unexpected method")

        with network_disabled():
            res = check_api_entry("Fallback API", "http://example.com/api", 15, transport=transport)
        self.assertEqual(res.classification, CLASSIFICATION_GET_FALLBACK)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.method_used, "GET")
        self.assertTrue(res.fallback_used)
        self.assertIn("KEEP", res.action_recommendation)

    def test_06_head_501_get_200_fallback(self) -> None:
        """HEAD returning 501 followed by GET returning 200 must be SUCCESS_GET_FALLBACK."""
        def transport(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
            if method == "HEAD":
                err = urllib.error.HTTPError(url, 501, "Not Implemented", {}, None)  # type: ignore
                return 501, {}, err
            elif method == "GET":
                return 200, {}, None
            return 400, {}, Exception("Unexpected method")

        with network_disabled():
            res = check_api_entry("Fallback 501", "http://example.com/api", 20, transport=transport)
        self.assertEqual(res.classification, CLASSIFICATION_GET_FALLBACK)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.method_used, "GET")
        self.assertTrue(res.fallback_used)

    def test_07_timeout_error(self) -> None:
        """Timeout must be classified as TIMEOUT and NEVER missing resource."""
        def transport(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
            return 0, {}, socket.timeout("timed out")

        with network_disabled():
            res = check_api_entry("Slow API", "http://example.com/slow", 25, transport=transport)
        self.assertEqual(res.classification, CLASSIFICATION_TIMEOUT)
        self.assertIsNone(res.status_code)
        self.assertNotEqual(res.classification, CLASSIFICATION_MISSING)
        self.assertIn("KEEP", res.action_recommendation)

    def test_08_dns_resolution_failure(self) -> None:
        """DNS resolution failure must be classified as DNS_FAILURE and NEVER missing resource."""
        def transport(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
            exc = urllib.error.URLError(socket.gaierror(-2, "Name or service not known"))
            return 0, {}, exc

        with network_disabled():
            res = check_api_entry("Unresolved Host", "http://doesnotexist.example", 30, transport=transport)
        self.assertEqual(res.classification, CLASSIFICATION_DNS_FAILURE)
        self.assertIsNone(res.status_code)
        self.assertNotEqual(res.classification, CLASSIFICATION_MISSING)
        self.assertIn("KEEP", res.action_recommendation)

    def test_09_other_http_error(self) -> None:
        """HTTP 500 Server Error must be classified as OTHER_HTTP_ERROR."""
        def transport(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
            err = urllib.error.HTTPError(url, 500, "Internal Server Error", {}, None)  # type: ignore
            return 500, {}, err

        with network_disabled():
            res = check_api_entry("Server Error API", "http://example.com/500", 35, transport=transport)
        self.assertEqual(res.classification, CLASSIFICATION_OTHER_HTTP)
        self.assertEqual(res.status_code, 500)
        self.assertIn("KEEP", res.action_recommendation)

    def test_10_network_error(self) -> None:
        """Connection refused must be classified as NETWORK_ERROR."""
        def transport(url: str, method: str) -> Tuple[int, Dict[str, str], Optional[Exception]]:
            return 0, {}, ConnectionRefusedError("Connection refused")

        with network_disabled():
            res = check_api_entry("Refused API", "http://example.com/refused", 40, transport=transport)
        self.assertEqual(res.classification, CLASSIFICATION_NETWORK_ERROR)
        self.assertIsNone(res.status_code)

    def test_11_readme_extraction(self) -> None:
        """Extracts exactly the three assigned entries and preserves source line numbers."""
        if not DEFAULT_README.exists():
            self.skipTest("README.md not found")
        content = DEFAULT_README.read_text(encoding="utf-8")
        entries = extract_dictionary_entries(content)
        selected = [e for e in entries if e.is_selected]

        self.assertEqual(len(selected), 3)
        names = {e.api_name: e for e in selected}

        self.assertIn("Chinese Character Web", names)
        self.assertIn("Chinese Text Project", names)
        self.assertIn("Collins", names)

        self.assertEqual(names["Chinese Character Web"].url, "http://ccdb.hemiola.com/")
        self.assertEqual(names["Chinese Text Project"].url, "https://ctext.org/tools/api")
        self.assertEqual(names["Collins"].url, "https://api.collinsdictionary.com/api/v1/documentation/html/")

        # Verify line numbers (around line 901 in pinned commit, or ~1017 in later revisions)
        self.assertTrue(850 <= names["Chinese Character Web"].line_number <= 1050)
        self.assertTrue(850 <= names["Chinese Text Project"].line_number <= 1050)
        self.assertTrue(850 <= names["Collins"].line_number <= 1050)

    def test_12_network_guard_active(self) -> None:
        """Network guard must prevent socket connection attempts."""
        with network_disabled():
            with self.assertRaises(NetworkDisabled):
                urllib.request.urlopen("https://example.com", timeout=1)


def run_self_tests() -> int:
    """Execute all offline tests and return exit code."""
    suite = unittest.TestLoader().loadTestsFromTestCase(OfflineFailureClassificationTests)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


# --------------------------------------------------------------------------
# Live-Check Mode (Section 6)
# --------------------------------------------------------------------------


def run_live_check(readme_path: Path, timeout: int = 5) -> List[CheckResult]:
    """Execute live check for the three assigned dictionary API entries."""
    content = readme_path.read_text(encoding="utf-8")
    entries = extract_dictionary_entries(content)
    selected = [e for e in entries if e.is_selected]

    results: List[CheckResult] = []
    for e in selected:
        res = check_api_entry(e.api_name, e.url, e.line_number, timeout=timeout)
        results.append(res)
    return results


def render_report(results: List[CheckResult], mode: str = "LIVE") -> str:
    """Render a clean structured report."""
    lines: List[str] = []
    lines.append("=" * 76)
    lines.append(f"{TASK_ID} - FAILURE CLASSIFICATION REPORT ({mode})")
    lines.append("=" * 76)
    lines.append(f"Category: Dictionaries | Mode: {mode}")
    lines.append(f"Total Selected Entries: {len(results)}")
    lines.append("-" * 76)
    lines.append(f"{'Line':<7} | {'API Name':<22} | {'Method':<6} | {'Status':<6} | {'Classification':<22}")
    lines.append("-" * 76)

    for r in results:
        code_str = str(r.status_code) if r.status_code is not None else "-"
        lines.append(
            f"L{r.line_number:<6} | {r.api_name:<22} | {r.method_used:<6} | {code_str:<6} | {r.classification:<22}"
        )
        lines.append(f"         URL:    {r.url}")
        lines.append(f"         Detail: {r.detail}")
        lines.append(f"         Action: {r.action_recommendation}")
        lines.append("-" * 76)

    lines.append("=" * 76)
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Main CLI Interface
# --------------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"{TASK_ID} - Dictionaries API Failure Classification Checker"
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run full offline fixture test suite with network disabled",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Execute live HTTP verification against the three selected dictionary APIs",
    )
    parser.add_argument(
        "--readme",
        type=Path,
        default=DEFAULT_README,
        help=f"Path to README.md file (default: {DEFAULT_README})",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=5,
        help="Timeout in seconds for HTTP requests (default: 5)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results in JSON format",
    )

    args = parser.parse_args(argv)

    if args.self_test:
        print(f"[*] Running {TASK_ID} offline self-tests with network disabled...")
        return run_self_tests()

    if not args.readme.exists():
        sys.stderr.write(f"Error: README file not found: {args.readme}\n")
        return 1

    if args.live:
        results = run_live_check(args.readme, timeout=args.timeout)
        if args.json:
            print(json.dumps([r.to_dict() for r in results], indent=2))
        else:
            print(render_report(results, mode="LIVE"))
        return 0

    # Default offline mode: parse README and display target entries
    content = args.readme.read_text(encoding="utf-8")
    entries = extract_dictionary_entries(content)
    selected = [e for e in entries if e.is_selected]

    if args.json:
        print(json.dumps([asdict(e) for e in selected], indent=2))
    else:
        print("=" * 76)
        print(f"{TASK_ID} - Dictionaries Target Entries (from {args.readme.name})")
        print("=" * 76)
        for e in selected:
            print(f"• Line {e.line_number}: [{e.api_name}]({e.url})")
            print(f"  Description: {e.description}")
            print(f"  Auth: {e.auth} | HTTPS: {e.https} | CORS: {e.cors}")
        print("=" * 76)
        print("Run with '--self-test' to execute offline fixture test suite.")
        print("Run with '--live' to perform live HTTP failure classification check.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
