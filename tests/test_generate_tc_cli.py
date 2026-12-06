import subprocess
import sys
from pathlib import Path


def test_no_arguments_usage_points_to_the_cli_script():
    repo_root = Path(__file__).resolve().parents[1]
    script = "src/generate_tc.py"
    result = subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-c",
            "import runpy, sys, dotenv; "
            "dotenv.load_dotenv = lambda *args, **kwargs: False; "
            "sys.path.insert(0, 'src'); "
            "runpy.run_path(sys.argv.pop(1), run_name='__main__')",
            script,
        ],
        cwd=repo_root,
        capture_output=True,
        encoding="utf-8",
        timeout=15,
        check=False,
    )

    assert result.returncode == 1, result.stderr
    commands = [
        line.split()
        for line in result.stdout.splitlines()
        if line.lstrip().startswith("python ")
    ]
    assert commands
    assert {command[1] for command in commands} == {script}
