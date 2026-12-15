"""Install MathModelFlow-Agent locally without replacing existing skills."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "skills"
NAMES = (
    "_references", "00doctor", "00longrun-guard", "01contest-select",
    "02contest-analysis", "03model-solve", "04mind-plot",
    "04sci-plot", "05paper-write", "06paper-review", "07paper-polish",
)


def preflight(destination):
    for name in NAMES:
        if not (SOURCE / name / "SKILL.md").is_file():
            raise SystemExit(f"Missing skill: {name}")
    if destination.is_relative_to(SOURCE):
        raise SystemExit("Choose a destination outside the source skills directory.")
    if destination.exists():
        existing = {path.name.casefold() for path in destination.iterdir()}
        conflicts = [name for name in NAMES if name.casefold() in existing]
        if conflicts:
            raise SystemExit(f"Already present in {destination}: {', '.join(conflicts)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, help="Skills directory for the selected client")
    parser.add_argument("--core-only", action="store_true", help="Skip numerical packages")
    parser.add_argument("--dry-run", action="store_true", help="Check paths without writing files")
    args = parser.parse_args()
    if args.dest is None:
        legacy = Path.home() / ".codex" / "skills"
        preflight(legacy.resolve())
    dest = (args.dest or Path.home() / ".agents" / "skills").expanduser().resolve()
    preflight(dest)
    venv = ROOT / ".venv"
    python = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    requirements = ROOT / ("requirements.txt" if args.core_only else "requirements-solve.txt")
    print(f"Target: {dest}\nPython: {python}\nPackages: {requirements.name}", flush=True)
    if venv.exists() and not (venv / "pyvenv.cfg").is_file():
        raise SystemExit("Existing .venv is not a Python virtual environment.")
    if args.dry_run:
        return
    if not venv.exists():
        subprocess.run([sys.executable, "-m", "venv", venv], check=True)
    subprocess.run([python, "-m", "pip", "install", "-r", requirements], check=True)
    subprocess.run([python, "-m", "pip", "check"], check=True)
    preflight(dest)
    for name in NAMES:
        shutil.copytree(SOURCE / name, dest / name,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    subprocess.run([python, dest / "00doctor/scripts/doctor.py"], check=True)
    print(f"INSTALL_OK: 10 skills + _references in {dest}\nUse Python: {python}")


if __name__ == "__main__":
    main()
