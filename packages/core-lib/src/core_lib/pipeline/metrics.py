"""Per-run metrics object."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone


@dataclass
class PipelineRun:
    run_id: str
    source: str
    started_at: datetime
    finished_at: datetime | None = None
    extracted: int = 0
    validated: int = 0
    rejected: int = 0
    loaded: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def duration(self) -> timedelta:
        end = self.finished_at
        if end is None:
            now_utc = datetime.now(timezone.utc)
            end = now_utc if self.started_at.tzinfo is not None else now_utc.replace(tzinfo=None)
        elif (end.tzinfo is None) != (self.started_at.tzinfo is None):
            end_utc = end.replace(tzinfo=timezone.utc) if end.tzinfo is None else end.astimezone(timezone.utc)
            start_utc = (
                self.started_at.replace(tzinfo=timezone.utc)
                if self.started_at.tzinfo is None
                else self.started_at.astimezone(timezone.utc)
            )
            return end_utc - start_utc
        return end - self.started_at
