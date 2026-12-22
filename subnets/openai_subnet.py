"""Shared OpenAI-compatible client for Bittensor inference subnets (SN4, SN118, SN64, SN19)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Literal
import httpx

from config import SubnetSpec


class SubnetCallError(RuntimeError):
    """Raised when a live subnet HTTP invocation fails or returns an invalid payload."""


@dataclass(frozen=True)
class OpenAICallResult:
    """Normalized output from an OpenAI-compatible Bittensor inference endpoint."""

    text: str
    latency_ms: float
    model: str
    tokens_used: int | None = None
    cost_usd: float | None = None
    cost_status: Literal["actual", "estimated", "unknown"] = "unknown"


# Cached per-1M token USD pricing from public /v1/models catalogs (e.g., Chutes SN64)
_MODEL_PRICING_CACHE: dict[str, tuple[float, float]] = {}


def _lookup_chutes_pricing(model_id: str, transport: httpx.BaseTransport | None = None) -> tuple[float, float] | None:
    """Fetch per-1M prompt/completion USD rates from Chutes /v1/models if not cached."""
    if model_id in _MODEL_PRICING_CACHE:
        return _MODEL_PRICING_CACHE[model_id]
    try:
        with httpx.Client(timeout=5.0, transport=transport) as client:
            resp = client.get("https://llm.chutes.ai/v1/models")
        if resp.status_code == 200:
            for item in resp.json().get("data", []):
                if not isinstance(item, dict) or not item.get("id"):
                    continue
                pricing = item.get("pricing")
                if isinstance(pricing, dict) and "prompt" in pricing and "completion" in pricing:
                    _MODEL_PRICING_CACHE[item["id"]] = (
                        float(pricing["prompt"]),
                        float(pricing["completion"]),
                    )
    except Exception:
        return None
    return _MODEL_PRICING_CACHE.get(model_id)


def _estimate_cost_from_usage(
    spec: SubnetSpec,
    model_id: str,
    usage: dict,
    *,
    pricing_rates: tuple[float, float] | None = None,
) -> tuple[float | None, Literal["actual", "estimated", "unknown"]]:
    """Compute actual cost if returned by API, else estimate from token rates when available."""
    raw_cost = usage.get("cost")
    if isinstance(raw_cost, (int, float)):
        return round(float(raw_cost), 6), "actual"

    prompt_tok = usage.get("prompt_tokens")
    comp_tok = usage.get("completion_tokens")
    if not isinstance(prompt_tok, int) or not isinstance(comp_tok, int):
        return None, "unknown"

    rates = pricing_rates
    if rates is None and spec.key == "chutes":
        rates = _lookup_chutes_pricing(model_id)

    if rates is not None:
        in_rate, out_rate = rates
        est = (prompt_tok * in_rate + comp_tok * out_rate) / 1_000_000.0
        return round(est, 6), "estimated"

    return None, "unknown"


def call_openai_compatible_subnet(
    spec: SubnetSpec,
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    *,
    model: str | None = None,
    timeout_seconds: float = 35.0,
    temperature: float = 0.4,
    max_tokens: int = 1600,
    transport: httpx.BaseTransport | None = None,
    pricing_rates: tuple[float, float] | None = None,
) -> OpenAICallResult:
    """Call an OpenAI-compatible Bittensor subnet with HTTP validation and cost extraction."""
    if not api_key:
        raise SubnetCallError(f"Missing API key ({spec.env_key}) for {spec.name} (SN{spec.netuid}).")

    chosen_model = (model or spec.default_model).strip()
    url = f"{spec.base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": chosen_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }

    max_attempts = 3
    timeout_retries = 0
    for attempt in range(max_attempts):
        started = time.perf_counter()
        attempt_timeout = timeout_seconds if attempt == 0 else min(timeout_seconds, 20.0)
        try:
            with httpx.Client(timeout=attempt_timeout, transport=transport) as client:
                resp = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            elapsed = (time.perf_counter() - started) * 1000.0
            if timeout_retries < 1 and attempt < max_attempts - 1:
                timeout_retries += 1
                if transport is None:
                    time.sleep(0.6)
                continue
            raise SubnetCallError(
                f"{spec.name} (SN{spec.netuid}) timed out after {elapsed:.0f} ms."
            ) from exc
        except httpx.HTTPError as exc:
            raise SubnetCallError(f"{spec.name} (SN{spec.netuid}) network error: {exc}") from exc

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        if resp.status_code == 401:
            raise SubnetCallError(f"{spec.name} (SN{spec.netuid}) authentication failed (HTTP 401).")
        if resp.status_code == 429:
            raise SubnetCallError(f"{spec.name} (SN{spec.netuid}) rate-limited (HTTP 429).")
        if resp.status_code >= 500 and attempt < max_attempts - 1:
            if transport is None:
                time.sleep(0.6)
            continue
        if resp.status_code >= 400:
            snippet = resp.text[:240].replace("\n", " ")
            raise SubnetCallError(f"{spec.name} (SN{spec.netuid}) HTTP {resp.status_code}: {snippet}")

        try:
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            if attempt < max_attempts - 1:
                if transport is None:
                    time.sleep(0.6)
                continue
            raise SubnetCallError(
                f"{spec.name} (SN{spec.netuid}) returned invalid JSON structure."
            ) from exc

        if not content or not isinstance(content, str):
            if attempt < max_attempts - 1:
                if transport is None:
                    time.sleep(0.6)
                continue
            raise SubnetCallError(f"{spec.name} (SN{spec.netuid}) returned empty completion text.")
        break

    usage = data.get("usage") if isinstance(data, dict) else None
    tokens_used = None
    cost_usd = None
    cost_status: Literal["actual", "estimated", "unknown"] = "unknown"
    if isinstance(usage, dict):
        if isinstance(usage.get("total_tokens"), int):
            tokens_used = usage["total_tokens"]
        cost_usd, cost_status = _estimate_cost_from_usage(
            spec,
            chosen_model,
            usage,
            pricing_rates=pricing_rates,
        )

    return OpenAICallResult(
        text=content.strip(),
        latency_ms=elapsed_ms,
        model=chosen_model,
        tokens_used=tokens_used,
        cost_usd=cost_usd,
        cost_status=cost_status,
    )
