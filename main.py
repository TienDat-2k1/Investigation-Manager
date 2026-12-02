import sys
from pathlib import Path
from subprocess import call


def run() -> int:
    frozen = getattr(sys, "frozen", False)
    if not frozen:
        script = Path(__file__).resolve()
        sys.path.insert(0, str(script.parent / "src"))

    try:
        from investigation_manager.presentation import main
    except ModuleNotFoundError:
        if frozen:
            raise
        project_python = script.parent / ".devtools" / "python312" / "tools" / "python.exe"
        if not project_python.is_file() or project_python.resolve() == Path(sys.executable).resolve():
            raise
        return call([str(project_python), str(script), *sys.argv[1:]])

    return main()

if __name__ == "__main__":
    raise SystemExit(run())
