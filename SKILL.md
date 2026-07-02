---
name: search-skill
description: Use when the user needs to search the web via DuckDuckGo, extract webpage content to Markdown format, summarize a URL, look up real-time information, fetch a page's text body, or run the self-check diagnostic. Trigger on search queries, URL extraction, webpage summarization, real-time lookup, or any task requiring live internet data retrieval with SSRF-safe HTTP access.
---

# Search Skill

## Overview

Lightweight Python tool for **web search** and **webpage extraction**. Powered by DuckDuckGo HTML API -- no API key needed. Includes SSRF protection, dynamic content filtering, and Markdown conversion.

## When to Use

- User asks you to search for something online
- User wants to extract and summarize a webpage
- User provides a URL and wants its content as Markdown
- User needs real-time information beyond training data
- User asks to fetch the text body of a dynamic web page
- Need to run the self-check diagnostic (`python scripts/search.py` with no arguments)

## Quick Reference

| Command | Purpose |
|---------|---------|
| `python scripts/search.py search KEYWORD` | Search DuckDuckGo for keywords |
| `python scripts/search.py extract URL` | Fetch a webpage and save as Markdown |
| `python scripts/search.py` (no args) | Run self-check diagnostic tests |

## Installation

```bash
cd D:\project mangers\Search Skill
pip install -r requirements.txt
```

Dependencies: `requests>=2.31.0`, `beautifulsoup4>=4.12.0`, `lxml>=5.2.0`

## Usage Examples

### Search

```bash
python scripts/search.py search Python programming tutorial
```

Returns: title, snippet, and URL for each result. Query max 200 characters.

### Extract Webpage

```bash
python scripts/search.py extract https://example.com
```

Saves extracted Markdown to `output/` directory. Filename format: `<domain>_<hash>_<timestamp>.md`

The extractor:
- Removes nav, script, style, header, footer, sidebar elements
- Detects article/main content area
- Converts HTML headings (h1-h6) to Markdown headers
- Preserves links, images, bold, italic, blockquotes, lists
- Handles code blocks (pre/code tags)
- Limits redirects to 3 hops (SSRF-safe)

### Import as Module

```python
from scripts.search import search_web, extract_url

# Search
results = search_web("OpenAI")
for r in results:
    print(r["title"], r["url"])

# Extract
filepath = extract_url("https://example.com")
print(f"Saved to: {filepath}")
```

## Output Location

- Search results print to console
- Extracted Markdown saves to: `D:\project mangers\Search Skill\output\`

## Constraints

- Only HTTP/HTTPS URLs allowed (SSRF protection blocks internal/private/reserved IPs)
- Search query max 200 characters, must be non-empty
- Redirect limit: 3 hops maximum (via Session + Retry adapter)
- Request timeouts: 15s for search, 20s for extraction
- Requires internet connection
- DuckDuckGo HTML structure may change over time
- Empty extracted content returns empty string with warning message
