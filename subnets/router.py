"""Cross-subnet inference router supporting strict Live/Demo modes, failover, and Arena."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Literal

from config import SUBNET_REGISTRY, SubnetSpec, get_api_key
from pipeline.schemas import ArenaComparison, SubnetTelemetry
from subnets.openai_subnet import OpenAICallResult, SubnetCallError, call_openai_compatible_subnet

InferenceCaller = Callable[[SubnetSpec, str, str, str, float], OpenAICallResult]


class RouterExecutionError(RuntimeError):
    """Raised when both primary and fallback subnets fail in Live Mode."""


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
    """Routes LLM tasks across distinct Bittensor inference subnets (SN64 <-> SN19)."""

    def __init__(
        self,
        runtime_keys: dict[str, str] | None = None,
        caller: InferenceCaller | None = None,
    ) -> None:
        self.runtime_keys = runtime_keys or {}
        self._caller = caller or _default_caller

    def _pair_for_primary(self, primary_key: str) -> tuple[SubnetSpec, SubnetSpec]:
        fallback_order = ("sybil", "heyditto", "chutes", "nineteen")
        # Pick first other subnet that has a configured key; otherwise default fallback partner
        for cand in fallback_order:
            if cand != primary_key and get_api_key(SUBNET_REGISTRY[cand].env_key, self.runtime_keys):
                return SUBNET_REGISTRY[primary_key], SUBNET_REGISTRY[cand]
        default_secondary = "heyditto" if primary_key == "sybil" else "nineteen" if primary_key == "chutes" else "sybil"
        return SUBNET_REGISTRY[primary_key], SUBNET_REGISTRY[default_secondary]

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
        """Invoke primary subnet; auto-failover to secondary on failure. Raises if both fail in live mode."""
        primary_spec, secondary_spec = self._pair_for_primary(primary_key)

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
        primary_api_key = get_api_key(primary_spec.env_key, self.runtime_keys)
        secondary_api_key = get_api_key(secondary_spec.env_key, self.runtime_keys)
        errors: list[str] = []

        if primary_api_key:
            try:
                res = self._caller(
                    primary_spec, primary_api_key, system_prompt, user_prompt, timeout_seconds
                )
                telemetry.append(
                    SubnetTelemetry(
                        step_name=step_name,
                        subnet_name=primary_spec.name,
                        netuid=primary_spec.netuid,
                        model_or_endpoint=res.model,
                        latency_ms=res.latency_ms,
                        status="live",
                        routing_path="primary",
                        cost_usd=res.cost_usd,
                        cost_status="actual" if res.cost_usd is not None else "unknown",
                        tokens_used=res.tokens_used,
                        detail="Completed on primary subnet.",
                    )
                )
                return res.text, telemetry
            except SubnetCallError as exc:
                errors.append(str(exc))
                telemetry.append(
                    SubnetTelemetry(
                        step_name=step_name,
                        subnet_name=primary_spec.name,
                        netuid=primary_spec.netuid,
                        model_or_endpoint=primary_spec.default_model,
                        latency_ms=0.0,
                        status="error",
                        routing_path="primary",
                        detail=f"Primary failed — triggering failover: {exc}",
                    )
                )
        else:
            errors.append(f"{primary_spec.env_key} missing")

        if secondary_api_key:
            try:
                res = self._caller(
                    secondary_spec, secondary_api_key, system_prompt, user_prompt, timeout_seconds
                )
                reason = (
                    f"Automatic failover from SN{primary_spec.netuid}."
                    if primary_api_key
                    else f"Primary SN{primary_spec.netuid} key missing — routed to SN{secondary_spec.netuid}."
                )
                telemetry.append(
                    SubnetTelemetry(
                        step_name=step_name,
                        subnet_name=secondary_spec.name,
                        netuid=secondary_spec.netuid,
                        model_or_endpoint=res.model,
                        latency_ms=res.latency_ms,
                        status="fallback_live",
                        routing_path="fallback",
                        cost_usd=res.cost_usd,
                        cost_status="actual" if res.cost_usd is not None else "unknown",
                        tokens_used=res.tokens_used,
                        detail=reason,
                    )
                )
                return res.text, telemetry
            except SubnetCallError as exc:
                errors.append(str(exc))
                telemetry.append(
                    SubnetTelemetry(
                        step_name=step_name,
                        subnet_name=secondary_spec.name,
                        netuid=secondary_spec.netuid,
                        model_or_endpoint=secondary_spec.default_model,
                        latency_ms=0.0,
                        status="error",
                        routing_path="fallback",
                        detail=f"Fallback subnet also failed: {exc}",
                    )
                )
        else:
            errors.append(f"{secondary_spec.env_key} missing")

        raise RouterExecutionError(
            f"All inference subnets failed in Live Mode ({'; '.join(errors)}).",
        )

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
        """Execute the same prompt in parallel across SN64 and SN19 for side-by-side evaluation."""
        spec_a, spec_b = self._pair_for_primary(primary_key)

        def _exec_one(spec: SubnetSpec, sim_text: str) -> tuple[str, float, str, str, str, int | None, float | None]:
            if execution_mode == "demo":
                return sim_text, 28.0, spec.default_model, "simulated", "Demo Simulation Mode.", None, 0.0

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
                )
            try:
                res = self._caller(spec, key, system_prompt, user_prompt, timeout_seconds)
                return res.text, res.latency_ms, res.model, "live", "Parallel arena response.", res.tokens_used, res.cost_usd
            except Exception as exc:
                return (
                    f"[ERROR] SN{spec.netuid} failed: {exc}",
                    0.0,
                    spec.default_model,
                    "error",
                    str(exc),
                    None,
                    None,
                )

        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_a = pool.submit(_exec_one, spec_a, simulated_a)
            fut_b = pool.submit(_exec_one, spec_b, simulated_b)
            out_a, lat_a, mod_a, stat_a, det_a, tok_a, cost_a = fut_a.result()
            out_b, lat_b, mod_b, stat_b, det_b, tok_b, cost_b = fut_b.result()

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
                cost_status="actual" if cost_a is not None else "unknown",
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
                cost_status="actual" if cost_b is not None else "unknown",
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
