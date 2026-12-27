"""
AURA Live Web Grounding, Citations Engine & Liberty Council Synthesis Module.
Built by Liberty — zero paid external search API keys required, strict HTTPS-only,
fast parallel timeouts, clean numbered citations [1]..[5] and smart follow-ups.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_STOP_WORDS = frozenset({
    "a", "an", "the", "and", "or", "but", "for", "with", "in", "on", "at", "to", "from", "of", "by",
    "is", "are", "was", "were", "be", "been", "being", "this", "that", "these", "those", "it", "its",
    "me", "my", "our", "your", "you", "i", "we", "please", "plz", "pls", "can", "could", "would", "should", "will",
    "explain", "tell", "give", "show", "write", "list", "describe", "help", "make", "build", "create",
    "concise", "short", "brief", "detailed", "bullets", "bullet", "points", "sentences", "words",
    "steps", "summary", "summarize", "about", "what", "how", "why", "when", "where", "which", "who",
    "compare", "comparison", "difference", "between", "best", "top", "good", "using", "use", "into",
    "bro", "broo", "brooo", "bhai", "bhaii", "bhaiii", "yaar", "yaaar", "right", "now", "keep", "change", "one", "just",
    "ye", "yeh", "wo", "woh", "sab", "kya", "hai", "hia", "hain", "tha", "tah", "tu", "tum", "mai", "main", "maine",
    "mera", "mere", "tera", "tere", "abhi", "kuch", "bata", "batao", "samjh", "samjha", "nahi", "nhi", "kyu", "kyuu",
    "kaise", "kar", "karo", "karna", "time", "something", "anything", "stuff", "thing", "things", "huh",
})

_NON_SEARCH_GREETING_RE = re.compile(
    r"^(?:yo+|hey+|hi+|hello+|hlo+|sup|wassup|gm|gn|good\s+(?:morning|afternoon|evening|night)|thanks?|thank\s+you|ok+|okay|cool|nice|done|bye)(?:\s+(?:bro+|bhai+|aura|man|buddy|dude))?[!.?\s]*$",
    re.I,
)
_CONVERSATIONAL_NO_WEB_RE = re.compile(
    r"\b(?:ye\s+sab\s+kya|kya\s+hai\s+ye|kya\s+hua|samjh\s+nahi|what\s+is\s+this|what\s+was\s+that|why\s+did\s+you|"
    r"tell\s+me\s+what\s+to\s+build|what\s+should\s+(?:i|we)\s+build|who\s+(?:is\s+mohd\s+ahmed|built\s+you|created\s+you|made\s+you|is\s+your\s+(?:founder|ceo)))\b",
    re.I,
)
_LOCAL_ACTION_NO_WEB_RE = re.compile(
    r"\b(?:change\s+(?:your\s+|the\s+|my\s+)?wallpaper|best\s+wallpaper|next\s+wallpaper|open\s+(?:browser|chrome|edge|firefox|notepad|calculator|calc|vscode|vs\s*code|explorer|terminal|cmd|powershell|spotify|youtube|gmail|github|google|instagram|whatsapp|linkedin)|browser\s+kholo?|youtube\s+khol|take\s+a?\s*screenshot|screenshot\s+le|check\s+my\s+(?:cpu|ram|battery)|volume\s+(?:up|down)|mute\s+audio|minimize\s+all|connect\s+(?:my\s+)?(?:desktop|pc|laptop))\b",
    re.I,
)


def should_run_web_search(prompt: str) -> bool:
    """Prevents irrelevant web citations on casual greetings, conversational follow-ups, or local UI/OS commands."""
    clean = _clean_text(prompt, 240)
    if not clean or clean.startswith("/"):
        return False
    if _NON_SEARCH_GREETING_RE.match(clean):
        return False
    if _CONVERSATIONAL_NO_WEB_RE.search(clean):
        return False
    if _LOCAL_ACTION_NO_WEB_RE.search(clean):
        return False
    distilled = distill_search_query(clean, max_terms=4)
    meaningful = [w for w in distilled.split() if w.lower() not in _STOP_WORDS and len(w) >= 2]
    return len(meaningful) >= 2


def _clean_text(val: Any, cap: int = 240) -> str:
    txt = _HTML_TAG_RE.sub(" ", str(val or ""))
    txt = _WS_RE.sub(" ", txt).strip()
    return txt[:cap]


def distill_search_query(prompt: str, max_terms: int = 6) -> str:
    """Distills long conversational prompts into high-signal search keywords for crisp web citations."""
    raw = _clean_text(prompt, 240)
    if not raw:
        return ""
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9_.+#/-]{1,30}", raw)
    picked: List[str] = []
    seen = set()
    for tok in tokens:
        low = tok.lower().strip(".,?!:;()[]")
        if not low or low in _STOP_WORDS or low.isdigit() or len(low) < 2:
            continue
        if low not in seen:
            seen.add(low)
            picked.append(tok.strip(".,?!:;()[]"))
        if len(picked) >= max_terms:
            break
    return " ".join(picked) if picked else raw[:80]


def _extract_domain(url: str) -> str:
    try:
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def _safe_https_json(url: str, timeout_s: float = 2.6) -> Any:
    if not str(url).startswith("https://"):
        raise ValueError("Only HTTPS URLs are permitted")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AURA-Liberty-Research/1.0 (+https://www.aura-agent.xyz)",
            "Accept": "application/json",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # nosec B310
        if getattr(resp, "status", 200) != 200:
            return None
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _search_wikipedia(query: str, timeout_s: float = 2.4) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    try:
        q = urllib.parse.quote(query[:120], safe="")
        url = (
            f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={q}"
            f"&srlimit=3&utf8=1&format=json"
        )
        data = _safe_https_json(url, timeout_s=timeout_s)
        hits = ((data or {}).get("query") or {}).get("search") or []
        for item in hits[:3]:
            title = _clean_text(item.get("title"), 100)
            snippet = _clean_text(item.get("snippet"), 220)
            if not title:
                continue
            slug = urllib.parse.quote(title.replace(" ", "_"), safe="")
            page_url = f"https://en.wikipedia.org/wiki/{slug}"
            out.append({
                "title": title,
                "url": page_url,
                "domain": "en.wikipedia.org",
                "snippet": snippet or f"Wikipedia reference article for {title}.",
                "source": "wikipedia",
            })
    except Exception:
        pass
    return out


def _search_duckduckgo(query: str, timeout_s: float = 2.4) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    try:
        q = urllib.parse.quote(query[:140], safe="")
        url = f"https://api.duckduckgo.com/?q={q}&format=json&no_html=1&skip_disambig=1"
        data = _safe_https_json(url, timeout_s=timeout_s)
        if not isinstance(data, dict):
            return out
        abs_text = _clean_text(data.get("AbstractText"), 260)
        abs_url = str(data.get("AbstractURL") or "").strip()
        heading = _clean_text(data.get("Heading") or query, 100)
        if abs_text and abs_url.startswith("https://"):
            out.append({
                "title": heading,
                "url": abs_url,
                "domain": _extract_domain(abs_url) or "duckduckgo.com",
                "snippet": abs_text,
                "source": "duckduckgo",
            })
        for topic in (data.get("RelatedTopics") or [])[:4]:
            if isinstance(topic, dict) and topic.get("FirstURL") and topic.get("Text"):
                f_url = str(topic["FirstURL"]).strip()
                if f_url.startswith("https://"):
                    txt = _clean_text(topic["Text"], 220)
                    t_title = txt.split(" - ", 1)[0][:90] if " - " in txt else txt[:75]
                    out.append({
                        "title": t_title,
                        "url": f_url,
                        "domain": _extract_domain(f_url) or "duckduckgo.com",
                        "snippet": txt,
                        "source": "duckduckgo",
                    })
    except Exception:
        pass
    return out


def _search_hackernews(query: str, timeout_s: float = 2.4) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    try:
        q = urllib.parse.quote(query[:120], safe="")
        url = f"https://hn.algolia.com/api/v1/search?query={q}&tags=story&hitsPerPage=3"
        data = _safe_https_json(url, timeout_s=timeout_s)
        for hit in ((data or {}).get("hits") or [])[:3]:
            title = _clean_text(hit.get("title"), 110)
            link = str(hit.get("url") or "").strip()
            oid = str(hit.get("objectID") or "").strip()
            if not link.startswith("https://") and oid:
                link = f"https://news.ycombinator.com/item?id={oid}"
            if not title or not link.startswith("https://"):
                continue
            pts = int(hit.get("points") or 0)
            cmts = int(hit.get("num_comments") or 0)
            out.append({
                "title": title,
                "url": link,
                "domain": _extract_domain(link) or "news.ycombinator.com",
                "snippet": f"{title} ({pts} points, {cmts} comments on Hacker News).",
                "source": "hackernews",
            })
    except Exception:
        pass
    return out


def _search_github_repos(query: str, timeout_s: float = 2.4) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    try:
        q = urllib.parse.quote(query[:100], safe="")
        url = f"https://api.github.com/search/repositories?q={q}&sort=stars&per_page=2"
        data = _safe_https_json(url, timeout_s=timeout_s)
        for repo in ((data or {}).get("items") or [])[:2]:
            name = _clean_text(repo.get("full_name"), 90)
            link = str(repo.get("html_url") or "").strip()
            desc = _clean_text(repo.get("description"), 190)
            stars = int(repo.get("stargazers_count") or 0)
            if not name or not link.startswith("https://"):
                continue
            out.append({
                "title": f"{name} ({stars:,} stars)",
                "url": link,
                "domain": "github.com",
                "snippet": desc or f"Open-source repository {name} on GitHub.",
                "source": "github",
            })
    except Exception:
        pass
    return out


def live_web_search(query: str, max_results: int = 5, timeout_s: float = 3.2) -> List[Dict[str, Any]]:
    """Runs fast parallel HTTPS-only web searches across Wikipedia, DuckDuckGo, Hacker News, and GitHub."""
    clean_q = _clean_text(query, 180)
    if not clean_q:
        return []
    distilled_q = distill_search_query(clean_q, max_terms=5)
    search_q = distilled_q if (len(clean_q.split()) > 6 and distilled_q) else clean_q
    lim = max(1, min(8, int(max_results or 5)))

    def _run_batch(q_str: str) -> List[Dict[str, str]]:
        items: List[Dict[str, str]] = []
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = [
                pool.submit(_search_duckduckgo, q_str, min(2.4, timeout_s)),
                pool.submit(_search_wikipedia, q_str, min(2.4, timeout_s)),
                pool.submit(_search_hackernews, q_str, min(2.4, timeout_s)),
                pool.submit(_search_github_repos, q_str, min(2.2, timeout_s)),
            ]
            for f in futs:
                try:
                    items.extend(f.result(timeout=timeout_s))
                except Exception:
                    pass
        return items

    raw_items = _run_batch(search_q)
    # Fallback to top 3 sharpest keywords if initial query yielded <2 results
    if len(raw_items) < 2:
        short_q = distill_search_query(clean_q, max_terms=3)
        if short_q and short_q.lower() != search_q.lower():
            raw_items.extend(_run_batch(short_q))

    seen_urls = set()
    citations: List[Dict[str, Any]] = []
    for item in raw_items:
        u = str(item.get("url") or "").strip()
        if not u.startswith("https://") or u in seen_urls:
            continue
        seen_urls.add(u)
        citations.append({
            "id": len(citations) + 1,
            "title": item.get("title") or _extract_domain(u),
            "url": u,
            "domain": item.get("domain") or _extract_domain(u),
            "snippet": item.get("snippet") or "",
            "source": item.get("source") or "web",
        })
        if len(citations) >= lim:
            break
    return citations


def build_web_grounding_instruction(query: str, citations: List[Dict[str, Any]]) -> str:
    if not citations:
        return ""
    lines = [
        "[LIVE WEB RESEARCH CONTEXT — LIBERTY CITATION MODE]",
        f"User Query: {query[:240]}",
        "Verified live sources retrieved right now:",
    ]
    for c in citations:
        lines.append(f"[{c['id']}] {c['title']} ({c['domain']}) — {c['snippet']} | URL: {c['url']}")
    lines.append(
        "INSTRUCTION: Synthesize a direct, high-signal, factual answer grounded in these sources. "
        "Cite source numbers inline like [1], [2] whenever stating facts from them. "
        "Never fabricate URLs or unverified statistics. Keep prose clean, concise, and free of decorative emojis."
    )
    return "\n".join(lines)


def build_council_instruction() -> str:
    return (
        "[LIBERTY ENGINEERING & PRODUCT COUNCIL MODE]\n"
        "Respond with the clarity, rigor, and craft of a world-class engineering leadership review from Liberty. "
        "Structure your answer crisply across four high-signal lenses (skip filler, write like a seasoned principal engineer):\n"
        "1. **Architecture & First Principles** — Core mechanism, tradeoffs, and bottlenecks.\n"
        "2. **Security & Edge Cases** — Failure modes, abuse vectors, and defensive invariants.\n"
        "3. **Product & Craft** — User-facing clarity, latency, and simplicity.\n"
        "4. **Concrete Execution Plan** — Exact ordered next steps ready to ship today.\n"
        "Zero decorative emojis. Sharp, direct, human prose."
    )


def generate_smart_followups(prompt: str, reply: str = "", web_used: bool = False, council_used: bool = False) -> List[str]:
    """Produces 3 concise, context-relevant follow-up prompts for effortless conversational flow."""
    p_clean = _clean_text(prompt, 200)
    p_low = p_clean.lower()
    r_low = str(reply or "")[:600].lower()
    has_code_block = "```" in str(reply or "")
    if _NON_SEARCH_GREETING_RE.match(p_clean):
        return [
            "Open Universal Plugins Hub to connect Email, GitHub, or Weather",
            "Switch to the NASA Rotating Earth or Binary Hacker live wallpaper",
            "Build a responsive SaaS dashboard with live charts",
        ]
    if any(k in p_low for k in ("time", "waqt", "baje", "date", "aaj kya", "indian time", "ist", "utc", "clock")):
        return [
            "Check live weather in Hyderabad using the Weather plugin",
            "Create a focused 3-hour study or build schedule starting now",
            "Open the Universal Plugins Hub to connect live tools",
        ]
    if any(k in p_low for k in ("wallpaper", "backdrop", "theme")):
        return [
            "Switch wallpaper to NASA Rotating Earth in space",
            "Switch wallpaper to Hooded Cyan Binary Hacker",
            "Switch wallpaper to Giant Cliff Falling Waterfall",
        ]
    if any(k in p_low for k in ("open browser", "browser khol", "open youtube", "youtube khol", "open chrome", "open notepad", "open vs code", "open vscode", "open calculator", "screenshot", "desktop", "system info", "volume")) and not any(b in p_low for b in ("build ", "html", "css", "javascript", "react")):
        return [
            "Install the AURA Standalone Desktop App on this PC",
            "Open the Universal Plugins Hub to connect real tools",
            "Switch my workspace theme between Obsidian Black and Alabaster White",
        ]
    if any(k in p_low for k in ("html", "css", "javascript", "react", "web app", "landing", "ui", "calculator", "dashboard")) or "```html" in r_low:
        return [
            "Make the layout responsive for mobile screens and refine contrast",
            "Add keyboard shortcuts and localStorage state persistence",
            "Audit this code for XSS, edge cases, and performance bottlenecks",
        ]
    if any(k in p_low for k in ("upi", "scam", "phish", "security", "hack", "vuln", "auth", "encrypt", "jwt", "sql")):
        return [
            "List the top 3 concrete attack vectors and how to test each one",
            "Write automated security unit tests covering these edge cases",
            "Design a zero-trust incident checklist if this endpoint is targeted",
        ]
    if has_code_block or any(k in p_low for k in ("python", "fastapi", "sqlite", "postgres", "api", "backend", "function", "bug", "error", "debug", "code", "script", "refactor", "test")):
        return [
            "Write clean unit tests covering boundary and failure cases",
            "Optimize latency and memory footprint for low-RAM machines",
            "Show how to deploy this cleanly with zero-downtime health checks",
        ]
    if any(k in p_low for k in ("compare", "benchmark", "vs", "architecture", "database", "scale", "startup", "product")):
        return [
            "Turn this comparison into a concrete decision matrix for a 1-person team",
            "What breaks first at 10,000 daily active users and how do we prevent it?",
            "Outline a 48-hour MVP build plan with measurable milestones",
        ]
    if web_used:
        return [
            "Compare the top tradeoffs across these sources in a concise table",
            "What practical action should I take next based on this research?",
            "Highlight any conflicting claims or open uncertainties",
        ]
    if council_used:
        return [
            "Convert the execution plan into exact file-by-file code changes",
            "Red-team the weakest assumption in this architecture",
            "Trim the scope down to what ships cleanest in 24 hours",
        ]
    return [
        "Walk me through the next practical step",
        "Connect a live plugin (Email, GitHub, Weather, or any API)",
        "Switch workspace theme or living wallpaper",
    ]
