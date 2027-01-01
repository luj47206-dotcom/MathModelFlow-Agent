"""Report readiness by task without installing packages or opening Office."""
import importlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zoneinfo import ZoneInfo

def packages(*names):
    missing = []
    for name in names:
        try:
            importlib.import_module(name)
        except Exception as exc:
            missing.append(f"{name} ({exc})")
    return missing

def report(label, missing):
    print(label, "MISSING " + ", ".join(missing) if missing else "OK")

def main():
    print("Python", sys.executable)
    core = packages("jsonschema")
    if not core:
        try:
            from jsonschema import Draft202012Validator, FormatChecker
            from importlib.metadata import version
            if not ((4, 18) <= tuple(map(int, version("jsonschema").split(".")[:2])) < (5, 0)):
                core.append("jsonschema>=4.18,<5")
        except (ImportError, ValueError):
            core.append("jsonschema>=4.18,<5")
    try:
        ZoneInfo("Asia/Shanghai")
    except KeyError:
        core.append("tzdata")
    report("contracts", core)
    report("solve", core + packages("numpy", "pandas"))
    report("model/excel extras", packages("scipy", "sklearn", "openpyxl", "matplotlib"))
    report("MATLAB", [] if shutil.which(os.getenv("MATLAB_BIN") or "matlab") else ["MATLAB_BIN or matlab"])
    report("compile", [] if shutil.which("xelatex") else ["xelatex"])
    report("traditional bibliography", [] if shutil.which("bibtex") else ["bibtex"])
    report("PDF renderer candidate", [] if any(map(shutil.which, ("pdftoppm","mutool","magick"))) else ["pdftoppm or equivalent"])
    print("Visual review requires actual page-by-page inspection.")
    vault = os.getenv("VAULT_ROOT")
    if not vault:
        print("Vault SKIP")
    else:
        tools = Path(__file__).resolve().parents[2] / "_references/vault"
        root = tools / "knowledge" if vault == "@bundled" else Path(vault)
        nav = root / "00-总导航"
        if (nav / "知识库总索引.md").is_file() and not (nav / "组件索引.tsv").is_file():
            print("Vault OK (legacy, manual only)")
        else:
            try:
                check = subprocess.run(
                    [sys.executable, "-B", str(tools / "vault_search.py"), "--root", vault, "--check"],
                    capture_output=True, encoding="utf-8", errors="replace", timeout=30
                )
                print("Vault OK" if check.returncode == 0 else "Vault SKIP (index check failed)")
            except (OSError, subprocess.TimeoutExpired):
                print("Vault SKIP (check unavailable)")
    node = shutil.which("node")
    probe = Path(__file__).resolve().parents[2] / "04mind-plot/scripts/doctor.mjs"
    try:
        ok = node and probe.is_file() and subprocess.run([node, str(probe)], timeout=40).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    report("mind plot", [] if ok else ["Node >=20, artifact-tool and Windows PowerPoint"])
    return int(bool(core))

if __name__ == "__main__":
    sys.exit(main())
