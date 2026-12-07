"""Shared OpenAI-compatible client for Bittensor inference subnets (SN64 Chutes, SN19 Nineteen)."""

from __future__ import annotations

import time
import httpx

from config import SubnetSpec


class SubnetCallError(RuntimeError):
    """Raised when a live subnet HTTP invocation fails or returns an invalid payload."""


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
) -> tuple[str, float, str]:
    """Call an OpenAI-compatible Bittensor subnet and return (text, latency_ms, model_used)."""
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
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(url, headers=headers, json=payload)
    except httpx.TimeoutException as exc:
        elapsed = (time.perf_counter() - started) * 1000.0
        raise SubnetCallError(
            f"{spec.name} (SN{spec.netuid}) timed out after {elapsed:.0f} ms."
        ) from exc
    except httpx.HTTPError as exc:
        raise SubnetCallError(f"{spec.name} (SN{spec.netuid}) network error: {exc}") from exc

    elapsed_ms = (time.perf_counter() - started) * 1000.0
    if resp.status_code >= 400:
        snippet = resp.text[:280].replace("\n", " ")
        raise SubnetCallError(
            f"{spec.name} (SN{spec.netuid}) HTTP {resp.status_code}: {snippet}"
        )

    data = resp.json()
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise SubnetCallError(
            f"{spec.name} (SN{spec.netuid}) returned unexpected JSON structure."
        ) from exc

    if not content or not isinstance(content, str):
        raise SubnetCallError(f"{spec.name} (SN{spec.netuid}) returned empty completion text.")

    return content.strip(), round(elapsed_ms, 1), chosen_model
