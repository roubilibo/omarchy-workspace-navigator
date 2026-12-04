import re
import unittest
from pathlib import Path


PANEL = Path(__file__).resolve().parents[1] / "src/Panel.qml"


class MenuSnapshotFlowTests(unittest.TestCase):
    def test_menu_write_uses_revision_and_stdin(self):
        panel = PANEL.read_text(encoding="utf-8")
        match = re.search(
            r"Process\s*\{\s*id: launcherMenuWriteProcess(?P<body>.*?)\n  \}",
            panel,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        body = match.group("body")
        command = re.search(r"command:\s*\[(.*?)\]\s*stdinEnabled:", body, re.DOTALL)

        self.assertIsNotNone(command)
        self.assertIn('"write-snapshot"', command.group(1))
        self.assertIn("root.launcherMenuWriteRevision", command.group(1))
        self.assertNotIn("root.launcherMenuWriteText", command.group(1))
        self.assertIn("stdinEnabled: true", body)
        self.assertIn("JSON.stringify(root.launcherMenuWriteText)", body)
        self.assertIn("if (exitCode === 4)", body)
        self.assertIn("root.launcherMenuReadPending = true", body)


if __name__ == "__main__":
    unittest.main()
