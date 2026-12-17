"""Cross-subnet inference router supporting multi-hop failover and Arena comparison."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Literal

from config import INFERENCE_SUBNET_KEYS, SUBNET_REGISTRY, SubnetSpec, configured_inference_keys, get_api_key
from pipeline.schemas import ArenaComparison, SubnetTelemetry
from subnets.openai_subnet import OpenAICallResult, SubnetCallError, call_openai_compatible_subnet

InferenceCaller = Callable[[SubnetSpec, str, str, str, float], OpenAICallResult]


class RouterExecutionError(RuntimeError):
    """Raised when all available inference subnets fail in Live Mode."""


def _default_caller(
    spec: SubnetSpec,
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    timeout_seconds: float,
) -> OpenAICallResult:
    return call_openai_compatible_subnet(
        spec,
        api_key,
        system_prompt,
        user_prompt,
        timeout_seconds=timeout_seconds,
    )


class MultiSubnetRouter:
    """Routes LLM tasks across distinct Bittensor inference subnets (SN4, SN118, SN64, SN19)."""

    def __init__(
        self,
        runtime_keys: dict[str, str] | None = None,
        caller: InferenceCaller | None = None,
    ) -> None:
        self.runtime_keys = runtime_keys or {}
        self._caller = caller or _default_caller

    def _ordered_chain(self, primary_key: str) -> list[SubnetSpec]:
        """Build ordered list of specs: primary first, then configured fallbacks."""
        chain_keys = [primary_key]
        for k in INFERENCE_SUBNET_KEYS:
            if k != primary_key and get_api_key(SUBNET_REGISTRY[k].env_key, self.runtime_keys):
                chain_keys.append(k)
        if len(chain_keys) == 1:
            default_second = "heyditto" if primary_key == "sybil" else "nineteen" if primary_key == "chutes" else "sybil"
            chain_keys.append(default_second)
        return [SUBNET_REGISTRY[k] for k in chain_keys]

    def _pair_for_primary(self, primary_key: str) -> tuple[SubnetSpec, SubnetSpec]:
        chain = self._ordered_chain(primary_key)
        return chain[0], chain[1]

    def run_with_fallback(
        self,
        step_name: str,
        primary_key: str,
        system_prompt: str,
        user_prompt: str,
        simulated_builder: Callable[[], str],
        *,
        execution_mode: Literal["live", "demo"] = "live",
        timeout_seconds: float = 35.0,
    ) -> tuple[str, list[SubnetTelemetry]]:
        """Invoke primary subnet; cascade across configured backup subnets on error/timeout."""
        chain = self._ordered_chain(primary_key)
        primary_spec = chain[0]

        if execution_mode == "demo":
            return simulated_builder(), [
                SubnetTelemetry(
                    step_name=step_name,
                    subnet_name=primary_spec.name,
                    netuid=primary_spec.netuid,
                    model_or_endpoint=primary_spec.default_model,
                    latency_ms=35.0,
                    status="simulated",
                    routing_path="primary",
                    cost_usd=0.0,
                    cost_status="actual",
                    detail="Demo Simulation Mode selected explicitly by user.",
                )
            ]

        telemetry: list[SubnetTelemetry] = []
        errors: list[str] = []

        for idx, spec in enumerate(chain):
            is_primary = idx == 0
            api_key = get_api_key(spec.env_key, self.runtime_keys)
            if not api_key:
                errors.append(f"{spec.env_key} missing")
                continue

            try:
                res = self._caller(spec, api_key, system_prompt, user_prompt, timeout_seconds)
                if is_primary:
                    detail = "Completed on primary subnet."
                    status: Literal["live", "fallback_live"] = "live"
                    path: Literal["primary", "fallback"] = "primary"
                else:
                    prior_key_set = bool(get_api_key(primary_spec.env_key, self.runtime_keys))
                    detail = (
                        f"Automatic failover from SN{primary_spec.netuid}."
                        if prior_key_set
                        else f"Primary SN{primary_spec.netuid} key missing; routed to SN{spec.netuid}."
                    )
                    status = "fallback_live"
                    path = "fallback"

                telemetry.append(
                    SubnetTelemetry(
                        step_name=step_name,
                        subnet_name=spec.name,
                        netuid=spec.netuid,
                        model_or_endpoint=res.model,
                        latency_ms=res.latency_ms,
                        status=status,
                        routing_path=path,
                        cost_usd=res.cost_usd,
                        cost_status=res.cost_status,
                        tokens_used=res.tokens_used,
                        detail=detail,
                    )
                )
                return res.text, telemetry
            except SubnetCallError as exc:
                errors.append(str(exc))
                telemetry.append(
                    SubnetTelemetry(
                        step_name=step_name,
                        subnet_name=spec.name,
                        netuid=spec.netuid,
                        model_or_endpoint=spec.default_model,
                        latency_ms=0.0,
                        status="error",
                        routing_path="primary" if is_primary else "fallback",
                        detail=f"{'Primary' if is_primary else 'Fallback'} failed: {exc}",
                    )
                )

        raise RouterExecutionError(
            f"All inference subnets failed in Live Mode ({'; '.join(errors)}).",
        )

    def can_run_live_arena(self) -> bool:
        """Arena requires at least 2 configured inference subnet keys in Live Mode."""
        return len(configured_inference_keys(self.runtime_keys)) >= 2

    def run_arena(
        self,
        task_label: str,
        primary_key: str,
        system_prompt: str,
        user_prompt: str,
        simulated_a: str,
        simulated_b: str,
        *,
        execution_mode: Literal["live", "demo"] = "live",
        timeout_seconds: float = 35.0,
    ) -> tuple[ArenaComparison, list[SubnetTelemetry]]:
        """Execute the same prompt in parallel across two distinct subnets."""
        spec_a, spec_b = self._pair_for_primary(primary_key)

        def _exec_one(spec: SubnetSpec, sim_text: str) -> tuple[str, float, str, str, str, int | None, float | None, Literal["actual", "estimated", "unknown"]]:
            if execution_mode == "demo":
                return sim_text, 28.0, spec.default_model, "simulated", "Demo Simulation Mode.", None, 0.0, "actual"

            key = get_api_key(spec.env_key, self.runtime_keys)
            if not key:
                return (
                    f"[ERROR] {spec.env_key} not configured for SN{spec.netuid}.",
                    0.0,
                    spec.default_model,
                    "error",
                    f"{spec.env_key} missing in Live Mode.",
                    None,
                    None,
                    "unknown",
                )
            try:
                res = self._caller(spec, key, system_prompt, user_prompt, timeout_seconds)
                return res.text, res.latency_ms, res.model, "live", "Parallel arena response.", res.tokens_used, res.cost_usd, res.cost_status
            except Exception as exc:
                return (
                    f"[ERROR] SN{spec.netuid} failed: {exc}",
                    0.0,
                    spec.default_model,
                    "error",
                    str(exc),
                    None,
                    None,
                    "unknown",
                )

        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_a = pool.submit(_exec_one, spec_a, simulated_a)
            fut_b = pool.submit(_exec_one, spec_b, simulated_b)
            out_a, lat_a, mod_a, stat_a, det_a, tok_a, cost_a, cstat_a = fut_a.result()
            out_b, lat_b, mod_b, stat_b, det_b, tok_b, cost_b, cstat_b = fut_b.result()

        telemetry = [
            SubnetTelemetry(
                step_name="2B. Subnet Arena (A)",
                subnet_name=spec_a.name,
                netuid=spec_a.netuid,
                model_or_endpoint=mod_a,
                latency_ms=lat_a,
                status=stat_a,  # type: ignore[arg-type]
                routing_path="arena",
                cost_usd=cost_a,
                cost_status=cstat_a,
                tokens_used=tok_a,
                detail=det_a,
            ),
            SubnetTelemetry(
                step_name="2B. Subnet Arena (B)",
                subnet_name=spec_b.name,
                netuid=spec_b.netuid,
                model_or_endpoint=mod_b,
                latency_ms=lat_b,
                status=stat_b,  # type: ignore[arg-type]
                routing_path="arena",
                cost_usd=cost_b,
                cost_status=cstat_b,
                tokens_used=tok_b,
                detail=det_b,
            ),
        ]

        comparison = ArenaComparison(
            task_label=task_label,
            primary_subnet=spec_a.name,
            primary_netuid=spec_a.netuid,
            primary_model=mod_a,
            primary_latency_ms=lat_a,
            primary_status=stat_a,
            primary_output=out_a,
            secondary_subnet=spec_b.name,
            secondary_netuid=spec_b.netuid,
            secondary_model=mod_b,
            secondary_latency_ms=lat_b,
            secondary_status=stat_b,
            secondary_output=out_b,
        )
        return comparison, telemetry
