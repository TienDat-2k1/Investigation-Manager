import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    migrations = root / "src" / "investigation_manager" / "migrations"
    revisions = [
        item
        for script in sorted((migrations / "versions").glob("*.py"))
        if script.name != "__init__.py"
        for item in ("--add-data", f"{script}:investigation_manager/migrations/versions")
    ]
    return subprocess.run(
        [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--onedir", "--windowed", "--name", "InvestigationManager",
            "--specpath", "build", "--paths", str(root / "src"),
            "--add-data", f"{migrations / 'env.py'}:investigation_manager/migrations",
            *revisions,
            "--hidden-import", "alembic.ddl.sqlite",
            "--hidden-import", "sqlalchemy.dialects.sqlite.pysqlite", str(root / "main.py"),
        ],
        cwd=root,
        check=False,
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
