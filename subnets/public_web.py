"""Zero-cost live public web & developer-community search fallback for SubMesh."""

from __future__ import annotations

import re
import time
from typing import Any

import httpx

from pipeline.schemas import SearchSignal
from subnets.desearch_sn22 import _clean_url

HN_ALGOLIA_URL = "https://hn.algolia.com/api/v1/search"
GITHUB_REPOS_URL = "https://api.github.com/search/repositories"

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "build", "by", "clear", "competitor",
    "day", "days", "for", "from", "gap", "gaps", "help", "identify", "in", "into",
    "is", "it", "launch", "launching", "market", "of", "on", "or", "plan",
    "positioning", "posts", "product", "research", "strategy", "target", "that",
    "the", "their", "this", "to", "using", "we", "with", "workflow",
}


def _extract_search_keywords(business_name: str, prompt: str) -> list[str]:
    """Distill primary (3-4 word) and broad (2 word) market queries without fabricated brand names."""
    brand_words = set(re.findall(r"[A-Za-z0-9]{2,}", business_name.lower()))
    raw_words = re.findall(r"[A-Za-z0-9]{3,}", prompt.lower())
    chosen: list[str] = []
    for w in raw_words:
        if w in _STOPWORDS or w in brand_words or w in chosen or w.isdigit():
            continue
        chosen.append(w)
        if len(chosen) >= 4:
            break
    if not chosen:
        fallback = business_name.strip() or "ai startup"
        return [fallback]
    queries = [" ".join(chosen[:3])]
    if len(chosen) >= 2:
        broad = " ".join(chosen[:2])
        if broad not in queries:
            queries.append(broad)
    return queries


def fetch_public_web_signals(
    business_name: str,
    prompt: str,
    *,
    timeout_seconds: float = 12.0,
    max_results: int = 6,
    transport: httpx.BaseTransport | None = None,
) -> tuple[list[SearchSignal], float, str]:
    """Fetch real dated web/community evidence from Hacker News & GitHub ($0.00 cost)."""
    queries = _extract_search_keywords(business_name, prompt)
    started = time.perf_counter()
    signals: list[SearchSignal] = []
    seen_urls: set[str] = set()
    headers = {"User-Agent": "SubMesh-Bittensor-Agent/1.0", "Accept": "application/json"}

    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport, headers=headers) as client:
            for q in queries:
                if len(signals) >= max_results:
                    break
                try:
                    hn_resp = client.get(
                        HN_ALGOLIA_URL,
                        params={"query": q, "tags": "story", "hitsPerPage": 5},
                    )
                    if hn_resp.status_code < 400:
                        hits = hn_resp.json().get("hits", [])
                        for h in hits:
                            if not isinstance(h, dict):
                                continue
                            raw_url = str(h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID', '')}")
                            url = _clean_url(raw_url)
                            title = str(h.get("title") or "").strip()
                            if not url or not title or url in seen_urls:
                                continue
                            seen_urls.add(url)
                            created = str(h.get("created_at") or "")[:10]
                            points = int(h.get("points") or 0)
                            comments = int(h.get("num_comments") or 0)
                            snippet = str(h.get("story_text") or "").strip()
                            if not snippet:
                                snippet = f"Hacker News discussion ({points} points, {comments} comments) matching '{q}'."
                            signals.append(
                                SearchSignal(
                                    source="web",
                                    title=title[:140],
                                    url=url,
                                    published_at=created,
                                    snippet=re.sub(r"<[^>]+>", " ", snippet)[:320].strip(),
                                )
                            )
                except Exception:
                    pass

                try:
                    gh_resp = client.get(
                        GITHUB_REPOS_URL,
                        params={"q": q, "sort": "stars", "per_page": 4},
                    )
                    if gh_resp.status_code < 400:
                        items: list[dict[str, Any]] = gh_resp.json().get("items", [])
                        for repo in items:
                            if not isinstance(repo, dict):
                                continue
                            url = _clean_url(str(repo.get("html_url") or ""))
                            name = str(repo.get("full_name") or "").strip()
                            if not url or not name or url in seen_urls:
                                continue
                            seen_urls.add(url)
                            updated = str(repo.get("updated_at") or repo.get("pushed_at") or "")[:10]
                            stars = int(repo.get("stargazers_count") or 0)
                            desc = str(repo.get("description") or "").strip() or f"Open-source project matching '{q}'."
                            signals.append(
                                SearchSignal(
                                    source="web",
                                    title=f"GitHub: {name} ({stars:,} stars)",
                                    url=url,
                                    published_at=updated,
                                    snippet=desc[:320],
                                )
                            )
                except Exception:
                    pass
    except Exception as exc:
        elapsed = round((time.perf_counter() - started) * 1000.0, 1)
        return [], elapsed, f"Public web search error: {exc}"

    elapsed = round((time.perf_counter() - started) * 1000.0, 1)
    limited = signals[:max_results]
    if not limited:
        return [], elapsed, f"Public web search returned 0 matches for '{queries[0]}'."
    return limited, elapsed, f"Fetched {len(limited)} live dated web sources (HN + GitHub, $0.00 cost) for '{queries[0]}'."
