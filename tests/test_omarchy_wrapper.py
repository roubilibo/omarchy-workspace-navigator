import contextlib
import errno
import importlib.machinery
import importlib.util
import io
import os
import shutil
import stat
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch


ROOT = Path(__file__).resolve().parents[1]
WRAPPER_PATH = ROOT / "bin/omarchy"
HELPER_PATH = ROOT / "bin/safe-config-file.py"
LOADER = importlib.machinery.SourceFileLoader("workspace_navigator_omarchy", str(WRAPPER_PATH))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
wrapper = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(wrapper)


class OmarchyWrapperTests(unittest.TestCase):
    def test_remove_for_another_plugin_is_forwarded_unchanged(self):
        with patch.object(wrapper.os, "execv") as execv:
            wrapper.main(["plugin", "remove", "another.plugin", "--yes"])

        execv.assert_called_once_with(
            wrapper.OMARCHY,
            [str(wrapper.OMARCHY), "plugin", "remove", "another.plugin", "--yes"],
        )

    def test_enable_prepares_loader_before_command_then_reloads(self):
        manager = Mock()
        loader_helper = Mock(return_value=subprocess.CompletedProcess([], 0, "changed\n", ""))
        command = Mock(return_value=subprocess.CompletedProcess([], 0))
        reload_hyprland = Mock(return_value=True)
        manager.attach_mock(loader_helper, "loader")
        manager.attach_mock(command, "command")
        manager.attach_mock(reload_hyprland, "reload")

        with patch.object(wrapper, "run_loader_helper", loader_helper), \
                patch.object(wrapper.subprocess, "run", command), \
                patch.object(wrapper, "reload_hyprland", reload_hyprland):
            result = wrapper.run_plugin_enable_disable(
                "enable", ["plugin", "enable", wrapper.PLUGIN_ID]
            )

        self.assertEqual(result, 0)
        self.assertEqual(
            manager.mock_calls,
            [
                call.loader(wrapper.SAFE_CONFIG_HELPER, "sync-loader"),
                call.command([str(wrapper.OMARCHY), "plugin", "enable", wrapper.PLUGIN_ID],
                             check=False),
                call.reload(),
            ],
        )

    def test_disable_reloads_without_rewriting_loader(self):
        command = Mock(return_value=subprocess.CompletedProcess([], 0))
        reload_hyprland = Mock(return_value=True)
        with patch.object(wrapper, "run_loader_helper") as loader_helper, \
                patch.object(wrapper.subprocess, "run", command), \
                patch.object(wrapper, "reload_hyprland", reload_hyprland):
            result = wrapper.run_plugin_enable_disable(
                "disable", ["plugin", "disable", wrapper.PLUGIN_ID]
            )

        self.assertEqual(result, 0)
        loader_helper.assert_not_called()
        command.assert_called_once_with(
            [str(wrapper.OMARCHY), "plugin", "disable", wrapper.PLUGIN_ID],
            check=False,
        )
        reload_hyprland.assert_called_once_with()

    def test_update_reloads_the_installed_lua_bindings(self):
        command = Mock(return_value=subprocess.CompletedProcess([], 0))
        reload_hyprland = Mock(return_value=True)
        with patch.object(wrapper, "run_loader_helper") as loader_helper, \
                patch.object(wrapper.subprocess, "run", command), \
                patch.object(wrapper, "reload_hyprland", reload_hyprland):
            result = wrapper.run_plugin_enable_disable(
                "update", ["plugin", "update", wrapper.PLUGIN_ID]
            )

        self.assertEqual(result, 0)
        loader_helper.assert_not_called()
        command.assert_called_once_with(
            [str(wrapper.OMARCHY), "plugin", "update", wrapper.PLUGIN_ID],
            check=False,
        )
        reload_hyprland.assert_called_once_with()

    def test_failed_enable_rolls_back_a_new_loader_without_reloading(self):
        loader_helper = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "changed\n", ""),
            subprocess.CompletedProcess([], 0, "changed\n", ""),
        ])
        command = Mock(return_value=subprocess.CompletedProcess([], 7))
        with patch.object(wrapper, "run_loader_helper", loader_helper), \
                patch.object(wrapper.subprocess, "run", command), \
                patch.object(wrapper, "reload_hyprland") as reload_hyprland:
            result = wrapper.run_plugin_enable_disable(
                "enable", ["plugin", "enable", wrapper.PLUGIN_ID]
            )

        self.assertEqual(result, 7)
        self.assertEqual(
            [entry.args[1] for entry in loader_helper.call_args_list],
            ["sync-loader", "remove-loader"],
        )
        reload_hyprland.assert_not_called()

    def test_remove_deletes_loader_after_plugin_directory_is_gone(self):
        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            plugin_directory = temporary_path / wrapper.PLUGIN_ID
            helper_source = plugin_directory / "bin/safe-config-file.py"
            helper_source.parent.mkdir(parents=True)
            shutil.copyfile(HELPER_PATH, helper_source)

            bindings = temporary_path / "bindings.lua"
            original = (
                "before\n"
                + "-- BEGIN " + wrapper.PLUGIN_ID + " managed keybindings\n"
                + "managed block\n"
                + "-- END " + wrapper.PLUGIN_ID + " managed keybindings\n"
                + "after\n"
            )
            bindings.write_text(original, encoding="utf-8")
            wrapper_directory = temporary_path / "local/bin"
            wrapper_directory.mkdir(parents=True)
            installed_wrapper = wrapper_directory / "omarchy"
            installed_wrapper.write_text("wrapper\n", encoding="utf-8")
            cleanup_helper = wrapper_directory / ".workspace-navigator-cleanup.py"
            menu = temporary_path / "omarchy-menu.jsonc"
            menu.write_text(
                "{\n"
                '  "setup.workspace-navigator": '
                '{"action":"omarchy-shell roubilibo.workspace-navigator settings"},\n'
                '  "user.entry": true\n'
                "}\n",
                encoding="utf-8",
            )

            real_run = subprocess.run

            def remove_plugin(command, **kwargs):
                if command[0] == str(wrapper.PLUGIN_REMOVE):
                    shutil.rmtree(plugin_directory)
                    return subprocess.CompletedProcess(command, 0)
                return real_run(command, **kwargs)

            with patch.object(wrapper, "PLUGIN_DIR", plugin_directory), \
                    patch.object(wrapper, "SAFE_CONFIG_HELPER", helper_source), \
                    patch.object(wrapper, "INSTALLED_WRAPPER", installed_wrapper), \
                    patch.object(wrapper, "CLEANUP_HELPER", cleanup_helper), \
                    patch.object(wrapper, "HYPR_BINDINGS_FILE", bindings), \
                    patch.object(wrapper, "MENU_FILE", menu), \
                    patch.object(wrapper, "PLUGIN_REMOVE", Path("/fake/omarchy-plugin-remove")), \
                    patch.object(wrapper, "remove_installed_wrapper"), \
                    patch.object(wrapper, "reload_hyprland", return_value=True), \
                    patch.object(wrapper.subprocess, "run", side_effect=remove_plugin):
                result = wrapper.run_plugin_remove(
                    ["plugin", "remove", wrapper.PLUGIN_ID, "--yes"]
                )

            self.assertEqual(result, 0)
            self.assertFalse(plugin_directory.exists())
            self.assertEqual(bindings.read_text(encoding="utf-8"), "before\nafter\n")
            self.assertNotIn("setup.workspace-navigator",
                             menu.read_text(encoding="utf-8"))
            self.assertFalse(cleanup_helper.exists())

    def test_failed_cleanup_keeps_wrapper_and_retries_without_plugin_dir(self):
        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            plugin_directory = temporary_path / wrapper.PLUGIN_ID
            helper_source = plugin_directory / "bin/safe-config-file.py"
            helper_source.parent.mkdir(parents=True)
            shutil.copyfile(HELPER_PATH, helper_source)
            wrapper_directory = temporary_path / "local/bin"
            wrapper_directory.mkdir(parents=True)
            installed_wrapper = wrapper_directory / "omarchy"
            installed_wrapper.write_text("wrapper\n", encoding="utf-8")
            cleanup_helper = wrapper_directory / ".workspace-navigator-cleanup.py"
            bindings = temporary_path / "bindings.lua"
            menu = temporary_path / "omarchy-menu.jsonc"

            remove_calls = []

            def remove_plugin(command, **kwargs):
                remove_calls.append(command)
                shutil.rmtree(plugin_directory)
                return subprocess.CompletedProcess(command, 0)

            loader_results = [
                subprocess.CompletedProcess([], 1, "", "cleanup failed"),
                subprocess.CompletedProcess([], 0, "unchanged\n", ""),
            ]
            loader_cleanup = Mock(side_effect=loader_results)
            menu_cleanup = Mock()

            with patch.object(wrapper, "PLUGIN_DIR", plugin_directory), \
                    patch.object(wrapper, "SAFE_CONFIG_HELPER", helper_source), \
                    patch.object(wrapper, "INSTALLED_WRAPPER", installed_wrapper), \
                    patch.object(wrapper, "CLEANUP_HELPER", cleanup_helper), \
                    patch.object(wrapper, "HYPR_BINDINGS_FILE", bindings), \
                    patch.object(wrapper, "MENU_FILE", menu), \
                    patch.object(wrapper, "PLUGIN_REMOVE", Path("/fake/omarchy-plugin-remove")), \
                    patch.object(wrapper, "__file__", str(installed_wrapper)), \
                    patch.object(wrapper, "run_loader_helper", loader_cleanup), \
                    patch.object(wrapper, "remove_setup_entry", menu_cleanup), \
                    patch.object(wrapper, "reload_hyprland", return_value=True), \
                    patch.object(wrapper.subprocess, "run", side_effect=remove_plugin):
                with contextlib.redirect_stderr(io.StringIO()):
                    first_result = wrapper.run_plugin_remove(
                        ["plugin", "remove", wrapper.PLUGIN_ID, "--yes"]
                    )
                self.assertEqual(first_result, 1)
                self.assertFalse(plugin_directory.exists())
                self.assertTrue(installed_wrapper.exists())
                self.assertTrue(cleanup_helper.exists())

                with contextlib.redirect_stderr(io.StringIO()):
                    retry_result = wrapper.run_plugin_remove(
                        ["plugin", "remove", wrapper.PLUGIN_ID, "--yes"]
                    )

            self.assertEqual(retry_result, 0)
            self.assertEqual(len(remove_calls), 1)
            self.assertEqual(loader_cleanup.call_count, 2)
            self.assertEqual(menu_cleanup.call_count, 2)
            self.assertFalse(installed_wrapper.exists())
            self.assertFalse(cleanup_helper.exists())

    def test_remove_setup_entry_preserves_acl_for_large_shared_menu(self):
        with tempfile.TemporaryDirectory() as temporary:
            menu_path = Path(temporary) / "omarchy-menu.jsonc"
            padding = "x" * 70000
            original = (
                "{\n"
                '  "setup.workspace-navigator": '
                '{"action":"omarchy-shell roubilibo.workspace-navigator settings"},\n'
                '  "user.entry": true,\n'
                f'  "user.padding": "{padding}"\n'
                "}\n"
            )
            menu_path.write_text(original, encoding="utf-8")
            menu_path.chmod(0o640)
            acl = struct.pack("<I", 2) + b"".join(
                struct.pack("<HHI", *entry) for entry in [
                    (0x01, 6, 0xFFFFFFFF),
                    (0x02, 4, os.getuid() + 1000),
                    (0x04, 4, 0xFFFFFFFF),
                    (0x10, 4, 0xFFFFFFFF),
                    (0x20, 4, 0xFFFFFFFF),
                ]
            )
            try:
                os.setxattr(menu_path, "system.posix_acl_access", acl)
            except OSError as error:
                if error.errno in (errno.ENOTSUP, errno.EOPNOTSUPP):
                    self.skipTest("filesystem does not support POSIX ACL xattrs")
                raise
            menu_path.parent.chmod(0o755)
            before = menu_path.stat()
            before_acl = os.getxattr(menu_path, "system.posix_acl_access")

            with patch.object(wrapper, "MENU_FILE", menu_path):
                wrapper.remove_setup_entry(HELPER_PATH)

            updated = menu_path.read_text(encoding="utf-8")
            after = menu_path.stat()
            self.assertNotIn("setup.workspace-navigator", updated)
            self.assertIn('"user.entry": true', updated)
            self.assertIn(padding, updated)
            self.assertEqual((after.st_uid, after.st_gid, after.st_mode & 0o7777),
                             (before.st_uid, before.st_gid, before.st_mode & 0o7777))
            self.assertEqual(
                os.getxattr(menu_path, "system.posix_acl_access"), before_acl
            )

    def test_menu_jsonc_validator_accepts_comments_and_trailing_commas(self):
        wrapper.validate_menu_jsonc(
            '{\n  "url": "https://example.test", // comment\n'
            '  "enabled": true,\n}\n'
        )

    def test_remove_setup_entry_rejects_invalid_generated_jsonc(self):
        with tempfile.TemporaryDirectory() as temporary:
            menu_path = Path(temporary) / "omarchy-menu.jsonc"
            original = (
                "{\n"
                '  "setup.workspace-navigator": '
                '{"action":"omarchy-shell roubilibo.workspace-navigator settings"}\n'
                "}\n"
            )
            menu_path.write_text(original, encoding="utf-8")

            with patch.object(wrapper, "MENU_FILE", menu_path), \
                    patch.object(wrapper, "remove_previous_comma",
                                 return_value="{\n invalid\n}"), \
                    patch.object(wrapper, "write_menu_snapshot") as write_snapshot:
                with self.assertRaisesRegex(ValueError, "invalid JSONC"):
                    wrapper.remove_setup_entry(HELPER_PATH)

            write_snapshot.assert_not_called()
            self.assertEqual(menu_path.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
