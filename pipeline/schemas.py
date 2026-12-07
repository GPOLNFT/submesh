"""Pydantic v2 data contracts for SubMesh workflows and execution telemetry."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field


class CampaignRequest(BaseModel):
    """User input defining the product or business campaign request."""

    business_name: str = Field(..., min_length=2, description="Product or business name")
    prompt: str = Field(..., min_length=10, description="Goal, product description, and target market")
    target_audience: str = Field(default="Early adopters & tech-savvy founders")
    budget_note: str = Field(default="Lean startup launch")
    primary_llm_subnet: Literal["chutes", "nineteen"] = Field(default="chutes")
    enable_arena: bool = Field(default=True, description="Run SN64 vs SN19 side-by-side comparison")
    enable_visuals: bool = Field(default=True, description="Generate campaign hero visual")
    timeout_seconds: float = Field(default=35.0, ge=5.0, le=120.0)


class SearchSignal(BaseModel):
    """Normalized real-time intelligence item retrieved from Subnet 22."""

    source: Literal["web", "x", "reddit"] = "web"
    title: str
    url: str = ""
    snippet: str


class SubnetTelemetry(BaseModel):
    """Execution provenance record for a single subnet invocation."""

    step_name: str
    subnet_name: str
    netuid: int
    model_or_endpoint: str
    latency_ms: float
    status: Literal["live", "fallback_live", "simulated", "error"]
    routing_path: Literal["primary", "fallback", "arena", "discovery"]
    detail: str = ""
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    )


class CampaignBrief(BaseModel):
    """Structured campaign strategy synthesized from live intelligence."""

    executive_summary: str
    market_opportunities: list[str] = Field(default_factory=list)
    competitor_gaps: list[str] = Field(default_factory=list)
    positioning_statement: str
    target_personas: list[str] = Field(default_factory=list)
    social_posts: list[str] = Field(default_factory=list)
    ad_angles: list[str] = Field(default_factory=list)
    seven_day_plan: list[str] = Field(default_factory=list)
    image_prompt: str


class ArenaComparison(BaseModel):
    """Side-by-side output comparison across two distinct inference subnets."""

    task_label: str
    primary_subnet: str
    primary_netuid: int
    primary_model: str
    primary_latency_ms: float
    primary_status: str
    primary_output: str
    secondary_subnet: str
    secondary_netuid: int
    secondary_model: str
    secondary_latency_ms: float
    secondary_status: str
    secondary_output: str


class VisualAsset(BaseModel):
    """Generated campaign visual metadata and payload."""

    prompt: str
    image_url: str = ""
    image_b64: str = ""
    status: Literal["live", "simulated", "skipped", "error"]
    note: str = ""


class SubMeshRunResult(BaseModel):
    """Complete output of a single SubMesh multi-subnet workflow run."""

    request: CampaignRequest
    signals: list[SearchSignal] = Field(default_factory=list)
    brief: CampaignBrief
    arena: ArenaComparison | None = None
    visual: VisualAsset | None = None
    telemetry: list[SubnetTelemetry] = Field(default_factory=list)
    total_latency_ms: float = 0.0
    distinct_live_netuids: list[int] = Field(default_factory=list)
