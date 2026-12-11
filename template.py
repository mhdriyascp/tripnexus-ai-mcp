#!/usr/bin/env python3
"""Initialize a minimal, guarded Python project using uv.

Run ``python3 template.py --help`` for command-line options. The script refuses
to overwrite an existing Python project and creates secrets with private file
permissions where supported.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    """Parse arguments and create a new uv-managed Python project."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--name", help="Create a new project folder (default: current directory)"
    )
    parser.add_argument(
        "--python", default="3.12", help="Python version (default: 3.12)"
    )
    args = parser.parse_args()
    if not shutil.which("uv"):
        parser.exit(1, "uv is required. Install it first (macOS: brew install uv).\n")
    root = Path(args.name or ".").resolve()
    root.mkdir(parents=True, exist_ok=True)
    if (root / "pyproject.toml").exists() or (root / ".venv").exists():
        parser.exit(1, "Existing project detected; refusing to modify it.\n")

    def uv(*command):
        """Run a checked uv command inside the new project directory."""

        print("+ uv", *command, flush=True)
        subprocess.run(["uv", *command], cwd=root, check=True)

    def write(relative, content="", private=False):
        """Create a file without overwriting an existing path."""

        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if private:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as file:
                    file.write(content)
            else:
                with path.open("x", encoding="utf-8") as file:
                    file.write(content)
            print(f"Created {relative}")
        except FileExistsError:
            print(f"Skipped existing {relative}")

    # Create the environment first; uv can download Python if needed.
    uv("venv", "--python", args.python)
    venv_python = (
        root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    version = subprocess.check_output(
        [str(venv_python), "-c", "import platform; print(platform.python_version())"],
        cwd=root,
        text=True,
    ).strip()
    print(f"Virtual environment Python: {version}", flush=True)
    uv("init", "--bare", "--python", str(venv_python), "--no-workspace")
    uv("python", "pin", version)
    ignore = """# Secrets\n.env\n.env.*\n!sample.env\n!.env.example\n\n# Python\n.venv/\n__pycache__/\n*.py[cod]\n.pytest_cache/\n.ruff_cache/\n.mypy_cache/\n.coverage\nhtmlcov/\n.ipynb_checkpoints/\nbuild/\ndist/\n*.egg-info/\n*.log\n.DS_Store\n"""
    if (root / ".gitignore").exists():
        with (root / ".gitignore").open("a", encoding="utf-8") as file:
            file.write("\n" + ignore)
    else:
        write(".gitignore", ignore)
    env = "APP_ENV=development\nDEBUG=true\nLOG_LEVEL=INFO\n"
    write("sample.env", env)
    write(".env", env, private=True)
    write("src/__init__.py")
    write("tests/__init__.py")
    write(
        "main.py",
        """import os\nfrom dotenv import load_dotenv\n\nload_dotenv()\n\n\ndef main():\n    print(f"Environment: {os.getenv('APP_ENV', 'development')}")\n\n\nif __name__ == "__main__":\n    main()\n""",
    )
    write(
        "tests/test_main.py",
        """from main import main\n\n\ndef test_main(capsys):\n    main()\n    assert "Environment:" in capsys.readouterr().out\n""",
    )
    write(
        "README.md",
        f"""# {root.name}\n\n## Setup\n\n```bash\nuv sync\ncp sample.env .env\nuv run python main.py\nuv run python -m pytest\n```\n\n## Dependencies\n\nUse `uv add package-name` to add packages. Regenerate requirements.txt with:\n\n```bash\nuv export --format requirements.txt --no-dev --no-hashes -o requirements.txt\n```\n""",
    )
    uv("add", "python-dotenv")
    uv("add", "--dev", "pytest", "ruff")
    uv("sync")
    if not (root / "requirements.txt").exists():
        uv(
            "export",
            "--format",
            "requirements.txt",
            "--no-dev",
            "--no-hashes",
            "-o",
            "requirements.txt",
        )
    else:
        print("Skipped existing requirements.txt")
    subprocess.run([str(venv_python), "--version"], cwd=root, check=True)
    print(f"\nProject ready: {root}\nRun: uv run python main.py")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(
            f"Setup stopped: command failed ({exc.returncode}). Partial files may remain.",
            file=sys.stderr,
        )
        sys.exit(exc.returncode)
