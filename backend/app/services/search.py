"""Pluggable web-search providers for the topic scheduler.

The default provider is DuckDuckGo's HTML endpoint (no API key needed);
Brave/Tavily can be added later by implementing :class:`SearchProvider`
and registering it in :func:`get_search_provider`. Providers return
plain :class:`SearchResult` records; everything downstream (relevance,
summarization, dedup) is provider-agnostic.
"""

import logging
import re
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

SEARCH_TIMEOUT_SECONDS = 10.0
_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

_RESULT_ANCHOR_RE = re.compile(
    r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_RESULT_SNIPPET_RE = re.compile(
    r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class SearchResult:
    """One web-search result.

    Attributes:
        title: Result title text.
        snippet: Result snippet text.
        link: The result URL (redirect wrappers resolved).
        source: Hostname of ``link``.
    """

    title: str
    snippet: str
    link: str
    source: str


class SearchProvider(Protocol):
    """A web-search backend the topic scheduler can query."""

    name: str

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        """Return up to ``max_results`` results for ``query``."""
        ...


def _clean(text: str) -> str:
    """Strip tags and collapse whitespace in scraped HTML fragments."""
    return _WS_RE.sub(" ", _TAG_RE.sub(" ", text)).strip()


def _resolve_link(href: str) -> str:
    """Resolve a DuckDuckGo redirect href to the real result URL.

    DuckDuckGo wraps result links as ``//duckduckgo.com/l/?uddg=<url>``;
    anything else is returned unchanged (already absolute or relative).
    """
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        uddg = parse_qs(parsed.query).get("uddg")
        if uddg:
            return unquote(uddg[0])
    return href


def _hostname(link: str) -> str:
    """Return the hostname of a link, or the raw link when unparseable."""
    try:
        return urlparse(link).hostname or link
    except ValueError:
        return link


class DuckDuckGoSearchProvider:
    """Search provider backed by the DuckDuckGo HTML endpoint."""

    name = "duckduckgo"

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        """Query DuckDuckGo and parse the result list out of the HTML.

        Args:
            query: The search query text.
            max_results: Maximum results to return.

        Returns:
            Parsed results, at most ``max_results``.

        Raises:
            httpx.HTTPError: On any transport failure.
        """
        with httpx.Client(
            timeout=SEARCH_TIMEOUT_SECONDS,
            headers={"User-Agent": _USER_AGENT},
            follow_redirects=True,
        ) as client:
            response = client.get(
                "https://html.duckduckgo.com/html/",
                params={"q": query},
            )
            response.raise_for_status()
        html = response.text
        results: list[SearchResult] = []
        snippets = [_clean(m.group(1)) for m in _RESULT_SNIPPET_RE.finditer(html)]
        for index, match in enumerate(_RESULT_ANCHOR_RE.finditer(html)):
            if len(results) >= max_results:
                break
            link = _resolve_link(match.group(1))
            title = _clean(match.group(2))
            snippet = snippets[index] if index < len(snippets) else ""
            results.append(
                SearchResult(
                    title=title,
                    snippet=snippet,
                    link=link,
                    source=_hostname(link),
                )
            )
        return results


def get_search_provider() -> SearchProvider:
    """Return the configured search provider.

    Returns:
        The provider named by ``Settings.search_provider`` (default
        ``duckduckgo``).

    Raises:
        ValueError: When the configured provider name is unknown.
    """
    name = get_settings().search_provider
    if name == "duckduckgo":
        return DuckDuckGoSearchProvider()
    raise ValueError(f"unknown search provider: {name!r}")
