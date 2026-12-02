from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtWidgets import QApplication

from .case_domain import CaseDraft, CaseFilters
from .deadline_domain import WORKSPACE_TZ
from .persistence import audit_logs
from .presentation import MainWindow
from .work_domain import today
from .workspace import Workspace, prepare_workspace


def run(app: QApplication) -> int:
    window = MainWindow(app)
    window.show()
    window.watch_windows_session()
    app.processEvents()
    try:
        if not window.isVisible():
            return 1
        day = today()
        with TemporaryDirectory(prefix="investigation-smoke-") as directory:
            original = Path(directory) / "Hồ sơ giả lập"
            restored = Path(directory) / "Phục hồi giả lập"
            original.mkdir()
            restored.mkdir()
            prepare_workspace(original, "synthetic-password-A")
            workspace = Workspace(original, "synthetic-password-A")
            try:
                case_id = workspace.cases.save(CaseDraft(
                    "SMOKE-01", "Đối chiếu giả lập", "verification", date.today(), tags=("Đợt A",),
                ))
                deadline_id = workspace.deadlines.create(
                    "SMOKE-01", "Mốc giả lập", "internal", "Mốc kiểm thử",
                    datetime.now(WORKSPACE_TZ) - timedelta(days=1),
                )
                proposal = workspace.deadlines.list_deadlines("SMOKE-01")[0]
                workspace.deadlines.decide(deadline_id, proposal["pending_id"], True)
                workspace.work.save_task("SMOKE-01", "Công việc giả lập", "", "", None, day, 2, "")
                workspace.work.save_result("SMOKE-01", "Yêu cầu giả lập", "", "", day, None, None, day)
                workspace.calendar.save_series("SMOKE-01", "Lịch giả lập", day, "09:00", "weekly", None)
                key = workspace.recovery_key("synthetic-password-A")
                archive, digest = workspace.save_backup()
            finally:
                workspace.close()
            prepare_workspace(
                restored, "synthetic-password-B",
                recovery=(archive, digest, key),
            )
            workspace = Workspace(restored, "synthetic-password-B")
            try:
                search = workspace.cases.list_cases(CaseFilters(query="doi chieu dot"))
                if len(search.rows) != 1 or search.rows[0].id != case_id:
                    return 3
                if not workspace.deadlines.scan() or not workspace.deadlines.alerts():
                    return 4
                if {item["source"] for item in workspace.calendar.agenda(day, "day")} != {"personal", "task", "follow"}:
                    return 5
                if not any(item["kind"] == "result_sent" for item in workspace.work.timeline("SMOKE-01")):
                    return 6
                with workspace.engine.connect() as connection:
                    return 0 if "workspace_restored" in connection.execute(
                        audit_logs.select().with_only_columns(audit_logs.c.action)
                    ).scalars().all() else 2
            finally:
                workspace.close()
    finally:
        window.close()
