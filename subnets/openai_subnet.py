"""Shared OpenAI-compatible client for Bittensor inference subnets (SN64 Chutes, SN19 Nineteen)."""

from __future__ import annotations

import time
from dataclasses import dataclass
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
) -> OpenAICallResult:
    """Call an OpenAI-compatible Bittensor subnet with explicit HTTP/schema validation."""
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

    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
            resp = client.post(url, headers=headers, json=payload)
    except httpx.TimeoutException as exc:
        elapsed = (time.perf_counter() - started) * 1000.0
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
    if resp.status_code >= 400:
        snippet = resp.text[:240].replace("\n", " ")
        raise SubnetCallError(f"{spec.name} (SN{spec.netuid}) HTTP {resp.status_code}: {snippet}")

    try:
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise SubnetCallError(
            f"{spec.name} (SN{spec.netuid}) returned invalid JSON structure."
        ) from exc

    if not content or not isinstance(content, str):
        raise SubnetCallError(f"{spec.name} (SN{spec.netuid}) returned empty completion text.")

    usage = data.get("usage") if isinstance(data, dict) else None
    tokens_used = None
    cost_usd = None
    if isinstance(usage, dict):
        if isinstance(usage.get("total_tokens"), int):
            tokens_used = usage["total_tokens"]
        if isinstance(usage.get("cost"), (int, float)):
            cost_usd = round(float(usage["cost"]), 6)

    return OpenAICallResult(
        text=content.strip(),
        latency_ms=elapsed_ms,
        model=chosen_model,
        tokens_used=tokens_used,
        cost_usd=cost_usd,
    )
