"""Operator summary when Discover hits a failure a person has to fix (#710).

Per-row lines in a long launch log are easy to miss. A run writes:

* ``data/cache/batch_jobs/ACTION_REQUIRED.md`` — the file to open after the run
* ``data/cache/batch_jobs/discover_action_required_<stamp>.md`` — that run's copy

The first operator-blocking reason writes the file immediately. The run writes
it again at the end. Loguru emits one ERROR or WARNING line pointing at the
stable file.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

# Stable path, relative to the repo root. Tests pass their own directory.
ACTION_REQUIRED_NAME = "ACTION_REQUIRED.md"


def classify_reject_reason(reason: str) -> tuple[str, bool]:
    """Return ``(bucket, needs_operator)``.

    Operator blocks: YouTube quota, a missing API key, a VPN wait that ended,
    and an uploads list that came back 403. Homepage timeouts and channel-gate
    or Jev refusals are noise.
    """
    raw = (reason or "").strip()
    low = raw.lower()
    if "quotaexceeded" in low or "youtube.quota" in low or low == "quota":
        return ("quotaExceeded", True)
    if "missing_youtube_api_key" in low or "missing api key" in low or "no youtube_api_key" in low:
        return ("missing_api_key", True)
    if "vpn_wait_exhausted" in low or "vpn wait exhausted" in low:
        return ("vpn_wait_exhausted", True)
    if "uploads_fetch_failed" in low and ("403" in low or "forbidden" in low):
        return ("uploads_403", True)
    if low.startswith("uploads_fetch_failed"):
        return ("uploads_fetch_failed", True)
    if "homepage_timeout" in low or "timed out" in low or low == "timeout":
        return ("homepage_timeout", False)
    if low.startswith(("channel_gate:", "jev")):
        return ("channel_gate_or_jev", False)
    label = raw[:160] or "unknown"
    return (label, False)


def is_homepage_timeout(exc: BaseException) -> bool:
    """True when a discovery error is a fetch that timed out."""
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    return "timeout" in name or "timed out" in text or "timeout" in text


def _guidance(bucket: str) -> str:
    if bucket == "quotaExceeded":
        return (
            "The YouTube Data API quota is spent. Wait until midnight Pacific, then re-run Discover. "
            "Places whose search was skipped were not marked checked."
        )
    if bucket == "missing_api_key":
        return "No YouTube Data API key is set. Set YOUTUBE_API_KEY and re-run Discover."
    if bucket == "vpn_wait_exhausted":
        return (
            "The VPN wait ended before the tunnel came back. Turn the VPN on and re-run Discover "
            "for the places it had not finished."
        )
    if bucket in ("uploads_403", "uploads_fetch_failed"):
        return (
            "The uploads list failed, so those channels were not cataloged. "
            "If the message is 403 or quotaExceeded, wait until midnight Pacific and re-run the load."
        )
    return "Inspect the launch log, fix the dependency, and re-run Discover."


@dataclass
class DiscoverIssueStats:
    """Running rollup for one Discover invocation."""

    states: list[str] = field(default_factory=list)
    reject_counts: Counter[str] = field(default_factory=Counter)
    action_counts: Counter[str] = field(default_factory=Counter)
    noise_counts: Counter[str] = field(default_factory=Counter)
    examples: dict[str, list[str]] = field(default_factory=dict)
    _out_dir: Path | None = None
    _stamp: str | None = None
    _summary_logged: bool = False
    _missing_key_noted: bool = False

    def enable_autosave(self, out_dir: Path, stamp: str) -> None:
        """Write the summary on the first operator-blocking reason, into ``out_dir``."""
        self._out_dir = out_dir
        self._stamp = stamp

    def note_state(self, state_code: str) -> None:
        code = (state_code or "").strip().upper()
        if code and code not in self.states:
            self.states.append(code)

    def note_missing_api_key(self) -> None:
        if self._missing_key_noted:
            return
        self._missing_key_noted = True
        self.record_reject(None, "missing_youtube_api_key")

    def record_reject(self, jurisdiction_id: object, reason: str, *, count: int = 1) -> None:
        """Count ``count`` rejects. The first operator block writes the summary when autosave is on."""
        n = int(count)
        if n <= 0:
            return
        bucket, actionable = classify_reject_reason(reason)
        was_action = bool(self.action_counts)
        self.reject_counts[bucket] += n
        if actionable:
            self.action_counts[bucket] += n
        else:
            self.noise_counts[bucket] += n
        jid = str(jurisdiction_id or "").strip()
        if jid:
            seen = self.examples.setdefault(bucket, [])
            if jid not in seen and len(seen) < 8:
                seen.append(jid)
        if not was_action and self.action_counts and self._out_dir is not None:
            self.write(out_dir=self._out_dir, stamp=self._stamp)

    def render_markdown(self, *, generated_at: datetime | None = None) -> str:
        when = (generated_at or datetime.now(UTC)).strftime("%Y-%m-%d %H:%M UTC")
        lines = [
            "# Discover — action required",
            "",
            f"Generated {when}.",
            "",
            f"States: {', '.join(self.states) or '—'}.",
            "",
            "## Action required",
            "",
        ]
        if not self.action_counts:
            lines.append("None.")
            lines.append("")
        else:
            for bucket, n in self.action_counts.most_common():
                lines.append(f"- **{bucket}** ({n}): {_guidance(bucket)}")
                ex = self.examples.get(bucket) or []
                if ex:
                    lines.append(f"  - Places: {', '.join(ex[:8])}")
            lines.append("")
        lines.append("## Other rejects")
        lines.append("")
        if not self.noise_counts:
            lines.append("None.")
        else:
            for bucket, n in self.noise_counts.most_common():
                lines.append(f"- {bucket}: {n}")
        lines.append("")
        return "\n".join(lines)

    def write(self, *, out_dir: Path | None = None, stamp: str | None = None) -> Path:
        """Write the stable file and the run-stamped copy. Log once per run."""
        root = out_dir or self._out_dir
        if root is None:
            from core_lib.paths import repo_root

            root = repo_root(__file__) / "data" / "cache" / "batch_jobs"
        root.mkdir(parents=True, exist_ok=True)
        when = stamp or self._stamp or datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        body = self.render_markdown()
        stable = root / ACTION_REQUIRED_NAME
        stamped = root / f"discover_action_required_{when}.md"
        stable.write_text(body, encoding="utf-8")
        stamped.write_text(body, encoding="utf-8")
        if not self._summary_logged:
            self._summary_logged = True
            if self.action_counts:
                logger.error("Discover action required — open {}", stable)
            else:
                logger.warning("Discover action summary — open {}", stable)
        return stable


def write_discover_action_required(
    stats: DiscoverIssueStats,
    *,
    out_dir: Path | None = None,
    stamp: str | None = None,
) -> Path:
    """Write ``ACTION_REQUIRED.md`` and ``discover_action_required_<stamp>.md``."""
    return stats.write(out_dir=out_dir, stamp=stamp)
