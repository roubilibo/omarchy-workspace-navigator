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
        read_match = re.search(
            r"Process\s*\{\s*id: launcherMenuReadProcess(?P<body>.*?)\n  \}",
            panel,
            re.DOTALL,
        )

        self.assertIsNotNone(command)
        self.assertIsNotNone(read_match)
        self.assertIn('"write-snapshot"', command.group(1))
        self.assertIn('"1048576"', command.group(1))
        self.assertIn('"1048576"', read_match.group("body"))
        self.assertIn("root.launcherMenuWriteRevision", command.group(1))
        self.assertNotIn("root.launcherMenuWriteText", command.group(1))
        self.assertIn("stdinEnabled: true", body)
        self.assertIn("JSON.stringify(root.launcherMenuWriteText)", body)
        self.assertIn("if (exitCode === 4)", body)
        self.assertIn("root.launcherMenuReadPending = true", body)

    def test_settings_write_uses_snapshot_revision_and_stdin(self):
        panel = PANEL.read_text(encoding="utf-8")
        match = re.search(
            r"Process\s*\{\s*id: settingsWriteProcess(?P<body>.*?)\n  \}",
            panel,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        body = match.group("body")
        command = re.search(r"command:\s*\[(.*?)\]\s*stdinEnabled:", body, re.DOTALL)

        self.assertIsNotNone(command)
        self.assertIn('"write-snapshot"', command.group(1))
        self.assertIn("root.settingsWriteRevision", command.group(1))
        self.assertNotIn("root.settingsWriteText", command.group(1))
        self.assertIn("stdinEnabled: true", body)
        self.assertIn("JSON.stringify(root.settingsWriteText)", body)
        self.assertIn("root.settingsReadPending = true", body)
        self.assertIn("root.mergeSettings(values, root.settingsPendingChanges,", panel)
        self.assertIn("root.acknowledgeSettingsWrite()", body)
        self.assertIn("JSON.stringify(pending[key]) === JSON.stringify(written[key])",
                      panel)
        self.assertIn("root.saveSettings({ altTabScope: root.altTabScope })", panel)
        self.assertIn("root.queueWorkspaceMembership(id, true)", panel)
        self.assertIn("root.queueWorkspaceMembership(id, false)", panel)

        read_match = re.search(
            r"Process\s*\{\s*id: settingsReadProcess(?P<body>.*?)\n  \}",
            panel,
            re.DOTALL,
        )
        self.assertIsNotNone(read_match)
        self.assertIn('"read-snapshot"', read_match.group("body"))
        self.assertIn("revision = snapshot.revision", read_match.group("body"))
        self.assertIn("root.settingsWriteRevision = revision", read_match.group("body"))


if __name__ == "__main__":
    unittest.main()
