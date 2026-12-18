"""Internet exploration, web search, webpage reading, and download tools for Ares."""

from pathlib import Path
import re
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import requests

from ares.hands.files import resolve_target_path
from ares.hands.types import ToolResult


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
WIKI_USER_AGENT = "AresDesktopAgent/1.0 (local-assistant)"


def _format_search_results(results: list[dict[str, str]], query: str, source: str) -> str:
    lines = [f"Web search results for '{query}' (via {source}):\n"]
    for idx, item in enumerate(results, 1):
        title = item.get("title", "Untitled").strip()
        url = item.get("url", "").strip()
        snippet = item.get("snippet", "").strip()
        lines.append(f"{idx}. {title}")
        if url:
            lines.append(f"   URL: {url}")
        if snippet:
            lines.append(f"   Summary: {snippet}")
    return "\n".join(lines)


def _search_ddgs(query: str, max_results: int, news: bool = False) -> list[dict[str, str]]:
    """Query DDGS across reliable backends."""
    from ddgs import DDGS

    backends = ["auto", "mullvad_brave", "yandex", "yahoo"]
    for backend in backends:
        try:
            ddgs = DDGS()
            if news:
                raw = list(ddgs.news(query, max_results=max_results, backend=backend))
            else:
                raw = list(ddgs.text(query, max_results=max_results, backend=backend))
            if raw:
                out = []
                for item in raw[:max_results]:
                    out.append({
                        "title": str(item.get("title", "")).strip(),
                        "url": str(item.get("href") or item.get("url") or "").strip(),
                        "snippet": str(item.get("body") or item.get("snippet") or "").strip(),
                    })
                return out
        except Exception:
            continue
    return []


def _search_wikipedia(query: str, max_results: int) -> list[dict[str, str]]:
    """Fallback knowledge search using Wikipedia's public API."""
    try:
        resp = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": max_results,
                "format": "json",
            },
            headers={"User-Agent": WIKI_USER_AGENT},
            timeout=10,
        )
        if resp.status_code != 200:
            return []
        hits = resp.json().get("query", {}).get("search", [])
        results = []
        for h in hits[:max_results]:
            title = h.get("title", "")
            snippet = re.sub(r"<[^>]+>", "", h.get("snippet", ""))
            slug = title.replace(" ", "_")
            results.append({
                "title": f"{title} - Wikipedia",
                "url": f"https://en.wikipedia.org/wiki/{slug}",
                "snippet": snippet,
            })
        return results
    except Exception:
        return []


def web_search(query: str, max_results: int = 6, topic: str = "general") -> ToolResult:
    """Search the internet for answers, documentation, code examples, or news."""
    clean_query = query.strip()
    if not clean_query:
        return ToolResult(success=False, output="", error="Search query cannot be empty.")

    limit = max(1, min(int(max_results), 12))
    is_news = topic.lower().strip() == "news"

    results = _search_ddgs(clean_query, max_results=limit, news=is_news)
    source = "web"

    if not results and is_news:
        results = _search_ddgs(clean_query, max_results=limit, news=False)

    if not results:
        results = _search_wikipedia(clean_query, max_results=limit)
        source = "wikipedia"

    if not results:
        return ToolResult(
            success=False,
            output="",
            error=f"No search results found for '{clean_query}'. Check internet connection or try rephrasing.",
        )

    return ToolResult(
        success=True,
        output=_format_search_results(results, clean_query, source),
        data={"query": clean_query, "source": source, "results": results},
    )


def fetch_webpage(url: str, max_chars: int = 8000, include_links: bool = True) -> ToolResult:
    """Fetch any URL (webpage, docs, GitHub raw, JSON/API) and extract clean readable text."""
    clean_url = url.strip()
    if not clean_url:
        return ToolResult(success=False, output="", error="URL cannot be empty.")
    if not clean_url.startswith(("http://", "https://")):
        clean_url = "https://" + clean_url

    parsed = urlparse(clean_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ToolResult(success=False, output="", error=f"Invalid URL: '{url}'")

    headers = {
        "User-Agent": WIKI_USER_AGENT if "wikipedia.org" in parsed.netloc else USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/json,text/plain;q=0.9,*/*;q=0.8",
    }

    try:
        resp = requests.get(clean_url, headers=headers, timeout=15, allow_redirects=True)
        resp.raise_for_status()
    except requests.RequestException as e:
        return ToolResult(success=False, output="", error=f"Failed to fetch '{clean_url}': {e}")

    content_type = resp.headers.get("Content-Type", "").lower()
    char_limit = max(500, min(int(max_chars), 25000))

    # Plain text, JSON, Markdown, source code files
    if "html" not in content_type and not resp.text.lstrip().startswith("<"):
        body = resp.text[:char_limit]
        if len(resp.text) > char_limit:
            body += f"\n... [Truncated at {char_limit} characters]"
        return ToolResult(
            success=True,
            output=f"URL: {resp.url}\nContent-Type: {content_type}\n\n{body}",
            data={"url": resp.url, "status_code": resp.status_code, "length": len(resp.text)},
        )

    soup = BeautifulSoup(resp.text, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else resp.url

    # Extract useful links before removing nav/footer if requested
    links: list[str] = []
    if include_links:
        seen_hrefs = set()
        main_scope = soup.find("main") or soup.find("article") or soup.body or soup
        for a in main_scope.find_all("a", href=True):
            href = a["href"].strip()
            if href.startswith(("#", "javascript:", "mailto:")):
                continue
            abs_url = urljoin(resp.url, href)
            link_text = a.get_text(" ", strip=True)
            if abs_url not in seen_hrefs and link_text and len(link_text) > 2:
                seen_hrefs.add(abs_url)
                links.append(f"- {link_text[:80]}: {abs_url}")
            if len(links) >= 15:
                break

    # Strip non-content elements
    for tag in soup(["script", "style", "noscript", "svg", "iframe", "nav", "footer", "aside"]):
        tag.decompose()

    target_root = soup.find("main") or soup.find("article") or soup.body or soup
    raw_text = target_root.get_text("\n", strip=True)
    # Collapse excess blank lines and whitespace
    cleaned_lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw_text.splitlines()]
    cleaned_lines = [line for line in cleaned_lines if line]
    text_body = "\n".join(cleaned_lines)

    if len(text_body) > char_limit:
        text_body = text_body[:char_limit] + f"\n... [Truncated at {char_limit} characters]"

    out_parts = [f"Title: {title}", f"URL: {resp.url}", "", text_body]
    if links:
        out_parts.extend(["", "Key Links on Page:", *links])

    return ToolResult(
        success=True,
        output="\n".join(out_parts),
        data={"url": resp.url, "title": title, "status_code": resp.status_code, "links_count": len(links)},
    )


def download_file(url: str, destination: str) -> ToolResult:
    """Download a file from an HTTP/HTTPS URL and save it to disk."""
    clean_url = url.strip()
    if not clean_url.startswith(("http://", "https://")):
        return ToolResult(success=False, output="", error="URL must start with http:// or https://")

    target = resolve_target_path(destination)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with requests.get(clean_url, headers={"User-Agent": USER_AGENT}, stream=True, timeout=30) as resp:
            resp.raise_for_status()
            total = 0
            with open(target, "wb") as f:
                for chunk in resp.iter_content(chunk_size=65536):
                    if chunk:
                        f.write(chunk)
                        total += len(chunk)
        return ToolResult(
            success=True,
            output=f"Downloaded '{clean_url}' to '{target}' ({total:,} bytes).",
            data={"url": clean_url, "path": str(target), "bytes": total},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Download failed: {e}")
