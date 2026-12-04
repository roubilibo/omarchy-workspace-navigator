import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


HELPER_PATH = Path(__file__).resolve().parents[1] / "bin/safe-config-file.py"
SPEC = importlib.util.spec_from_file_location("safe_config_file", HELPER_PATH)
safe_config_file = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(safe_config_file)


class SafeConfigFileTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.bindings = Path(self.temporary_directory.name) / "bindings.lua"

    def test_remove_loader_preserves_surrounding_bindings_and_backs_up(self):
        original = (
            "user binding before\n"
            + safe_config_file.LOADER_BLOCK
            + "\nuser binding after\n"
        )
        self.bindings.write_text(original, encoding="utf-8")

        with contextlib.redirect_stdout(io.StringIO()) as output:
            safe_config_file.remove_loader(self.bindings, 65536)

        self.assertEqual(output.getvalue().strip(), "changed")
        self.assertEqual(
            self.bindings.read_text(encoding="utf-8"),
            "user binding before\nuser binding after\n",
        )
        backups = list(self.bindings.parent.glob("bindings.lua.workspace-navigator-*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), original)

    def test_remove_loader_without_markers_is_idempotent(self):
        original = "user bindings only\n"
        self.bindings.write_text(original, encoding="utf-8")

        with contextlib.redirect_stdout(io.StringIO()) as output:
            safe_config_file.remove_loader(self.bindings, 65536)

        self.assertEqual(output.getvalue().strip(), "unchanged")
        self.assertEqual(self.bindings.read_text(encoding="utf-8"), original)
        self.assertEqual(list(self.bindings.parent.glob("*.bak")), [])

    def test_remove_loader_rejects_incomplete_markers_without_editing(self):
        original = safe_config_file.LOADER_BEGIN + "\npartial block\n"
        self.bindings.write_text(original, encoding="utf-8")

        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                safe_config_file.remove_loader(self.bindings, 65536)

        self.assertEqual(self.bindings.read_text(encoding="utf-8"), original)
        self.assertEqual(list(self.bindings.parent.glob("*.bak")), [])

    def test_sync_loader_remains_idempotent(self):
        original = "user binding\n"
        self.bindings.write_text(original, encoding="utf-8")

        with contextlib.redirect_stdout(io.StringIO()) as first_output:
            safe_config_file.sync_loader(self.bindings, 65536)
        with contextlib.redirect_stdout(io.StringIO()) as second_output:
            safe_config_file.sync_loader(self.bindings, 65536)

        self.assertEqual(first_output.getvalue().strip(), "changed")
        self.assertEqual(second_output.getvalue().strip(), "unchanged")
        written = self.bindings.read_text(encoding="utf-8")
        self.assertIn("user binding\n", written)
        self.assertEqual(written.count(safe_config_file.LOADER_BEGIN), 1)
        self.assertEqual(written.count(safe_config_file.LOADER_END), 1)

    def test_sync_loader_preserves_edit_saved_after_snapshot_check(self):
        original = "user binding\n"
        intervening_edit = "-- user saved while loader was updating\n"
        self.bindings.write_text(original, encoding="utf-8")
        make_backup = safe_config_file.make_loader_backup

        def save_after_snapshot_check(dir_fd, name):
            make_backup(dir_fd, name)
            with self.bindings.open("a", encoding="utf-8") as bindings_file:
                bindings_file.write(intervening_edit)

        with patch.object(safe_config_file, "make_loader_backup",
                          side_effect=save_after_snapshot_check):
            with contextlib.redirect_stderr(io.StringIO()) as errors:
                with self.assertRaises(SystemExit):
                    safe_config_file.sync_loader(self.bindings, 65536)

        self.assertEqual(
            self.bindings.read_text(encoding="utf-8"),
            original + intervening_edit,
        )
        self.assertNotIn(safe_config_file.LOADER_BEGIN,
                         self.bindings.read_text(encoding="utf-8"))
        self.assertIn("changed during update", errors.getvalue())

    def test_remove_loader_preserves_edit_saved_after_snapshot_check(self):
        original = (
            "user binding before\n"
            + safe_config_file.LOADER_BLOCK
            + "\nuser binding after\n"
        )
        intervening_edit = "-- user saved while loader was updating\n"
        self.bindings.write_text(original, encoding="utf-8")
        make_backup = safe_config_file.make_loader_backup

        def save_after_snapshot_check(dir_fd, name):
            make_backup(dir_fd, name)
            with self.bindings.open("a", encoding="utf-8") as bindings_file:
                bindings_file.write(intervening_edit)

        with patch.object(safe_config_file, "make_loader_backup",
                          side_effect=save_after_snapshot_check):
            with contextlib.redirect_stderr(io.StringIO()) as errors:
                with self.assertRaises(SystemExit):
                    safe_config_file.remove_loader(self.bindings, 65536)

        self.assertEqual(
            self.bindings.read_text(encoding="utf-8"),
            original + intervening_edit,
        )
        self.assertIn("changed during update", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
