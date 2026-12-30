"""Render a report as Markdown."""

from tagagents.schemas import AuditReport


def to_markdown(report: AuditReport) -> str:
    lines = [
        f"# Tracking audit: {report.plan_name}",
        "",
        f"{len(report.findings)} issues in {report.events_audited} events.",
    ]
    if report.gaps:
        lines += ["", "## Not checked", "", "These parts failed, so issues may be missing:", ""]
        for gap in report.gaps:
            scope = f" ({', '.join(gap.event_names)})" if gap.event_names else ""
            lines.append(f"- **{gap.task_id}**{scope}: {gap.error} [{gap.attempts} attempt(s)]")
    lines += ["", "## Issues"]
    for f in report.findings:
        target = f.event_name + (f".{f.param_name}" if f.param_name else "")
        if f.related_event:
            target += f" / {f.related_event}"
        lines += [
            "",
            f"### [{f.severity.value}] {f.issue_type.value}: `{target}`",
            "",
            f"- **Evidence:** {f.evidence}",
            f"- **Fix:** {f.suggested_fix}",
        ]
        if f.business_impact:
            lines.append(f"- **Impact:** {f.business_impact}")
        if f.event_ids:
            lines.append(f"- **Events:** {', '.join(f.event_ids)}")
    return "\n".join(lines) + "\n"
