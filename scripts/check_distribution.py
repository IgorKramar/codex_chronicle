"""Install the built wheel offline into an empty venv. No host configuration or credentials."""

import json
import os
import subprocess
import tempfile
import venv
import zipfile
from pathlib import Path


def main():
    (wheel,) = Path("dist").glob("codex_chronicle-*.whl")
    with zipfile.ZipFile(wheel) as z:
        assert z.testzip() is None
        for path in (
            "observatory/index.html",
            "observatory/ui.css",
            "observatory/ui.js",
            "plugin/.codex-plugin/plugin.json",
            "plugin/hooks/hooks.json",
            "fip/v1/fip.schema.json",
        ):
            assert z.read("chronicle/assets/" + path)
        assert not any(n.endswith((".db", ".pem", ".key", ".env", ".pyc")) for n in z.namelist())
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        env = {
            k: os.environ[k]
            for k in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG")
            if k in os.environ
        }
        env.update(
            CHRONICLE_HOME=str(root / "local"),
            HOME=d,
            USERPROFILE=d,
            PYTHONUTF8="1",
            PIP_NO_INDEX="1",
        )
        venv.EnvBuilder(with_pip=True).create(root / "venv")
        folder = root / "venv" / ("Scripts" if os.name == "nt" else "bin")
        python = folder / ("python.exe" if os.name == "nt" else "python")
        subprocess.run(
            [python, "-m", "pip", "install", "--no-deps", "--no-index", wheel.resolve()],
            env=env,
            cwd=d,
            check=True,
        )

        def run(*args, body=None):
            return json.loads(
                subprocess.check_output(
                    [python, "-I", "-m", "chronicle.cli", *args], env=env, cwd=d, input=body
                )
            )

        assert run("init")["default_policy"] == "local"
        assert run("install", "--prepare-only")["prepared_only"]
        project = root / "example"
        project.mkdir()
        (pid,) = run("projects", "--discover", str(project))["projects"]
        run(
            "hook",
            body=json.dumps(
                {"hook_event_name": "Stop", "session_id": "demo", "cwd": str(project)}
            ).encode(),
        )
        assert run("sync")["pending"] == 1
        assert run("doctor")["sqlite_quick_check"]
        assert run("context", "--project", pid)["items"]
        assert run("report", "--project", pid, "--json")["event_count"] == 1
        run("backup", str(root / "safe"))
        assert run("restore", str(root / "safe"), str(root / "restored"))["paused"]
        env["CHRONICLE_HOME"] = str(root / "restored")
        assert run("status")["pending"] == 1
        assert run("status")["paused"]
        print("Offline wheel lifecycle passed")


if __name__ == "__main__":
    main()
