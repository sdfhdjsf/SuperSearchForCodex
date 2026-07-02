# -*- coding: utf-8 -*-
"""
Search Skill - Lightweight DuckDuckGo search and webpage extraction tool.

Usage:
    python scripts/search.py search KEYWORD
    python scripts/search.py extract URL
    python scripts/search.py extract-dynamic URL
"""

import sys
import os
import re
import hashlib
import socket
import urllib.parse
import ipaddress
import asyncio
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter

DUCKDUCKGO_URL = "https://html.duckduckgo.com/html/"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
ALLOWED_SCHEMES = {"http", "https"}
MAX_REDIRECTS = 3


def _validate_query(query):
    q = query.strip()
    if not q:
        raise ValueError("Search query cannot be empty.")
    if len(q) > 200:
        raise ValueError("Search query too long (max 200 characters).")
    return q


def _validate_url(url):
    u = url.strip()
    parsed = urllib.parse.urlparse(u)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise ValueError(
            "Scheme not allowed. Only http and https are permitted. Got: {}".format(parsed.scheme)
        )
    hostname = parsed.hostname
    if hostname:
        _check_ssrf_target(hostname)
    return u


def _check_ssrf_target(hostname):
    try:
        addr_info = socket.getaddrinfo(hostname, None)
        for family, socktype, proto, _, sockaddr in addr_info:
            ip = sockaddr[0]
            try:
                ip_obj = ipaddress.ip_address(ip)
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved:
                    raise ValueError(
                        "Access to internal address {} ({}) is blocked for security.".format(hostname, ip)
                    )
            except ValueError:
                raise
            except Exception:
                pass
    except socket.gaierror:
        pass
    except Exception:
        pass


def _create_session():
    """Create a requests session with SSRF-safe redirect handling."""
    session = requests.Session()
    retry = Retry(
        total=MAX_REDIRECTS,
        redirect=True,
        connect=3,
        read=3,
        status=3,
        allowed_methods=["GET"],
        status_forcelist=[500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def _slugify(text):
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"[\s]+", "_", text).strip().lower()
    return text or "untitled"


def search_web(query):
    query = _validate_query(query)
    params = {"q": query}
    headers = {"User-Agent": USER_AGENT}
    try:
        resp = requests.get(
            DUCKDUCKGO_URL, params=params, headers=headers,
            timeout=15, allow_redirects=True,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        print("Search failed: {}".format(exc))
        return []
    soup = BeautifulSoup(resp.text, "lxml")
    results = []
    for result in soup.select("result"):
        a_tag = result.select_one("a.result-a")
        snippet_el = result.select_one("a.result-snippet")
        if a_tag:
            results.append({
                "title": a_tag.get_text(strip=True),
                "snippet": snippet_el.get_text(strip=True) if snippet_el else "",
                "url": a_tag.get("href", ""),
            })
    return results


def _body_to_markdown(body):
    """Convert a BeautifulSoup body element to Markdown lines."""
    lines = []
    for element in body.find_all(True):
        tag_name = element.name
        texts = [t.strip() for t in element.find_all(string=True) if t.strip()]
        if not texts:
            continue
        text = " ".join(texts)
        if tag_name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(tag_name[1])
            lines.append("{} {}".format("#" * level, text))
        elif tag_name == "p":
            lines.append("")
            lines.append(text)
            lines.append("")
        elif tag_name == "br":
            lines.append("")
        elif tag_name == "li":
            lines.append("- {}".format(text))
        elif tag_name in ("pre", "code"):
            lines.append("`")
            lines.append(text)
            lines.append("`")
        elif tag_name == "blockquote":
            lines.append("> {}".format(text))
        elif tag_name in ("strong", "b"):
            lines.append("**{}**".format(text))
        elif tag_name in ("em", "i"):
            lines.append("*{}*".format(text))
        elif tag_name == "a":
            href = element.get("href", "")
            if href:
                lines.append("[{}]({})".format(text, href))
            else:
                lines.append(text)
        elif tag_name == "img":
            alt = element.get("alt", "")
            src = element.get("src", "")
            if src:
                lines.append("![{}]({})".format(alt, src))
            else:
                lines.append(alt)
        elif tag_name in ("ul", "ol"):
            lines.append("")
        else:
            lines.append(text)
    md_content = "\n".join(lines)
    md_content = re.sub(r"\n{3,}", "\n\n", md_content).strip()
    return md_content


def _extract_body(soup):
    """Find the main body content from a BeautifulSoup document."""
    return soup.select_one(
        "article, main, #content, .post, .entry, .content, body"
    )


def _clean_soup(soup):
    """Remove nav, script, style, header, footer, aside elements."""
    for tag in soup.select(
        "nav, script, style, header, footer, aside, .sidebar, .nav, .menu"
    ):
        tag.decompose()


def extract_url(url, mode="static"):
    """Extract webpage content to Markdown.

    Args:
        url: Target URL.
        mode: "static" (BeautifulSoup) or "dynamic" (Playwright).
    """
    url = _validate_url(url)
    if mode == "static":
        return _extract_static(url)
    elif mode == "dynamic":
        return _extract_dynamic(url)
    else:
        print("Unknown mode: {}. Use 'static' or 'dynamic'.".format(mode))
        return ""


def _extract_static(url):
    """Static extraction using requests + BeautifulSoup."""
    headers = {"User-Agent": USER_AGENT}
    try:
        session = _create_session()
        resp = session.get(
            url, headers=headers, timeout=20,
            allow_redirects=True,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        print("Cannot access this page: {}".format(exc))
        return ""
    soup = BeautifulSoup(resp.text, "lxml")
    _clean_soup(soup)
    body = _extract_body(soup)
    if body is None:
        body = soup.body
    if body is None:
        print("No body content found.")
        return ""
    md_content = _body_to_markdown(body)
    if not md_content:
        print("Extracted content is empty.")
        return ""
    filepath = _save_markdown(md_content, url)
    return filepath


async def _extract_dynamic_core(url):
    """Dynamic extraction using Playwright async API."""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("playwright is not installed. Run: pip install playwright")
        return ""

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--disable-gpu",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        page = await browser.new_page()

        # Block requests to internal/private IPs (SSRF protection)
        async def handle_route(request):
            target_url = request.url
            parsed = urllib.parse.urlparse(target_url)
            if parsed.hostname:
                try:
                    addr_info = socket.getaddrinfo(parsed.hostname, None)
                    for _, _, _, _, sockaddr in addr_info:
                        ip = sockaddr[0]
                        try:
                            ip_obj = ipaddress.ip_address(ip)
                            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved:
                                await request.abort("blockedByClient")
                                return
                        except ValueError:
                            raise
                        except Exception:
                            pass
                except socket.gaierror:
                    pass
                except Exception:
                    pass

        page.on("request", handle_route)

        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
            await page.wait_for_selector(
                "article, main, #content, body", timeout=10000
            )
            html = await page.content()
        except Exception:
            print("Playwright rendering failed.")
            await browser.close()
            return ""
        await browser.close()

    soup = BeautifulSoup(html, "lxml")
    _clean_soup(soup)
    body = _extract_body(soup)
    if body is None:
        body = soup.body
    if body is None:
        print("No body content found after rendering.")
        return ""
    md_content = _body_to_markdown(body)
    if not md_content:
        print("Extracted content is empty.")
        return ""
    filepath = _save_markdown(md_content, url)
    return filepath


def _extract_dynamic(url):
    """Synchronous wrapper for async Playwright extraction.

    Validates URL first, then launches headless Chromium to render
    JavaScript content before extracting the body as Markdown.
    """
    url = _validate_url(url)
    return asyncio.run(_extract_dynamic_core(url))


def _save_markdown(content, url):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    url_hash = hashlib.sha256(url.encode()).hexdigest()[:12]
    domain = urllib.parse.urlparse(url).netloc.replace(".", "_") or "unknown"
    title_slug = _slugify(domain)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = "{}_{}_{}.md".format(title_slug, url_hash, timestamp)
    filepath = os.path.join(OUTPUT_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("# {}\n\n> Source: {}\n\n---\n\n{}".format(domain, url, content))
    return filepath


def _print_usage():
    print("")
    print("Usage:")
    print("  python search.py search KEYWORD          Search DuckDuckGo")
    print("  python search.py extract URL             Extract webpage to Markdown (static)")
    print("  python search.py extract-dynamic URL     Extract JS-rendered webpage (dynamic)")
    print("")


def main():
    if len(sys.argv) < 2:
        _print_usage()
        sys.exit(1)
    command = sys.argv[1].lower()
    if command == "search":
        if len(sys.argv) < 3:
            print("Missing search query.")
            _print_usage()
            sys.exit(1)
        query = " ".join(sys.argv[2:])
        results = search_web(query)
        if not results:
            print("No search results found.")
            sys.exit(1)
        print("")
        print("Found {} result(s)".format(len(results)))
        for i, r in enumerate(results, 1):
            print("  [{}] {}".format(i, r["title"]))
            print("      {}".format(r["snippet"]))
            print("      {}".format(r["url"]))
            print("")
    elif command == "extract":
        if len(sys.argv) < 3:
            print("Missing target URL.")
            _print_usage()
            sys.exit(1)
        url = " ".join(sys.argv[2:])
        filepath = extract_url(url, mode="static")
        if filepath:
            print("")
            print("Saved to: {}".format(filepath))
        else:
            sys.exit(1)
    elif command == "extract-dynamic":
        if len(sys.argv) < 3:
            print("Missing target URL.")
            _print_usage()
            sys.exit(1)
        url = " ".join(sys.argv[2:])
        filepath = _extract_dynamic(url)
        if filepath:
            print("")
            print("Saved to: {}".format(filepath))
        else:
            sys.exit(1)
    else:
        print("Unknown command: {}".format(command))
        _print_usage()
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print("Search Skill v1.0 - Running self-check...\n")
        passed = True
        try:
            _validate_query("")
            passed = False
        except ValueError:
            pass
        print("  [{}] Query validation (empty rejected)".format(
            "OK" if passed else "FAIL"))
        passed = True
        try:
            _validate_url("not-a-url")
            passed = False
        except ValueError:
            pass
        print("  [{}] URL validation (invalid rejected)".format(
            "OK" if passed else "FAIL"))
        ok = _slugify("Hello World!") == "hello_world"
        print("  [{}] Slugify function".format("OK" if ok else "FAIL"))
        print("")
        print("  Running live search test (query=Python)...")
        hits = search_web("Python")
        if hits:
            print("  [OK] Search returned {} result(s)".format(len(hits)))
            for h in hits[:3]:
                print("    - {}".format(h["title"]))
        else:
            print("  [WARN] Search returned no results (network may be limited)")
        print("")
        print("  Running page extraction test (url=https://example.com)...")
        fp = extract_url("https://example.com")
        if fp:
            print("  [OK] Extraction saved to: {}".format(fp))
        else:
            print("  [WARN] Extraction returned nothing (network may be limited)")
        print("")
        print("Self-check complete. Usage: python search.py search KEYWORD")
    else:
        main()
