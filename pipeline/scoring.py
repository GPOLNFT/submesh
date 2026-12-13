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


def score_arena_strategy(
    output_text: str,
    req: CampaignRequest,
    signals: list[SearchSignal],
) -> ArenaStrategyScore:
    """Score an Arena strategy using repeatable rule-based criteria (not an external LLM)."""
    text_lower = output_text.lower()
    words = re.findall(r"\b\w+\b", text_lower)

    # 1. Evidence support (30 pts): per-source URL attribution + distinct signal term grounding
    distinct_urls = list({s.url for s in signals if s.url})
    url_hits = sum(1 for u in distinct_urls if _signal_url_matched(u, text_lower))
    signal_terms = {
        w
        for s in signals
        for w in re.findall(r"\b[a-z0-9]{5,}\b", f"{s.title} {s.snippet}".lower())
    }
    term_overlap = len(signal_terms & set(words))
    url_pts = min(15.0, url_hits * 7.5)
    term_pts = min(15.0, term_overlap * 1.8)
    evidence_pts = min(30.0, url_pts + term_pts)

    # 2. Problem solving quality (25 pts): discusses pain points, competitors, differentiation
    problem_keywords = ("gap", "competitor", "pain", "problem", "risk", "advantage", "position")
    prob_hits = sum(1 for kw in problem_keywords if kw in text_lower)
    length_bonus = 7.0 if len(words) >= 60 else (len(words) / 60.0) * 7.0
    problem_pts = min(25.0, prob_hits * 3.0 + length_bonus)

    # 3. Actionability (20 pts): numbered steps, concrete timelines, clear deliverables
    step_markers = len(re.findall(r"(?:^|\n)\s*(?:\d+[.)]|[-*]|day\s*\d+)", text_lower))
    action_verbs = sum(
        1 for v in ("launch", "test", "publish", "measure", "ship", "target", "run") if v in text_lower
    )
    action_pts = min(20.0, step_markers * 3.0 + action_verbs * 2.0)

    # 4. Audience fit (15 pts): references product name and target audience terms
    audience_terms = {w for w in re.findall(r"\b[a-z0-9]{4,}\b", req.target_audience.lower())}
    aud_hits = len(audience_terms & set(words))
    brand_hit = 5.0 if req.business_name.lower() in text_lower else 0.0
    audience_pts = min(15.0, brand_hit + min(10.0, aud_hits * 3.5))

    # 5. Originality (10 pts): penalizes generic hype phrases, rewards lexical diversity
    boilerplate_hits = sum(1 for phrase in GENERIC_BOILERPLATE if phrase in text_lower)
    unique_ratio = (len(set(words)) / len(words)) if words else 0.0
    originality_pts = max(0.0, min(10.0, (unique_ratio * 12.0) - boilerplate_hits * 3.0))

    total = round(evidence_pts + problem_pts + action_pts + audience_pts + originality_pts, 1)
    rationale = (
        f"{url_hits}/{len(distinct_urls)} cited URLs · {term_overlap} signal terms · "
        f"{step_markers} structured steps · {aud_hits} audience matches · {boilerplate_hits} hype phrases"
    )
    return ArenaStrategyScore(
        evidence_support=round(evidence_pts, 1),
        problem_solving=round(problem_pts, 1),
        actionability=round(action_pts, 1),
        audience_fit=round(audience_pts, 1),
        originality=round(originality_pts, 1),
        total_score=total,
        rationale=rationale,
    )
