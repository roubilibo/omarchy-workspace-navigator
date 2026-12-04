import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BINDINGS = ROOT / "hypr/workspace-navigator.lua"
PLUGIN_ID = "roubilibo.workspace-navigator"


class HyprBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lua = shutil.which("lua")
        if cls.lua is None:
            raise unittest.SkipTest("lua is unavailable")

    def run_bindings(self, shell_config, expected_enabled=False):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        home = Path(temporary_directory.name)
        config_directory = home / ".config/omarchy"
        config_directory.mkdir(parents=True)
        if shell_config is not None:
            (config_directory / "shell.json").write_text(shell_config, encoding="utf-8")

        lua_script = r'''
local unbound = {}
local bound = {}
hl = {
  define_submap = function() end,
  bind = function(key) bound[key] = true end,
  unbind = function(key) unbound[key] = true end,
  dsp = { submap = function(name) return name end },
  dispatch = function() end,
  exec_cmd = function() end
}
o = { bind = function(key) bound[key] = true end }
local loaded = dofile(os.getenv("WORKSPACE_NAVIGATOR_BINDINGS"))
local expected = os.getenv("WORKSPACE_NAVIGATOR_EXPECT_ENABLED") == "1"
assert(loaded == expected, "unexpected binding enable result")
assert((unbound["ALT + TAB"] == true) == expected, "unexpected default Alt+Tab state")
assert((unbound["SUPER + TAB"] == true) == expected, "unexpected overview binding state")
assert((unbound["ALT"] == true) == expected, "unexpected Alt release binding state")
assert((_G.__workspace_navigator == true) == expected, "unexpected plugin loader state")
'''
        environment = os.environ.copy()
        environment["HOME"] = str(home)
        environment["WORKSPACE_NAVIGATOR_BINDINGS"] = str(BINDINGS)
        environment["WORKSPACE_NAVIGATOR_EXPECT_ENABLED"] = "1" if expected_enabled else "0"
        return subprocess.run(
            [self.lua, "-e", lua_script],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_missing_shell_config_leaves_default_bindings_untouched(self):
        result = self.run_bindings(None)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unrelated_config_reference_does_not_enable_bindings(self):
        config = (
            '{\"description\":\"roubilibo.workspace-navigator\",'
            '\"plugins\":[{\"id\":\"roubilibo.workspace-navigator-extra\"}]}'
        )
        result = self.run_bindings(config)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_enabled_plugin_installs_its_bindings(self):
        config = '{\"plugins\":[{\"id\" : \"' + PLUGIN_ID + '\"}]}'
        result = self.run_bindings(config, expected_enabled=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
