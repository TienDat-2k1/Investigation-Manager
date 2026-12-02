from dataclasses import dataclass

from .case_domain import STATUSES
from .deadline_domain import now_stamp
from .workspace import Workspace


@dataclass(frozen=True)
class DashboardSnapshot:
    clock_ready: bool
    now: int
    cases: dict[str, int]
    upcoming: int
    overdue: int
    pending: int
    tasks_today: int
    follow_count: int
    deadlines: list[dict]
    today_tasks: list[dict]
    backup_status: str | None


def read_dashboard(workspace: Workspace) -> DashboardSnapshot:
    cases, deadlines, work = workspace.cases, workspace.deadlines, workspace.work
    assert cases is not None and deadlines is not None and work is not None
    now = now_stamp()
    ready = deadlines.scan(now=now)
    overdue, upcoming, pending = deadlines.counts(now)
    return DashboardSnapshot(
        clock_ready=ready, now=now, cases=cases.status_counts(),
        upcoming=upcoming, overdue=overdue, pending=pending,
        tasks_today=work.today_count(), follow_count=work.follow_count(),
        deadlines=deadlines.list_deadlines(window="priority", now=now, limit=5),
        today_tasks=work.tasks(view="today")[:4],
        backup_status=workspace.backup_status(),
    )


STATUS_ORDER = tuple(STATUSES)
