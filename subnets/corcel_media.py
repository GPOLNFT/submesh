"""Corcel (Bittensor generative media gateway) connector for campaign visual generation."""

from __future__ import annotations

import time
from typing import Literal
import httpx

from config import SUBNET_REGISTRY
from pipeline.schemas import SubnetTelemetry, VisualAsset


def generate_campaign_visual(
    prompt: str,
    api_key: str,
    *,
    execution_mode: Literal["live", "demo"] = "live",
    model: str | None = None,
    timeout_seconds: float = 45.0,
    transport: httpx.BaseTransport | None = None,
) -> tuple[VisualAsset, SubnetTelemetry]:
    """Generate a campaign hero visual via Corcel. Never claims live on error."""
    spec = SUBNET_REGISTRY["corcel"]
    chosen_model = (model or spec.default_model).strip()

    if execution_mode == "demo":
        return (
            VisualAsset(
                prompt=prompt,
                status="simulated",
                note="Demo Simulation Mode — visual generation preview skipped.",
            ),
            SubnetTelemetry(
                step_name="3. Generative Visual Asset",
                subnet_name=spec.name,
                netuid=spec.netuid,
                model_or_endpoint=chosen_model,
                latency_ms=15.0,
                status="simulated",
                routing_path="primary",
                cost_usd=0.0,
                detail="Demo Simulation Mode selected explicitly.",
            ),
        )

    if not api_key:
        return (
            VisualAsset(
                prompt=prompt,
                status="error",
                note="CORCEL_API_KEY missing in Live Mode.",
            ),
            SubnetTelemetry(
                step_name="3. Generative Visual Asset",
                subnet_name=spec.name,
                netuid=spec.netuid,
                model_or_endpoint=chosen_model,
                latency_ms=0.0,
                status="error",
                routing_path="primary",
                detail="CORCEL_API_KEY missing in Live Mode.",
            ),
        )

    url = f"{spec.base_url.rstrip('/')}/images/generations"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": chosen_model,
        "prompt": prompt[:900],
        "n": 1,
        "size": "1024x1024",
    }

    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
            resp = client.post(url, headers=headers, json=payload)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)

        if resp.status_code >= 400:
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:220]}")

        data = resp.json()
        item = data["data"][0]
        image_url = str(item.get("url") or "")
        image_b64 = str(item.get("b64_json") or "")
        if not image_url and not image_b64:
            raise RuntimeError("Corcel response contained neither url nor b64_json.")

        return (
            VisualAsset(
                prompt=prompt,
                image_url=image_url,
                image_b64=image_b64,
                status="live",
                note=f"Generated live via {spec.name} ({chosen_model}).",
            ),
            SubnetTelemetry(
                step_name="3. Generative Visual Asset",
                subnet_name=spec.name,
                netuid=spec.netuid,
                model_or_endpoint=chosen_model,
                latency_ms=elapsed_ms,
                status="live",
                routing_path="primary",
                detail="Generated 1024x1024 campaign hero visual.",
            ),
        )
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return (
            VisualAsset(
                prompt=prompt,
                status="error",
                note=f"Corcel image call failed: {exc}",
            ),
            SubnetTelemetry(
                step_name="3. Generative Visual Asset",
                subnet_name=spec.name,
                netuid=spec.netuid,
                model_or_endpoint=chosen_model,
                latency_ms=elapsed_ms,
                status="error",
                routing_path="primary",
                detail=str(exc)[:220],
            ),
        )
