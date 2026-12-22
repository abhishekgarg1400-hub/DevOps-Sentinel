"""Deterministic local rule-based fallback analyzer (requires no paid AI API)."""

from __future__ import annotations

from app.ai.base import AIProvider, AnalysisContext, AnalysisResult


class LocalRuleBasedProvider(AIProvider):
    """Generates structured, honest troubleshooting guidance using deterministic rules."""

    async def analyze(self, context: AnalysisContext) -> AnalysisResult:
        rule = (context.detection_rule or "").lower()
        title_lower = (context.title or "").lower()
        target = context.application_name or "the monitoring host"

        if "cpu" in rule or "cpu" in title_lower:
            cpu_str = f"{context.cpu_percent:.1f}%" if context.cpu_percent is not None else "elevated levels"
            summary = f"Rule-based analysis: Host CPU utilization is elevated at {cpu_str} on {target}."
            root_cause = (
                "Unverified possibilities include a CPU-intensive background job, runaway process, "
                "traffic surge, or inefficient request loop. Confirm via live process inspection."
            )
            impact = "Sustained high CPU can increase request latency, queue requests, and cause health-check timeouts."
            steps = (
                "1. Inspect top CPU-consuming processes on the host.\n"
                "2. Check recent deployments or scheduled batch jobs.\n"
                "3. Correlate with application response times and incoming request rates.\n"
                "4. Verify whether memory pressure is triggering excessive GC or swapping."
            )
            preventive = (
                "- Configure CPU resource limits and autoscaling alerts.\n"
                "- Profile hot code paths and offload heavy tasks to async queues.\n"
                "- Schedule heavy maintenance jobs during low-traffic windows."
            )
        elif "memory" in rule or "memory" in title_lower:
            mem_str = f"{context.memory_percent:.1f}%" if context.memory_percent is not None else "elevated levels"
            summary = f"Rule-based analysis: Host memory usage is elevated at {mem_str} on {target}."
            root_cause = (
                "Unverified possibilities include a memory leak, unbounded in-memory cache, "
                "oversized request payloads, or too many concurrent workers."
            )
            impact = "Memory exhaustion may lead to OS swapping, degraded throughput, or out-of-memory (OOM) kills."
            steps = (
                "1. Identify top memory-consuming processes.\n"
                "2. Review recent code changes touching caches, buffers, or database result sets.\n"
                "3. Inspect container/process memory limits and restart history.\n"
                "4. Check system logs for OOM killer events."
            )
            preventive = (
                "- Enforce cache TTL/max-size bounds and stream large payloads.\n"
                "- Track memory growth trends over 7-30 days to catch leaks early.\n"
                "- Set soft warning thresholds before critical saturation."
            )
        elif "disk" in rule or "disk" in title_lower:
            disk_str = f"{context.disk_percent:.1f}%" if context.disk_percent is not None else "elevated levels"
            summary = f"Rule-based analysis: Disk utilization is critically high at {disk_str} on {target}."
            root_cause = (
                "Unverified possibilities include unrotated application logs, accumulated database WAL/snapshots, "
                "stale container images, or temporary upload files."
            )
            impact = "Running out of disk space can prevent database writes, break logging, and halt deployments."
            steps = (
                "1. Locate largest directories and files on the affected volume.\n"
                "2. Check log rotation and metric retention policies.\n"
                "3. Remove stale temporary artifacts or unused build caches.\n"
                "4. Verify database storage and backup retention."
            )
            preventive = (
                "- Enable automated log rotation and data retention cleanup.\n"
                "- Alert early at 80% warning before hitting 90%+ critical.\n"
                "- Store large media/exports in external object storage."
            )
        elif "response_time" in rule or "latency" in rule or "zscore" in rule:
            rt = f"{context.latest_response_time_ms:.1f} ms" if context.latest_response_time_ms else "above threshold"
            summary = (
                f"Rule-based analysis: {target} is responding slowly ({rt}). "
                "Latency exceeds the configured threshold or historical baseline."
            )
            root_cause = (
                "Unverified possibilities include slow database queries, missing indexes, "
                "downstream API delays, host CPU/memory contention, or network latency."
            )
            impact = "Users experience slow page/API loads and upstream callers may time out under concurrent load."
            steps = (
                "1. Inspect recent application error and warning logs.\n"
                "2. Check host CPU and memory utilization trends.\n"
                "3. Review slow database queries and external API latencies.\n"
                "4. Compare response-time trends before and after recent releases."
            )
            preventive = (
                "- Add indexes for frequent slow queries and configure connection pools.\n"
                "- Cache frequently read, slow-changing responses.\n"
                "- Use explicit timeouts and circuit breakers for external dependencies."
            )
        elif "failure" in rule or "down" in title_lower or "error_rate" in rule:
            status_text = f"HTTP {context.latest_http_status}" if context.latest_http_status else "No HTTP response"
            summary = (
                f"Rule-based analysis: {target} is failing health checks ({status_text}). "
                "This indicates an active service disruption or connectivity failure."
            )
            root_cause = (
                "Unverified possibilities include an application crash, failed deployment, port/binding mismatch, "
                "reverse proxy misconfiguration, DNS failure, or database outage."
            )
            impact = "High availability impact: users and dependent services may be unable to reach this application."
            steps = (
                "1. Verify whether the target process/container is running.\n"
                "2. Inspect recent application and reverse-proxy error logs.\n"
                "3. Check connectivity to databases and required downstream services.\n"
                "4. Validate recent configuration or deployment changes and consider rollback."
            )
            preventive = (
                "- Run multiple replicas with automated health-check restarts.\n"
                "- Use staging smoke tests and canary/rollback deployment workflows.\n"
                "- Monitor dependency health separately to pinpoint failures faster."
            )
        else:
            summary = f"Rule-based analysis for incident '{context.title}' (severity: {context.severity})."
            root_cause = (
                "Insufficient rule-specific signals to narrow down a root cause automatically. "
                "Treat the incident description and recent logs as starting hypotheses."
            )
            impact = f"Reported severity is {context.severity}. Verify current user-facing availability directly."
            steps = (
                "1. Review the incident timeline and recent error logs.\n"
                "2. Inspect current application response status and host metrics.\n"
                "3. Check whether similar past incidents occurred recently.\n"
                "4. Document findings in the incident resolution notes once verified."
            )
            preventive = (
                "- Add structured logging and targeted health checks for this failure mode.\n"
                "- Review alert thresholds to ensure timely, low-noise detection."
            )

        if context.recent_error_logs:
            steps += f"\n\nNote: {len(context.recent_error_logs)} recent error/warning log entries were reviewed alongside this incident."

        severity_assessment = (
            f"Recorded severity is {context.severity}. "
            + (
                "Immediate attention is recommended to minimize downtime."
                if context.severity in {"CRITICAL", "HIGH"}
                else "Monitor closely and triage during normal operational workflow."
            )
        )

        return AnalysisResult(
            provider="local_rules",
            model_name="deterministic-rule-engine-v1",
            is_ai_generated=False,
            summary=summary,
            possible_root_cause=root_cause,
            severity_assessment=severity_assessment,
            availability_impact=impact,
            troubleshooting_steps=steps,
            preventive_suggestions=preventive,
        )
