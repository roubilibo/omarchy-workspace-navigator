import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "src/Panel.qml"


class WorkspaceStateFlowTests(unittest.TestCase):
    def test_alt_tab_scope_comes_from_a_config_file(self):
        panel = PANEL.read_text(encoding="utf-8")
        self.assertIn('import "lib/WorkspaceNavigatorConfig.js" as WorkspaceNavigatorConfig',
                      panel)
        self.assertIn('/omarchy/workspace-navigator.json', panel)

        match = re.search(
            r"Process\s*\{\s*id: altTabConfigReadProcess(?P<body>.*?)\n  \}",
            panel,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        body = match.group("body")
        self.assertIn('"read-snapshot"', body)
        self.assertIn("root.altTabConfigPath", body)
        self.assertNotIn('"write-snapshot"', body)

    def test_settings_card_is_read_only(self):
        dialog = (ROOT / "src/components/SettingsDialog.qml").read_text(
            encoding="utf-8"
        )
        self.assertIn("property string configPath", dialog)
        self.assertIn("root.configPath", dialog)
        self.assertNotIn("toggleRequested", dialog)
        self.assertNotIn("onClicked", dialog)

    def test_plugin_does_not_edit_launcher_menu(self):
        panel = PANEL.read_text(encoding="utf-8")
        self.assertNotIn("MenuConfig", panel)
        self.assertNotIn("launcherMenuWrite", panel)
        self.assertNotIn("ensureLauncherMenuEntry", panel)

    def test_workspace_membership_keeps_revision_safe_state_writer(self):
        panel = PANEL.read_text(encoding="utf-8")
        match = re.search(
            r"Process\s*\{\s*id: workspaceStateWriteProcess(?P<body>.*?)\n  \}",
            panel,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        body = match.group("body")
        self.assertIn('"write-snapshot"', body)
        self.assertIn("root.workspaceStatePath", body)
        self.assertIn("root.workspaceStateWriteRevision", body)
        self.assertIn("root.acknowledgeWorkspaceStateWrite()", body)
        self.assertIn("root.queueWorkspaceMembership(id, true)", panel)
        self.assertIn("root.queueWorkspaceMembership(id, false)", panel)
        self.assertNotIn("saveSettings", panel)


if __name__ == "__main__":
    unittest.main()
