"""Cross-subnet inference router supporting automatic failover and parallel Subnet Arena."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from config import SUBNET_REGISTRY, SubnetSpec, get_api_key
from pipeline.schemas import ArenaComparison, SubnetTelemetry
from subnets.openai_subnet import SubnetCallError, call_openai_compatible_subnet

InferenceCaller = Callable[[SubnetSpec, str, str, str, float], tuple[str, float, str]]


def _default_caller(
    spec: SubnetSpec,
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    timeout_seconds: float,
) -> tuple[str, float, str]:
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
        secondary_key = "nineteen" if primary_key == "chutes" else "chutes"
        return SUBNET_REGISTRY[primary_key], SUBNET_REGISTRY[secondary_key]

    def run_with_fallback(
        self,
        step_name: str,
        primary_key: str,
        system_prompt: str,
        user_prompt: str,
        simulated_builder: Callable[[], str],
        *,
        timeout_seconds: float = 35.0,
    ) -> tuple[str, list[SubnetTelemetry]]:
        """Invoke primary inference subnet; automatically fail over to secondary subnet on error/timeout."""
        primary_spec, secondary_spec = self._pair_for_primary(primary_key)
        telemetry: list[SubnetTelemetry] = []

        primary_api_key = get_api_key(primary_spec.env_key, self.runtime_keys)
        secondary_api_key = get_api_key(secondary_spec.env_key, self.runtime_keys)

        if primary_api_key:
            try:
                text, elapsed_ms, model = self._caller(
                    primary_spec, primary_api_key, system_prompt, user_prompt, timeout_seconds
                )
                telemetry.append(
                    SubnetTelemetry(
                        step_name=step_name,
                        subnet_name=primary_spec.name,
                        netuid=primary_spec.netuid,
                        model_or_endpoint=model,
                        latency_ms=elapsed_ms,
                        status="live",
                        routing_path="primary",
                        detail="Completed on primary subnet.",
                    )
                )
                return text, telemetry
            except SubnetCallError as exc:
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

        if secondary_api_key:
            try:
                text, elapsed_ms, model = self._caller(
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
                        model_or_endpoint=model,
                        latency_ms=elapsed_ms,
                        status="fallback_live",
                        routing_path="fallback",
                        detail=reason,
                    )
                )
                return text, telemetry
            except SubnetCallError as exc:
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

        # Neither live key succeeded -> clearly labeled Demo Simulation Mode
        telemetry.append(
            SubnetTelemetry(
                step_name=step_name,
                subnet_name=primary_spec.name,
                netuid=primary_spec.netuid,
                model_or_endpoint=primary_spec.default_model,
                latency_ms=35.0,
                status="simulated",
                routing_path="primary",
                detail="No live inference API key succeeded — generated Demo Simulation output.",
            )
        )
        return simulated_builder(), telemetry

    def run_arena(
        self,
        task_label: str,
        primary_key: str,
        system_prompt: str,
        user_prompt: str,
        simulated_a: str,
        simulated_b: str,
        *,
        timeout_seconds: float = 35.0,
    ) -> tuple[ArenaComparison, list[SubnetTelemetry]]:
        """Execute the same prompt in parallel across SN64 and SN19 for side-by-side comparison."""
        spec_a, spec_b = self._pair_for_primary(primary_key)

        def _exec_one(spec: SubnetSpec, sim_text: str) -> tuple[str, float, str, str, str]:
            key = get_api_key(spec.env_key, self.runtime_keys)
            if not key:
                return sim_text, 28.0, spec.default_model, "simulated", f"{spec.env_key} not set."
            try:
                text, elapsed_ms, model = self._caller(spec, key, system_prompt, user_prompt, timeout_seconds)
                return text, elapsed_ms, model, "live", "Parallel arena response."
            except SubnetCallError as exc:
                return sim_text, 0.0, spec.default_model, "error", str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_a = pool.submit(_exec_one, spec_a, simulated_a)
            fut_b = pool.submit(_exec_one, spec_b, simulated_b)
            out_a, lat_a, mod_a, stat_a, det_a = fut_a.result()
            out_b, lat_b, mod_b, stat_b, det_b = fut_b.result()

        telemetry = [
            SubnetTelemetry(
                step_name="2B. Subnet Arena (A)",
                subnet_name=spec_a.name,
                netuid=spec_a.netuid,
                model_or_endpoint=mod_a,
                latency_ms=lat_a,
                status=stat_a,  # type: ignore[arg-type]
                routing_path="arena",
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
