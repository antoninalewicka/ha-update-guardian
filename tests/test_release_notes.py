"""Tests for release notes and Matter DCL fetchers."""

from __future__ import annotations

from typing import Any

import aiohttp
from custom_components.ha_update_guardian.sources.models import is_changelog_sparse
from custom_components.ha_update_guardian.sources.release_notes import (
    fetch_matter_dcl_metadata,
    fetch_release_notes,
    parse_github_release_url,
)


class _FakeResponse:
    def __init__(
        self,
        status: int = 200,
        *,
        json_data: Any = None,
        text_data: str = "",
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status = status
        self._json_data = json_data
        self._text_data = text_data
        self.headers = headers or {}

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def json(self) -> Any:
        return self._json_data

    async def text(self) -> str:
        return self._text_data


class _FakeSession:
    def __init__(self, responses: dict[str, _FakeResponse | Exception]) -> None:
        self._responses = responses
        self.requested_urls: list[str] = []

    def get(self, url: str, **kwargs: Any) -> _FakeResponse:
        self.requested_urls.append(url)
        result = self._responses[url]
        if isinstance(result, Exception):
            raise result
        return result


def test_parse_github_release_url() -> None:
    """GitHub release URLs parse owner, repo and optional tag; other URLs return None."""
    assert parse_github_release_url(
        "https://github.com/home-assistant/core/releases/tag/2026.1.0"
    ) == (
        "home-assistant",
        "core",
        "2026.1.0",
    )
    assert parse_github_release_url("https://github.com/home-assistant/core/releases") == (
        "home-assistant",
        "core",
        None,
    )
    assert parse_github_release_url("https://example.com/changelog") is None


def test_is_changelog_sparse() -> None:
    """Empty or very short changelogs are flagged as sparse."""
    assert is_changelog_sparse(None) is True
    assert is_changelog_sparse("Bug fixes and stability improvements.") is True
    assert (
        is_changelog_sparse(
            "Fixes Thread mesh reconnect loop after OTBR restart and adds diagnostics."
        )
        is False
    )


async def test_fetch_release_notes_from_github_api() -> None:
    """GitHub release URL queries the GitHub Releases API and returns body."""
    api_url = "https://api.github.com/repos/home-assistant/core/releases/tags/2026.1.0"
    session = _FakeSession(
        {api_url: _FakeResponse(200, json_data={"body": "## Breaking\n- Drop X"})}
    )

    notes = await fetch_release_notes(
        session,  # type: ignore[arg-type]
        "https://github.com/home-assistant/core/releases/tag/2026.1.0",
    )
    assert notes == "## Breaking\n- Drop X"
    assert session.requested_urls == [api_url]


async def test_fetch_release_notes_strips_html_and_falls_back_on_error() -> None:
    """Plain HTML release pages are stripped; network failures return fallback_summary."""
    url = "https://vendor.example/fw/1.2"
    html = (
        "<html><script>bad()</script><body><h1>Firmware 1.2</h1>"
        "<p>Fixes TRV valve.</p></body></html>"
    )
    session = _FakeSession(
        {url: _FakeResponse(200, text_data=html, headers={"Content-Type": "text/html"})}
    )

    notes = await fetch_release_notes(session, url)  # type: ignore[arg-type]
    assert notes == "Firmware 1.2 Fixes TRV valve."

    err_session = _FakeSession({url: aiohttp.ClientError("offline")})
    fallback = await fetch_release_notes(
        err_session,  # type: ignore[arg-type]
        url,
        fallback_summary="Cached summary",
    )
    assert fallback == "Cached summary"


async def test_fetch_matter_dcl_metadata_resolves_latest_version() -> None:
    """Matter DCL fetcher resolves highest softwareVersion when version string is non-numeric."""
    list_url = "https://on.dcl.csa-iot.org/dcl/model/versions/4476/12"
    detail_url = "https://on.dcl.csa-iot.org/dcl/model/versions/4476/12/200"
    session = _FakeSession(
        {
            list_url: _FakeResponse(
                200, json_data={"modelVersions": {"softwareVersions": [100, 200]}}
            ),
            detail_url: _FakeResponse(
                200,
                json_data={
                    "modelVersion": {
                        "releaseNotesUrl": "https://ikea.example/notes",
                        "softwareVersionString": "2.0.0",
                    }
                },
            ),
        }
    )

    notes_url, version_str = await fetch_matter_dcl_metadata(
        session,  # type: ignore[arg-type]
        4476,
        12,
        "2.0.0",
    )
    assert notes_url == "https://ikea.example/notes"
    assert version_str == "2.0.0"
