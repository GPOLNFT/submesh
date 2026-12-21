"""Transparent, reproducible heuristic scoring for Subnet Arena strategy outputs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
from urllib.parse import urlparse

from pipeline.schemas import ArenaStrategyScore, CampaignRequest, SearchSignal

GENERIC_BOILERPLATE = (
    "in today's fast-paced",
    "game-changer",
    "revolutionize",
    "leverage cutting-edge",
    "unlock the power",
    "synergy",
)


def _signal_url_matched(url: str, text_lower: str) -> bool:
    """Return True only when this specific signal URL or its domain+path appears in text."""
    clean = url.strip().lower()
    if not clean:
        return False
    if clean in text_lower:
        return True
    parsed = urlparse(clean)
    host = (parsed.netloc or "").removeprefix("www.")
    if not host:
        return False
    path = parsed.path.rstrip("/")
    if path and path != "/":
        return f"{host}{path}" in text_lower
    return host in text_lower


def _parse_signal_date(raw_date: str) -> datetime | None:
    """Parse common ISO/date formats into UTC datetime; return None if unparseable."""
    val = raw_date.strip()
    if not val or val.lower() in {"demo-mode", "n/a", "none"}:
        return None
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%b %d, %Y", "%B %d, %Y", "%d %b %Y"):
        try:
            return datetime.strptime(val[:20], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def classify_signal_freshness(
    published_at: str,
    *,
    now_utc: datetime | None = None,
) -> tuple[str, str]:
    """Classify signal age into a clear freshness tier label and UI pill tone."""
    dt = _parse_signal_date(published_at)
    if dt is None:
        return "STALE / UNDATED", "error"
    ref_now = now_utc or datetime.now(timezone.utc)
    if dt > ref_now + timedelta(days=1):
        return "STALE / UNDATED", "error"
    age_days = max(0, (ref_now - dt).days)
    if age_days <= 30:
        return "VERY FRESH", "cyan"
    if age_days <= 90:
        return "RECENT", "cyan"
    if age_days <= 180:
        return "AGING", "fallback_live"
    if age_days <= 540:
        return "HISTORICAL", "simulated"
    return "STALE / UNDATED", "error"


def _freshness_score(
    signals: list[SearchSignal],
    *,
    now_utc: datetime | None = None,
) -> tuple[float, str]:
    """Score real age in days (rejecting future or unparseable timestamps)."""
    if not signals:
        return 0.0, "No signals"
    ref_now = now_utc or datetime.now(timezone.utc)
    max_allowed = ref_now + timedelta(days=1)

    ages: list[int] = []
    future_count = 0
    for sig in signals:
        dt = _parse_signal_date(sig.published_at)
        if dt is None:
            continue
        if dt > max_allowed:
            future_count += 1
            continue
        ages.append(max(0, (ref_now - dt).days))

    if not ages:
        suffix = f" ({future_count} future-dated ignored)" if future_count else ""
        return 0.0, f"Unverified/undated{suffix}"

    avg_age = sum(ages) / len(ages)
    if avg_age <= 30:
        pts = 5.0
    elif avg_age <= 180:
        pts = 3.0
    elif avg_age <= 365:
        pts = 1.5
    else:
        pts = 0.5
    return pts, f"{len(ages)}/{len(signals)} dated (avg {avg_age:.0f}d old)"


def _claim_evidence_alignment(
    sentences: list[str],
    signals: list[SearchSignal],
) -> tuple[int, int]:
    """Count distinct signals whose URL AND topic keywords co-occur in the same claim sentence."""
    cited_urls = 0
    aligned_claims = 0
    seen_urls: set[str] = set()

    for sig in signals:
        if not sig.url or sig.url in seen_urls:
            continue
        seen_urls.add(sig.url)
        sig_terms = set(re.findall(r"\b[a-z0-9]{4,}\b", f"{sig.title} {sig.snippet}".lower()))
        matched_sentences = [s for s in sentences if _signal_url_matched(sig.url, s)]
        if not matched_sentences:
            continue
        cited_urls += 1
        # Verify at least one sentence citing this URL shares substantive terms with the source
        if any(len(sig_terms & set(re.findall(r"\b[a-z0-9]{4,}\b", ms))) >= 1 for ms in matched_sentences):
            aligned_claims += 1

    return cited_urls, aligned_claims


def _count_unverified_urls(text_lower: str, signals: list[SearchSignal]) -> int:
    """Count distinct HTTP(S) URLs in output text that do not match any verified SearchSignal."""
    found = set(re.findall(r"https?://[^\s)\]}\"'<>]+", text_lower))
    unverified = 0
    for raw_url in found:
        cleaned = raw_url.rstrip(".,;:!?")
        if not any(_signal_url_matched(sig.url, cleaned) for sig in signals if sig.url):
            unverified += 1
    return unverified


def score_arena_strategy(
    output_text: str,
    req: CampaignRequest,
    signals: list[SearchSignal],
    *,
    now_utc: datetime | None = None,
) -> ArenaStrategyScore:
    """Score an Arena strategy using repeatable rule-based criteria (heuristic estimate)."""
    text_lower = output_text.lower()
    raw_lines = [ln.strip() for ln in re.split(r"(?:\n|(?<=[.!?])\s+)", text_lower) if ln.strip()]
    unique_sentences = list(dict.fromkeys(raw_lines))
    unique_text = " ".join(unique_sentences)
    words = re.findall(r"\b\w+\b", unique_text)
    unique_word_set = set(words)

    # 1. Evidence support (30 pts): aligned URL+claim citations + term overlap + real date age
    distinct_urls = {s.url for s in signals if s.url}
    cited_urls, aligned_claims = _claim_evidence_alignment(unique_sentences, signals)
    signal_terms = {
        w
        for s in signals
        for w in re.findall(r"\b[a-z0-9]{5,}\b", f"{s.title} {s.snippet}".lower())
    }
    term_overlap = len(signal_terms & unique_word_set)
    fresh_pts, fresh_note = _freshness_score(signals, now_utc=now_utc)

    # Bare unaligned URLs earn only 2.0 pts; claim-aligned citations earn 6.5 pts each
    unaligned_urls = max(0, cited_urls - aligned_claims)
    url_pts = min(13.0, aligned_claims * 6.5 + unaligned_urls * 2.0)
    term_pts = min(12.0, term_overlap * 1.5)
    caveat_penalty = 6.0 if ("no live signals" in unique_text or "evidence unavailable" in unique_text) else 0.0
    unverified_urls = _count_unverified_urls(unique_text, signals) if signals else 0
    unverified_penalty = min(6.0, unverified_urls * 2.0)
    evidence_pts = max(0.0, min(30.0, url_pts + term_pts + fresh_pts - caveat_penalty - unverified_penalty))

    # 2. Problem solving quality (25 pts)
    problem_keywords = ("gap", "competitor", "pain", "problem", "risk", "advantage", "position")
    prob_hits = sum(1 for kw in problem_keywords if kw in unique_word_set or kw in unique_text)
    length_bonus = 7.0 if len(words) >= 55 else (len(words) / 55.0) * 7.0
    problem_pts = min(25.0, prob_hits * 3.0 + length_bonus)

    # 3. Actionability (20 pts)
    step_markers = len(re.findall(r"(?:^|\n)\s*(?:\d+[.)]|[-*]|day\s*\d+)", text_lower))
    action_verbs = sum(
        1 for v in ("launch", "test", "publish", "measure", "ship", "target", "run") if v in unique_word_set
    )
    action_pts = min(20.0, step_markers * 3.0 + action_verbs * 2.0)

    # 4. Audience fit (15 pts)
    audience_terms = {w for w in re.findall(r"\b[a-z0-9]{4,}\b", req.target_audience.lower())}
    aud_hits = len(audience_terms & unique_word_set)
    brand_hit = 5.0 if req.business_name.lower() in unique_text else 0.0
    audience_pts = min(15.0, brand_hit + min(10.0, aud_hits * 3.5))

    # 5. Originality (10 pts)
    boilerplate_hits = sum(1 for phrase in GENERIC_BOILERPLATE if phrase in unique_text)
    raw_words = re.findall(r"\b\w+\b", text_lower)
    unique_ratio = (len(set(raw_words)) / len(raw_words)) if raw_words else 0.0
    originality_pts = max(0.0, min(10.0, (unique_ratio * 12.0) - boilerplate_hits * 3.0))

    total = round(evidence_pts + problem_pts + action_pts + audience_pts + originality_pts, 1)
    unverified_note = f" · {unverified_urls} unverified URLs" if unverified_urls else ""
    rationale = (
        f"{aligned_claims}/{len(distinct_urls)} claim-aligned URLs ({cited_urls} cited) · "
        f"{term_overlap} evidence terms · {fresh_note} · {step_markers} steps · "
        f"{aud_hits} audience matches · {boilerplate_hits} hype phrases{unverified_note}"
    )
    return ArenaStrategyScore(
        evidence_support=round(evidence_pts, 1),
        problem_solving=round(problem_pts, 1),
        actionability=round(action_pts, 1),
        audience_fit=round(audience_pts, 1),
        originality=round(originality_pts, 1),
        total_score=total,
        freshness_note=fresh_note,
        rationale=rationale,
    )
