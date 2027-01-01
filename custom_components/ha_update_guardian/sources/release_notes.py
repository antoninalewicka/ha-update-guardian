"""Async fetchers for release notes, GitHub Releases, and Matter DCL metadata."""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import urlparse

import aiohttp

_LOGGER = logging.getLogger(__name__)

DEFAULT_TIMEOUT = aiohttp.ClientTimeout(total=10)
USER_AGENT = "ha-update-guardian/0.1 (+https://github.com/antoninalewicka/ha-update-guardian)"
MATTER_DCL_BASE = "https://on.dcl.csa-iot.org/dcl/model/versions"

_HTML_SCRIPT_STYLE_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def parse_github_release_url(url: str) -> tuple[str, str, str | None] | None:
    """Extract (owner, repo, tag) from a GitHub releases URL, or None if not matching."""
    parsed = urlparse(url)
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        return None
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 3 or parts[2] != "releases":
        return None
    owner, repo = parts[0], parts[1]
    if len(parts) >= 5 and parts[3] == "tag":
        return (owner, repo, parts[4])
    return (owner, repo, None)


def _strip_html(text: str) -> str:
    """Strip scripts, styles, and HTML tags from raw page text."""
    without_scripts = _HTML_SCRIPT_STYLE_RE.sub(" ", text)
    without_tags = _HTML_TAG_RE.sub(" ", without_scripts)
    return " ".join(without_tags.split())


def _truncate(text: str, max_chars: int) -> str:
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[:max_chars].rstrip() + "..."


async def fetch_release_notes(
    session: aiohttp.ClientSession,
    release_url: str | None,
    *,
    fallback_summary: str | None = None,
    max_chars: int = 4000,
) -> str | None:
    """Fetch release notes from GitHub Releases API or a plain release URL."""
    if not release_url:
        return fallback_summary

    headers = {"User-Agent": USER_AGENT}
    gh_target = parse_github_release_url(release_url)
    try:
        if gh_target is not None:
            owner, repo, tag = gh_target
            api_url = (
                f"https://api.github.com/repos/{owner}/{repo}/releases/tags/{tag}"
                if tag
                else f"https://api.github.com/repos/{owner}/{repo}/releases/latest"
            )
            headers["Accept"] = "application/vnd.github+json"
            async with session.get(api_url, headers=headers, timeout=DEFAULT_TIMEOUT) as resp:
                if resp.status == 200:
                    payload: dict[str, Any] = await resp.json()
                    body = str(payload.get("body") or "").strip()
                    if body:
                        return _truncate(body, max_chars)
            return fallback_summary

        async with session.get(release_url, headers=headers, timeout=DEFAULT_TIMEOUT) as resp:
            if resp.status != 200:
                return fallback_summary
            content_type = resp.headers.get("Content-Type", "").lower()
            raw = await resp.text()
            text = _strip_html(raw) if "html" in content_type else raw
            return _truncate(text, max_chars) if text.strip() else fallback_summary
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        _LOGGER.debug("Failed to fetch release notes from %s: %s", release_url, err)
        return fallback_summary


async def fetch_matter_dcl_metadata(
    session: aiohttp.ClientSession,
    vendor_id: int | None,
    product_id: int | None,
    software_version: str | None = None,
) -> tuple[str | None, str | None]:
    """Fetch (release_notes_url, software_version_string) from CSA Matter DCL."""
    if vendor_id is None or product_id is None:
        return (None, None)

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    try:
        target_version: int | None = None
        if software_version and software_version.strip().isdigit():
            target_version = int(software_version.strip())

        if target_version is None:
            list_url = f"{MATTER_DCL_BASE}/{vendor_id}/{product_id}"
            async with session.get(list_url, headers=headers, timeout=DEFAULT_TIMEOUT) as resp:
                if resp.status != 200:
                    return (None, None)
                data: dict[str, Any] = await resp.json()
                versions = data.get("modelVersions", {}).get("softwareVersions", [])
                numeric_versions = [int(v) for v in versions if isinstance(v, int)]
                if not numeric_versions:
                    return (None, None)
                target_version = max(numeric_versions)

        detail_url = f"{MATTER_DCL_BASE}/{vendor_id}/{product_id}/{target_version}"
        async with session.get(detail_url, headers=headers, timeout=DEFAULT_TIMEOUT) as resp:
            if resp.status != 200:
                return (None, None)
            detail: dict[str, Any] = await resp.json()
            model_version = detail.get("modelVersion", {})
            notes_url = str(model_version.get("releaseNotesUrl") or "").strip() or None
            version_str = str(model_version.get("softwareVersionString") or "").strip() or None
            return (notes_url, version_str)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        _LOGGER.debug(
            "Failed to fetch Matter DCL metadata for %s/%s: %s",
            vendor_id,
            product_id,
            err,
        )
        return (None, None)
