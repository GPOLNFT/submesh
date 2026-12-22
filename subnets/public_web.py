"""Zero-cost live public web search with 10m TTL cache, freshness, domain & reachability checks."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import html
import re
import time
from typing import Any, Literal
from urllib.parse import urlparse

import httpx

from config import get_api_key
from pipeline.schemas import SearchSignal
from subnets.desearch_sn22 import _clean_url

HN_ALGOLIA_URL = "https://hn.algolia.com/api/v1/search"
GITHUB_REPOS_URL = "https://api.github.com/search/repositories"
CACHE_TTL_SECONDS = 600.0

# Key: normalized query string -> (monotonic_timestamp, list[SearchSignal])
_PUBLIC_WEB_CACHE: dict[str, tuple[float, list[SearchSignal]]] = {}

_ANECDOTE_HOST_PREFIXES = (
    "devblogs.",
    "medium.com",
    "substack.com",
    "blogspot.com",
    "wordpress.com",
    "tumblr.com",
)

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "b2b", "be", "build", "by", "clear", "competitor",
    "day", "days", "for", "from", "gap", "gaps", "help", "identify", "in", "into",
    "is", "it", "launch", "launching", "market", "of", "on", "or", "plan",
    "positioning", "posts", "product", "research", "saas", "strategy", "target", "teams",
    "that", "the", "their", "this", "to", "using", "we", "with", "workflow",
}


def clear_public_web_cache() -> None:
    """Clear the 10-minute in-memory query cache (primarily for tests)."""
    _PUBLIC_WEB_CACHE.clear()


def _extract_search_keywords(business_name: str, prompt: str) -> tuple[list[str], list[str]]:
    """Return (queries, relevance_terms) built strictly from domain terms without fabricated brand names."""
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
        fallback = business_name.strip() or "startup"
        return [fallback], [fallback.lower()]
    queries = [" ".join(chosen[:3])]
    if len(chosen) >= 2:
        broad = " ".join(chosen[:2])
        if broad not in queries:
            queries.append(broad)
    return queries, chosen


def _parse_iso_date(date_str: str) -> datetime | None:
    if not date_str or len(date_str) < 10:
        return None
    try:
        return datetime.strptime(date_str[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _is_fresh_enough(date_str: str, max_age_days: int, now_utc: datetime) -> bool:
    parsed = _parse_iso_date(date_str)
    if not parsed:
        return False
    age_days = (now_utc - parsed).days
    return 0 <= age_days <= max_age_days


def _is_anecdote_domain(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host.startswith(p) or host == p or host.endswith(f".{p}") for p in _ANECDOTE_HOST_PREFIXES)


def _is_topic_relevant(title: str, snippet: str, relevance_terms: list[str]) -> bool:
    title_low = title.lower()
    haystack = f"{title_low} {snippet.lower()}"
    if not relevance_terms:
        return True
    matches = sum(1 for term in relevance_terms if re.search(rf"\b{re.escape(term)}\w*", haystack))
    needed = 2 if len(relevance_terms) >= 2 else 1
    if len(relevance_terms) >= 4:
        has_title_hit = any(re.search(rf"\b{re.escape(term)}\w*", title_low) for term in relevance_terms)
        return matches >= needed and has_title_hit
    return matches >= needed


def _classify_hn_signal(title: str, url: str) -> Literal["commercial", "community"]:
    low = title.lower()
    host = (urlparse(url).hostname or "").lower()
    commercial_hints = ("saas", "b2b", "crm", "platform", "pricing", "support", "agent", "invoice", "fleet", "clinic")
    if "launch hn" in low or ("show hn" in low and any(h in low for h in commercial_hints)):
        return "commercial"
    if "news.ycombinator.com" not in host and any(h in low for h in commercial_hints):
        return "commercial"
    return "community"


def _check_url_live(
    url: str,
    *,
    timeout_seconds: float = 4.5,
    transport: httpx.BaseTransport | None = None,
) -> bool:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; SubMeshBot/1.0)", "Accept": "text/html,application/json"}
    try:
        with httpx.Client(timeout=timeout_seconds, follow_redirects=True, transport=transport, headers=headers) as client:
            resp = client.head(url)
            if resp.status_code in {405, 501}:
                resp = client.get(url)
            if 200 <= resp.status_code < 400:
                return True
            if resp.status_code in {403, 429}:
                return False
            get_resp = client.get(url)
            return 200 <= get_resp.status_code < 400
    except Exception:
        return False


def fetch_public_web_signals(
    business_name: str,
    prompt: str,
    *,
    timeout_seconds: float = 14.0,
    max_results: int = 6,
    max_age_days: int = 540,
    verify_urls: bool = True,
    use_cache: bool = True,
    now_utc: datetime | None = None,
    transport: httpx.BaseTransport | None = None,
    reachability_transport: httpx.BaseTransport | None = None,
) -> tuple[list[SearchSignal], float, str]:
    """Fetch fresh, relevant, HTTP-verified web sources from HN & GitHub with 10m TTL cache ($0.00)."""
    ref_now = now_utc or datetime.now(timezone.utc)
    cutoff_dt = ref_now - timedelta(days=max_age_days)
    cutoff_unix = int(cutoff_dt.timestamp())
    cutoff_iso = cutoff_dt.strftime("%Y-%m-%d")

    queries, relevance_terms = _extract_search_keywords(business_name, prompt)
    cache_key = f"{queries[0]}|{max_results}|{max_age_days}"
    can_use_cache = use_cache
    if can_use_cache and cache_key in _PUBLIC_WEB_CACHE:
        ts, cached_signals = _PUBLIC_WEB_CACHE[cache_key]
        if (time.monotonic() - ts) <= CACHE_TTL_SECONDS and cached_signals:
            return (
                list(cached_signals),
                0.5,
                f"Served {len(cached_signals)} cached fresh HTTP-verified web sources (10m TTL, $0.00) for '{queries[0]}'.",
            )

    started = time.perf_counter()
    candidates: list[SearchSignal] = []
    seen_urls: set[str] = set()
    base_headers = {"User-Agent": "SubMesh-Bittensor-Agent/1.0", "Accept": "application/json"}
    gh_token = get_api_key("GITHUB_TOKEN") if transport is None else ""
    gh_headers = {**base_headers, **({"Authorization": f"Bearer {gh_token}"} if gh_token else {})}

    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport, headers=base_headers) as client:
            for q in queries:
                try:
                    hn_resp = client.get(
                        HN_ALGOLIA_URL,
                        params={
                            "query": q,
                            "tags": "story",
                            "numericFilters": f"created_at_i>{cutoff_unix}",
                            "hitsPerPage": 10,
                        },
                    )
                    if hn_resp.status_code < 400:
                        for h in hn_resp.json().get("hits", []):
                            if not isinstance(h, dict):
                                continue
                            raw_url = str(h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID', '')}")
                            url = _clean_url(raw_url)
                            title = html.unescape(str(h.get("title") or "")).strip()
                            created = str(h.get("created_at") or "")[:10]
                            if (
                                not url
                                or not title
                                or url in seen_urls
                                or _is_anecdote_domain(url)
                                or not _is_fresh_enough(created, max_age_days, ref_now)
                            ):
                                continue
                            points = int(h.get("points") or 0)
                            comments = int(h.get("num_comments") or 0)
                            raw_snip = html.unescape(str(h.get("story_text") or "")).strip()
                            snippet = re.sub(r"<[^>]+>", " ", raw_snip).strip() if raw_snip else (
                                f"Hacker News signal ({points} points, {comments} comments) matching '{q}'."
                            )
                            if not _is_topic_relevant(title, snippet, relevance_terms):
                                continue
                            seen_urls.add(url)
                            candidates.append(
                                SearchSignal(
                                    source="web",
                                    category=_classify_hn_signal(title, url),
                                    title=title[:140],
                                    url=url,
                                    published_at=created,
                                    snippet=snippet[:320],
                                )
                            )
                except Exception:
                    pass

                try:
                    gh_resp = client.get(
                        GITHUB_REPOS_URL,
                        params={"q": f"{q} pushed:>{cutoff_iso}", "sort": "stars", "per_page": 6},
                        headers=gh_headers,
                    )
                    if gh_resp.status_code < 400:
                        items: list[dict[str, Any]] = gh_resp.json().get("items", [])
                        for repo in items:
                            if not isinstance(repo, dict):
                                continue
                            url = _clean_url(str(repo.get("html_url") or ""))
                            name = str(repo.get("full_name") or "").strip()
                            updated = str(repo.get("pushed_at") or repo.get("updated_at") or "")[:10]
                            if not url or not name or url in seen_urls or not _is_fresh_enough(updated, max_age_days, ref_now):
                                continue
                            stars = int(repo.get("stargazers_count") or 0)
                            desc = html.unescape(str(repo.get("description") or "")).strip() or f"Active repository for '{q}'."
                            title = f"GitHub: {name} ({stars:,} stars)"
                            if not _is_topic_relevant(title, desc, relevance_terms):
                                continue
                            seen_urls.add(url)
                            candidates.append(
                                SearchSignal(
                                    source="web",
                                    category="oss",
                                    title=title[:140],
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

    if candidates:
        candidates.sort(
            key=lambda s: (
                1 if s.category == "commercial" else 0,
                sum(2 for t in relevance_terms if t in s.title.lower())
                + sum(1 for t in relevance_terms if t in s.snippet.lower()),
            ),
            reverse=True,
        )

    if verify_urls and candidates:
        pool_targets = candidates[: max_results * 2]
        with ThreadPoolExecutor(max_workers=min(8, len(pool_targets))) as pool:
            flags = list(
                pool.map(
                    lambda s: _check_url_live(s.url, transport=reachability_transport),
                    pool_targets,
                )
            )
        verified = [sig for sig, ok in zip(pool_targets, flags) if ok][:max_results]
    else:
        verified = candidates[:max_results]

    elapsed = round((time.perf_counter() - started) * 1000.0, 1)
    if not verified:
        return [], elapsed, f"Public web search returned 0 fresh, reachable matches for '{queries[0]}'."

    if can_use_cache:
        _PUBLIC_WEB_CACHE[cache_key] = (time.monotonic(), list(verified))

    return (
        verified,
        elapsed,
        f"Fetched {len(verified)} fresh HTTP-verified web sources (HN + GitHub, <={max_age_days}d, $0.00 cost) for '{queries[0]}'.",
    )
