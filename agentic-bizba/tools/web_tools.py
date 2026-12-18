"""Optional web tools. Disabled by default; http(s) only; private/local addresses are blocked."""
from __future__ import annotations

import html
import ipaddress
import re
import socket
import urllib.request
import webbrowser
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote_plus, urlparse

from agent.tool_registry import P
from ai.response_handler import AIError
from security.path_validator import SecurityError
from tools import fail, ok

UA = {"User-Agent": "Mozilla/5.0 (BizBaaOS)"}
MAX_BYTES = 1_500_000


def check_url(url: str) -> None:
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise SecurityError("Only http(s) URLs are allowed.")
    try:
        infos = socket.getaddrinfo(u.hostname, None)
    except socket.gaierror:
        raise ValueError(f"Couldn't resolve {u.hostname}.")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise SecurityError("Blocked: that address is private or local.")


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _TextParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "head"}

    def __init__(self):
        super().__init__()
        self.parts, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag in ("p", "div", "br", "li", "h1", "h2", "h3", "tr"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(data.strip() + " ")


def fetch(url: str) -> str:
    check_url(url)
    opener = urllib.request.build_opener(_SafeRedirect)
    with opener.open(urllib.request.Request(url, headers=UA), timeout=10) as r:
        raw = r.read(MAX_BYTES)
        charset = r.headers.get_content_charset() or "utf-8"
    return raw.decode(charset, errors="replace")


def page_text(url: str) -> str:
    p = _TextParser()
    p.feed(fetch(url))
    return re.sub(r"\n\s*\n+", "\n", "".join(p.parts)).strip()


def register_web_tools(reg, settings, llm_complete=None):
    @reg.tool("web_search", "Search the web (DuckDuckGo) and return top results.",
              {"query": P(desc="Search query"), "limit": P("integer", "Results", False, 5)}, "web")
    def web_search(query, limit=5):
        page = fetch("https://html.duckduckgo.com/html/?q=" + quote_plus(query))
        links = re.findall(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, re.S)
        snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', page, re.S)
        clean = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
        out = []
        for i, (href, title) in enumerate(links[:max(1, min(limit, 10))]):
            q = parse_qs(urlparse(href).query)
            url = q.get("uddg", [href])[0]
            out.append(f"{i + 1}. {clean(title)}\n   {url}" + (f"\n   {clean(snippets[i])[:200]}" if i < len(snippets) else ""))
        return ok("\n".join(out)) if out else fail("No results found (the search page may have changed).")

    @reg.tool("open_url", "Open a http(s) URL in the default browser.", {"url": P(desc="URL")}, "web",
              confirm=lambda a: ("external", f"Open this link in your browser?\n\n{a['url']}"), final=True)
    def open_url(url):
        check_url(url)
        webbrowser.open(url)
        return ok(f"Opened {url} in your browser.")

    @reg.tool("extract_webpage_text", "Fetch a web page and return its readable text.",
              {"url": P(desc="URL"), "max_chars": P("integer", "Max characters", False, 4000)}, "web")
    def extract_webpage_text(url, max_chars=4000):
        t = page_text(url)
        max_chars = max(200, min(max_chars, 20000))
        return ok(t[:max_chars] + ("\n…[truncated]" if len(t) > max_chars else ""))

    @reg.tool("summarize_webpage", "Fetch a web page and summarize it.", {"url": P(desc="URL")}, "web", final=True)
    def summarize_webpage(url):
        from tools.document_tools import condense, local_summary
        t = page_text(url)
        if not t:
            return fail("That page has no readable text.")
        if llm_complete is not None:
            try:
                return ok("Summary:\n\n" + llm_complete("Summarize this web page concisely.", condense(t), settings.max_output_tokens))
            except AIError:
                pass
        return ok("Summary (basic offline summary):\n\n" + local_summary(t))
