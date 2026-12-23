"""Pydantic v2 data contracts for SubMesh Evidence-to-Action workflows and telemetry."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field


class CampaignRequest(BaseModel):
    """User input defining an Evidence-to-Action intelligence & strategy request."""

    business_name: str = Field(..., min_length=2, description="Product or business name")
    prompt: str = Field(..., min_length=10, description="Goal, product description, and challenge")
    target_audience: str = Field(default="Early adopters & tech-savvy founders")
    budget_note: str = Field(default="Lean startup launch")
    execution_mode: Literal["live", "demo"] = Field(
        default="live",
        description="Explicitly choose Live Bittensor mode or offline Demo Simulation mode",
    )
    allow_evidence_free: bool = Field(
        default=False,
        description="In Live mode, allow synthesis even if SN22 evidence fails (explicitly marked ungrounded)",
    )
    skip_web_search: bool = Field(
        default=False,
        description="Skip SN22 paid search intentionally",
    )
    allow_public_web_fallback: bool = Field(
        default=False,
        description="Use zero-cost live public web search (HN + GitHub) when SN22 is unavailable/unfunded",
    )
    verify_chain_anchor: bool = Field(
        default=False,
        description="Verify live Finney chain state via free-tier SN19 Blockmachine JSON-RPC",
    )
    primary_llm_subnet: Literal["sybil", "chutes", "heyditto", "nineteen"] = Field(default="sybil")
    enable_arena: bool = Field(default=True, description="Run SN64 vs SN19 side-by-side comparison")
    enable_visuals: bool = Field(default=True, description="Generate hero visual via Corcel SN18")
    timeout_seconds: float = Field(default=35.0, ge=5.0, le=120.0)


class SearchSignal(BaseModel):
    """Normalized real-time evidence item retrieved from Subnet 22 or public web index."""

    source: Literal["web", "x", "reddit"] = "web"
    category: Literal["oss", "commercial", "community", "web"] = "web"
    title: str
    url: str = ""
    published_at: str = ""
    snippet: str


class SubnetTelemetry(BaseModel):
    """Execution provenance record for a single subnet invocation."""

    step_name: str
    subnet_name: str
    netuid: int
    model_or_endpoint: str
    latency_ms: float
    status: Literal["live", "fallback_live", "simulated", "error", "skipped"]
    routing_path: Literal["primary", "fallback", "arena", "discovery"]
    cost_usd: float | None = None
    cost_status: Literal["actual", "estimated", "unknown"] = "unknown"
    tokens_used: int | None = None
    detail: str = ""
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    )


class CostSummary(BaseModel):
    """Honest 3-way accounting separating Actual, Estimated, and Unknown-cost calls."""

    actual_usd: float = 0.0
    actual_calls: int = 0
    estimated_usd: float = 0.0
    estimated_calls: int = 0
    unknown_calls: int = 0

    def display_label(self) -> str:
        parts: list[str] = []
        if self.actual_calls > 0:
            parts.append(f"${self.actual_usd:.4f} actual")
        if self.estimated_calls > 0:
            parts.append(f"~${self.estimated_usd:.4f} est.")
        if self.unknown_calls > 0:
            parts.append(f"{self.unknown_calls} unknown")
        return " | ".join(parts) if parts else "$0.0000"


class CampaignBrief(BaseModel):
    """Structured Evidence-to-Action strategy brief."""

    executive_summary: str
    market_opportunities: list[str] = Field(default_factory=list)
    competitor_gaps: list[str] = Field(default_factory=list)
    positioning_statement: str
    target_personas: list[str] = Field(default_factory=list)
    social_posts: list[str] = Field(default_factory=list)
    ad_angles: list[str] = Field(default_factory=list)
    seven_day_plan: list[str] = Field(default_factory=list)
    cited_urls: list[str] = Field(default_factory=list)
    related_urls: list[str] = Field(default_factory=list)
    image_prompt: str


class ArenaStrategyScore(BaseModel):
    """Transparent, rule-based quality breakdown for an Arena strategy output."""

    evidence_support: float = Field(..., ge=0.0, le=30.0)
    problem_solving: float = Field(..., ge=0.0, le=25.0)
    actionability: float = Field(..., ge=0.0, le=20.0)
    audience_fit: float = Field(..., ge=0.0, le=15.0)
    originality: float = Field(..., ge=0.0, le=10.0)
    total_score: float = Field(..., ge=0.0, le=100.0)
    freshness_note: str = ""
    rationale: str = ""


class ArenaComparison(BaseModel):
    """Side-by-side strategy evaluation across two distinct inference subnets."""

    task_label: str
    primary_subnet: str
    primary_netuid: int
    primary_model: str
    primary_latency_ms: float
    primary_status: str
    primary_output: str
    primary_score: ArenaStrategyScore | None = None
    secondary_subnet: str
    secondary_netuid: int
    secondary_model: str
    secondary_latency_ms: float
    secondary_status: str
    secondary_output: str
    secondary_score: ArenaStrategyScore | None = None
    recommended_winner: str = ""


class VisualAsset(BaseModel):
    """Generated campaign visual metadata and payload."""

    prompt: str
    image_url: str = ""
    image_b64: str = ""
    svg_preview: str = ""
    status: Literal["live", "simulated", "skipped", "error"]
    note: str = ""


class SubMeshRunResult(BaseModel):
    """Complete output of a single SubMesh multi-subnet workflow run."""

    request: CampaignRequest
    evidence_status: Literal["verified_live", "simulated", "unavailable"] = "unavailable"
    signals: list[SearchSignal] = Field(default_factory=list)
    brief: CampaignBrief | None = None
    arena: ArenaComparison | None = None
    visual: VisualAsset | None = None
    telemetry: list[SubnetTelemetry] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    total_latency_ms: float = 0.0
    cost_summary: CostSummary = Field(default_factory=CostSummary)
    distinct_live_netuids: list[int] = Field(default_factory=list)
    chain_anchor: SubnetTelemetry | None = None
    sn64_catalog_summary: str = ""
