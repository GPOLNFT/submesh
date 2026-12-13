"""Transparent, reproducible heuristic scoring for Subnet Arena strategy outputs."""

from __future__ import annotations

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


def _freshness_score(signals: list[SearchSignal]) -> tuple[float, str]:
    """Award up to 5 points when retrieved signals carry recent 2025/2026 timestamps."""
    if not signals:
        return 0.0, "No signals to verify freshness"
    dated = [s.published_at for s in signals if s.published_at]
    recent = [d for d in dated if any(yr in d for yr in ("2026", "2025"))]
    if recent:
        ratio = len(recent) / len(signals)
        return round(ratio * 5.0, 1), f"{len(recent)}/{len(signals)} recent sources"
    if dated:
        return 1.5, f"{len(dated)}/{len(signals)} dated sources (older/demo)"
    return 0.0, "Undated sources"


def score_arena_strategy(
    output_text: str,
    req: CampaignRequest,
    signals: list[SearchSignal],
) -> ArenaStrategyScore:
    """Score an Arena strategy using repeatable rule-based criteria (not an external LLM)."""
    text_lower = output_text.lower()
    # Deduplicate sentences/lines (preserve dots inside URLs) to prevent copy-paste inflation
    raw_lines = [ln.strip() for ln in re.split(r"(?:\n|(?<=[.!?])\s+)", text_lower) if ln.strip()]
    unique_text = " ".join(dict.fromkeys(raw_lines))
    words = re.findall(r"\b\w+\b", unique_text)
    unique_word_set = set(words)

    # 1. Evidence support (30 pts): per-source URL attribution + term alignment + freshness
    distinct_urls = list({s.url for s in signals if s.url})
    url_hits = sum(1 for u in distinct_urls if _signal_url_matched(u, unique_text))
    signal_terms = {
        w
        for s in signals
        for w in re.findall(r"\b[a-z0-9]{5,}\b", f"{s.title} {s.snippet}".lower())
    }
    term_overlap = len(signal_terms & unique_word_set)
    fresh_pts, fresh_note = _freshness_score(signals)

    url_pts = min(13.0, url_hits * 6.5)
    term_pts = min(12.0, term_overlap * 1.5)
    caveat_penalty = 6.0 if ("no live signals" in unique_text or "evidence unavailable" in unique_text) else 0.0
    evidence_pts = max(0.0, min(30.0, url_pts + term_pts + fresh_pts - caveat_penalty))

    # 2. Problem solving quality (25 pts): discusses pain points, competitors, differentiation
    problem_keywords = ("gap", "competitor", "pain", "problem", "risk", "advantage", "position")
    prob_hits = sum(1 for kw in problem_keywords if kw in unique_word_set or kw in unique_text)
    length_bonus = 7.0 if len(words) >= 55 else (len(words) / 55.0) * 7.0
    problem_pts = min(25.0, prob_hits * 3.0 + length_bonus)

    # 3. Actionability (20 pts): numbered steps, concrete timelines, clear deliverables
    step_markers = len(re.findall(r"(?:^|\n)\s*(?:\d+[.)]|[-*]|day\s*\d+)", text_lower))
    action_verbs = sum(
        1 for v in ("launch", "test", "publish", "measure", "ship", "target", "run") if v in unique_word_set
    )
    action_pts = min(20.0, step_markers * 3.0 + action_verbs * 2.0)

    # 4. Audience fit (15 pts): references product name and target audience terms
    audience_terms = {w for w in re.findall(r"\b[a-z0-9]{4,}\b", req.target_audience.lower())}
    aud_hits = len(audience_terms & unique_word_set)
    brand_hit = 5.0 if req.business_name.lower() in unique_text else 0.0
    audience_pts = min(15.0, brand_hit + min(10.0, aud_hits * 3.5))

    # 5. Originality (10 pts): penalizes generic hype phrases, rewards lexical diversity
    boilerplate_hits = sum(1 for phrase in GENERIC_BOILERPLATE if phrase in unique_text)
    raw_words = re.findall(r"\b\w+\b", text_lower)
    unique_ratio = (len(set(raw_words)) / len(raw_words)) if raw_words else 0.0
    originality_pts = max(0.0, min(10.0, (unique_ratio * 12.0) - boilerplate_hits * 3.0))

    total = round(evidence_pts + problem_pts + action_pts + audience_pts + originality_pts, 1)
    rationale = (
        f"{url_hits}/{len(distinct_urls)} cited URLs · {term_overlap} evidence terms · "
        f"{fresh_note} · {step_markers} steps · {aud_hits} audience matches · {boilerplate_hits} hype phrases"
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
