import json
import sys
import tempfile
import unittest

from chronicle.install import prepare_marketplace


class LocalInstallTest(unittest.TestCase):
    def test_legacy_manifest_keeps_hooks_discoverable(self):
        with tempfile.TemporaryDirectory() as home:
            root = prepare_marketplace({"home": home})
            plugin = root / "plugins" / "codex-chronicle"
            self.assertFalse((plugin / "plugin.json").exists())
            manifest = json.loads((plugin / ".codex-plugin" / "plugin.json").read_text())
            hooks = json.loads((plugin / manifest["hooks"]).read_text())
            command = hooks["hooks"]["SessionStart"][0]["hooks"][0]["command"]
            self.assertIn(sys.executable, command)


if __name__ == "__main__":
    unittest.main()


def test_redirected_cli_output_is_utf8_under_legacy_code_page(tmp_path):
    import json
    import os
    import subprocess
    import sys

    env = {**os.environ, "CHRONICLE_HOME": str(tmp_path / "local"), "PYTHONIOENCODING": "cp1252"}

    def run(*args):
        return json.loads(
            subprocess.check_output([sys.executable, "-m", "chronicle.cli", *args], env=env).decode(
                "utf-8"
            )
        )

    run("init")
    prepared = run("install", "--prepare-only")
    assert prepared["prepared_only"]
    assert "Проверьте" in prepared["next"]
