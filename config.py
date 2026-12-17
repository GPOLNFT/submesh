"""Centralized configuration and Bittensor subnet registry for SubMesh."""

from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class SubnetSpec:
    """Metadata describing an integrated Bittensor subnet endpoint."""

    key: str
    name: str
    netuid: int
    role: str
    base_url: str
    default_model: str
    env_key: str
    docs_url: str


SUBNET_REGISTRY: dict[str, SubnetSpec] = {
    "desearch": SubnetSpec(
        key="desearch",
        name="DeSearch / Datura",
        netuid=22,
        role="Live Web, X & Reddit Intelligence",
        base_url="https://api.desearch.ai",
        default_model="ai_search (web+twitter+reddit)",
        env_key="DESEARCH_API_KEY",
        docs_url="https://www.desearch.ai/docs",
    ),
    "sybil": SubnetSpec(
        key="sybil",
        name="Sybil Hub (Targon)",
        netuid=4,
        role="Confidential Decentralized LLM Inference",
        base_url="https://api.hub.sybil.com/v1",
        default_model=os.getenv("SYBIL_MODEL", "deepseek-ai/DeepSeek-V4.1-Flash-1017"),
        env_key="SYBIL_API_KEY",
        docs_url="https://sybil.com",
    ),
    "heyditto": SubnetSpec(
        key="heyditto",
        name="HeyDitto",
        netuid=118,
        role="LLM Inference, Arena & Visuals",
        base_url="https://router.heyditto.ai/v1",
        default_model=os.getenv("HEYDITTO_MODEL", "deepseek/deepseek-v4.1-flash-1214"),
        env_key="HEYDITTO_API_KEY",
        docs_url="https://heyditto.ai",
    ),
    "chutes": SubnetSpec(
        key="chutes",
        name="Chutes",
        netuid=64,
        role="Serverless Open-Weight LLM Inference",
        base_url="https://llm.chutes.ai/v1",
        default_model=os.getenv("CHUTES_MODEL", "Qwen/Qwen3.8-27B-TEE"),
        env_key="CHUTES_API_KEY",
        docs_url="https://chutes.ai",
    ),
    "nineteen": SubnetSpec(
        key="nineteen",
        name="Nineteen.ai",
        netuid=19,
        role="High-Speed Inference & Failover",
        base_url="https://api.nineteen.ai/v1",
        default_model=os.getenv("NINETEEN_MODEL", "unsloth/Llama-3.2-3B-Instruct"),
        env_key="NINETEEN_API_KEY",
        docs_url="https://nineteen.ai",
    ),
}

# Legacy fallback spec retained only for explicit CORCEL_API_KEY backward compatibility
LEGACY_CORCEL_SPEC = SubnetSpec(
    key="corcel",
    name="Corcel (Legacy)",
    netuid=18,
    role="Generative Visual Assets (Legacy)",
    base_url="https://api.corcel.io/v1",
    default_model=os.getenv("CORCEL_IMAGE_MODEL", "flux-1-schnell"),
    env_key="CORCEL_API_KEY",
    docs_url="https://corcel.io",
)

INFERENCE_SUBNET_KEYS = ("sybil", "heyditto", "chutes", "nineteen")
TAOSTATS_BASE_URL = "https://api.taostats.io/v1"
DEFAULT_TIMEOUT_SECONDS = 35.0


def get_api_key(env_key: str, runtime_overrides: dict[str, str] | None = None) -> str:
    """Resolve an API key from runtime UI overrides, env vars, or Streamlit Cloud secrets."""
    if runtime_overrides and runtime_overrides.get(env_key):
        return runtime_overrides[env_key].strip()
    env_val = os.getenv(env_key, "").strip()
    if env_val:
        return env_val
    try:
        import streamlit as st

        if env_key in st.secrets:
            return str(st.secrets[env_key]).strip()
    except Exception:
        pass
    return ""


def configured_inference_keys(runtime_overrides: dict[str, str] | None = None) -> list[str]:
    """Return ordered list of inference subnet keys that have a non-empty API key."""
    return [k for k in INFERENCE_SUBNET_KEYS if get_api_key(SUBNET_REGISTRY[k].env_key, runtime_overrides)]
