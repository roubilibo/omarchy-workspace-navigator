import contextlib
import errno
import importlib.util
import io
import json
import os
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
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

    def test_sync_loader_creates_missing_bindings_file(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            safe_config_file.sync_loader(self.bindings, 65536)

        self.assertEqual(output.getvalue().strip(), "changed")
        self.assertIn(safe_config_file.LOADER_BEGIN,
                      self.bindings.read_text(encoding="utf-8"))
        self.assertEqual(stat.S_IMODE(self.bindings.stat().st_mode), 0o600)

    def test_sync_loader_preserves_edit_saved_after_snapshot_check(self):
        original = "user binding\n"
        intervening_edit = "-- user saved while loader was updating\n"
        self.bindings.write_text(original, encoding="utf-8")
        make_backup = safe_config_file.make_loader_backup

        def save_after_snapshot_check(dir_fd, name, snapshot, limit):
            make_backup(dir_fd, name, snapshot, limit)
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
        backups = list(self.bindings.parent.glob("bindings.lua.workspace-navigator-*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), original)

    def test_remove_loader_preserves_edit_saved_after_snapshot_check(self):
        original = (
            "user binding before\n"
            + safe_config_file.LOADER_BLOCK
            + "\nuser binding after\n"
        )
        intervening_edit = "-- user saved while loader was updating\n"
        self.bindings.write_text(original, encoding="utf-8")
        make_backup = safe_config_file.make_loader_backup

        def save_after_snapshot_check(dir_fd, name, snapshot, limit):
            make_backup(dir_fd, name, snapshot, limit)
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
        backups = list(self.bindings.parent.glob("bindings.lua.workspace-navigator-*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), original)

    def test_atomic_write_preserves_owner_group_and_mode(self):
        self.bindings.write_text("original\n", encoding="utf-8")
        self.bindings.chmod(0o640)
        before = self.bindings.stat()

        safe_config_file.atomic_write(self.bindings, 65536, "updated\n")

        after = self.bindings.stat()
        self.assertEqual((after.st_uid, after.st_gid, after.st_mode & 0o7777),
                         (before.st_uid, before.st_gid, before.st_mode & 0o7777))
        self.assertEqual(self.bindings.read_text(encoding="utf-8"), "updated\n")

    def test_snapshot_detects_metadata_change_with_same_content_and_mode(self):
        self.bindings.write_text("original\n", encoding="utf-8")
        dir_fd, name, data, info, access_acl = safe_config_file.read_bytes(
            self.bindings, 65536
        )
        try:
            original_mode = stat.S_IMODE(info.st_mode)
            self.bindings.chmod(original_mode ^ 0o100)
            self.bindings.chmod(original_mode)
            latest = safe_config_file.read_snapshot_at(dir_fd, name, 65536)
        finally:
            os.close(dir_fd)

        self.assertEqual(latest[1:], (data, access_acl))
        self.assertEqual(stat.S_IMODE(latest[0].st_mode), original_mode)
        self.assertNotEqual(latest[0].st_ctime_ns, info.st_ctime_ns)
        self.assertFalse(
            safe_config_file.snapshots_match(latest, (info, data, access_acl))
        )

    def test_atomic_write_copies_access_acl_to_replacement(self):
        self.bindings.write_text("original\n", encoding="utf-8")
        entries = [
            (0x01, 6, 0xFFFFFFFF),
            (0x02, 4, os.getuid() + 1000),
            (0x04, 4, 0xFFFFFFFF),
            (0x10, 4, 0xFFFFFFFF),
            (0x20, 4, 0xFFFFFFFF),
        ]
        acl = struct.pack("<I", 2) + b"".join(
            struct.pack("<HHI", *entry) for entry in entries
        )
        try:
            os.setxattr(self.bindings, safe_config_file.ACCESS_ACL_XATTR, acl)
            default_acl = struct.pack("<I", 2) + b"".join(
                struct.pack("<HHI", *entry) for entry in [
                    (0x01, 7, 0xFFFFFFFF),
                    (0x02, 4, os.getuid() + 1000),
                    (0x04, 4, 0xFFFFFFFF),
                    (0x10, 4, 0xFFFFFFFF),
                    (0x20, 4, 0xFFFFFFFF),
                ]
            )
            os.setxattr(self.bindings.parent, "system.posix_acl_default", default_acl)
        except OSError as error:
            if error.errno in (errno.ENOTSUP, errno.EOPNOTSUPP):
                self.skipTest("filesystem does not support POSIX ACL xattrs")
            raise
        before_acl = os.getxattr(self.bindings, safe_config_file.ACCESS_ACL_XATTR)
        before = self.bindings.stat()
        self.bindings.parent.chmod(0o755)
        original_exchange = safe_config_file.exchange_paths
        staged_metadata = {}

        def verify_private_staging(staging_fd, source, target_fd, target):
            staging_info = os.fstat(staging_fd)
            staging_acl = os.getxattr(staging_fd, safe_config_file.ACCESS_ACL_XATTR)
            staged_fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW,
                                dir_fd=staging_fd)
            try:
                staged_acl = os.getxattr(staged_fd, safe_config_file.ACCESS_ACL_XATTR)
                staged_mode = stat.S_IMODE(os.fstat(staged_fd).st_mode)
            finally:
                os.close(staged_fd)
            staged_metadata.update(
                directory_mode=stat.S_IMODE(staging_info.st_mode),
                directory_acl=staging_acl,
                file_mode=staged_mode,
                acl=staged_acl,
            )
            return original_exchange(staging_fd, source, target_fd, target)

        with patch.object(safe_config_file, "exchange_paths",
                          side_effect=verify_private_staging):
            safe_config_file.atomic_write(self.bindings, 65536, "updated\n")

        self.assertEqual(staged_metadata["directory_mode"], 0o700)
        staging_acl_entries = [
            struct.unpack_from("<HHI", staged_metadata["directory_acl"], offset)
            for offset in range(4, len(staged_metadata["directory_acl"]), 8)
        ]
        self.assertEqual(next(entry[1] for entry in staging_acl_entries
                              if entry[0] == 0x10), 0)
        self.assertEqual(next(entry[1] for entry in staging_acl_entries
                              if entry[0] == 0x20), 0)
        self.assertEqual(staged_metadata["file_mode"], stat.S_IMODE(before.st_mode))
        self.assertEqual(staged_metadata["acl"], before_acl)
        self.assertEqual(
            os.getxattr(self.bindings, safe_config_file.ACCESS_ACL_XATTR),
            before_acl,
        )

    def read_menu_snapshot(self):
        result = subprocess.run(
            [sys.executable, str(HELPER_PATH), "read-snapshot",
             str(self.bindings), "1048576"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def write_menu_snapshot(self, revision, content):
        command = [sys.executable, str(HELPER_PATH), "write-snapshot",
                   str(self.bindings), "1048576", revision]
        self.assertNotIn(content, command)
        return subprocess.run(
            command,
            input=(json.dumps(content, ensure_ascii=False) + "\n").encode("utf-8"),
            capture_output=True,
            check=False,
        )

    def test_write_snapshot_reads_menu_from_stdin(self):
        self.bindings.write_text("{\n  \"user\": true\n}\n", encoding="utf-8")
        snapshot = self.read_menu_snapshot()
        updated = "{\n  \"user\": true,\n  \"label\": \"Ruang kerja\"\n}\n"

        result = self.write_menu_snapshot(snapshot["revision"], updated)

        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
        self.assertEqual(self.bindings.read_text(encoding="utf-8"), updated)

    def test_write_snapshot_rejects_menu_edit_since_read(self):
        original = "{\n  \"user\": true\n}\n"
        self.bindings.write_text(original, encoding="utf-8")
        snapshot = self.read_menu_snapshot()
        intervening_edit = "// saved by user\n" + original
        self.bindings.write_text(intervening_edit, encoding="utf-8")

        result = self.write_menu_snapshot(
            snapshot["revision"], "{\n  \"plugin\": true\n}\n"
        )

        self.assertEqual(result.returncode, 4, result.stderr.decode("utf-8"))
        self.assertEqual(self.bindings.read_text(encoding="utf-8"), intervening_edit)

    def test_write_snapshot_preserves_edit_during_atomic_write(self):
        original = "{\n  \"user\": true\n}\n"
        self.bindings.write_text(original, encoding="utf-8")
        snapshot = self.read_menu_snapshot()
        intervening_edit = "// saved during atomic write\n"
        real_fsync = os.fsync
        saved = False
        stdin = SimpleNamespace(buffer=io.BytesIO(
            (json.dumps("replacement\n") + "\n").encode("utf-8")
        ))

        def save_before_replace(fd):
            nonlocal saved
            real_fsync(fd)
            if not saved:
                with self.bindings.open("a", encoding="utf-8") as bindings_file:
                    bindings_file.write(intervening_edit)
                saved = True

        with patch.object(safe_config_file.sys, "stdin", stdin), \
                patch.object(safe_config_file.os, "fsync", side_effect=save_before_replace):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    safe_config_file.write_snapshot(
                        self.bindings, 65536, snapshot["revision"]
                    )

        self.assertEqual(result.exception.code, 4)
        self.assertEqual(
            self.bindings.read_text(encoding="utf-8"),
            original + intervening_edit,
        )

    def test_write_snapshot_preserves_edit_between_check_and_exchange(self):
        original = "{\n  \"user\": true\n}\n"
        self.bindings.write_text(original, encoding="utf-8")
        snapshot = self.read_menu_snapshot()
        intervening_edit = "// saved at the exchange boundary\n"
        real_exchange = safe_config_file.exchange_paths
        saved = False
        stdin = SimpleNamespace(buffer=io.BytesIO(
            (json.dumps("replacement\n") + "\n").encode("utf-8")
        ))

        def save_before_exchange(source_dir_fd, source_name,
                                 target_dir_fd, target_name):
            nonlocal saved
            if not saved:
                with self.bindings.open("a", encoding="utf-8") as bindings_file:
                    bindings_file.write(intervening_edit)
                saved = True
            return real_exchange(source_dir_fd, source_name,
                                 target_dir_fd, target_name)

        with patch.object(safe_config_file.sys, "stdin", stdin), \
                patch.object(safe_config_file, "exchange_paths",
                             side_effect=save_before_exchange):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    safe_config_file.write_snapshot(
                        self.bindings, 65536, snapshot["revision"]
                    )

        self.assertEqual(result.exception.code, 4)
        self.assertEqual(
            self.bindings.read_text(encoding="utf-8"),
            original + intervening_edit,
        )

    def test_write_snapshot_preserves_symlink_created_at_exchange_boundary(self):
        original = "{\n  \"user\": true\n}\n"
        self.bindings.write_text(original, encoding="utf-8")
        external = Path(self.temporary_directory.name) / "external.json"
        external.write_text("external data\n", encoding="utf-8")
        snapshot = self.read_menu_snapshot()
        real_exchange = safe_config_file.exchange_paths
        switched = False
        stdin = SimpleNamespace(buffer=io.BytesIO(
            (json.dumps("replacement\n") + "\n").encode("utf-8")
        ))

        def replace_with_symlink(source_dir_fd, source_name,
                                 target_dir_fd, target_name):
            nonlocal switched
            if not switched:
                self.bindings.unlink()
                self.bindings.symlink_to(external)
                switched = True
            return real_exchange(source_dir_fd, source_name,
                                 target_dir_fd, target_name)

        with patch.object(safe_config_file.sys, "stdin", stdin), \
                patch.object(safe_config_file, "exchange_paths",
                             side_effect=replace_with_symlink):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    safe_config_file.write_snapshot(
                        self.bindings, 65536, snapshot["revision"]
                    )

        self.assertEqual(result.exception.code, 4)
        self.assertTrue(self.bindings.is_symlink())
        self.assertEqual(external.read_text(encoding="utf-8"), "external data\n")


if __name__ == "__main__":
    unittest.main()
