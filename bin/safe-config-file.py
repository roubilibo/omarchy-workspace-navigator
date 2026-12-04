#!/usr/bin/env python3
"""Safely read or atomically replace a small per-user config file."""

import errno
import hashlib
import json
import os
import re
import secrets
import stat
import sys
import time


PLUGIN_ID = "roubilibo.workspace-navigator"
NO_EXPECTED_SNAPSHOT = object()
LOADER_BEGIN = "-- BEGIN " + PLUGIN_ID + " managed keybindings"
LOADER_END = "-- END " + PLUGIN_ID + " managed keybindings"
LOADER_BLOCK = "\n".join((
    LOADER_BEGIN,
    "do",
    '  local navigator = os.getenv("HOME") .. "/.config/omarchy/plugins/'
    + PLUGIN_ID + '/hypr/workspace-navigator.lua"',
    '  local file = io.open(navigator, "r")',
    "  if file then",
    "    file:close()",
    "    pcall(dofile, navigator)",
    "  end",
    "end",
    LOADER_END,
))
ACCESS_ACL_XATTR = "system.posix_acl_access"


def fail(message):
    print("workspace navigator: " + message, file=sys.stderr)
    raise SystemExit(1)


def open_directory(path, create=False):
    path = os.path.abspath(path)
    if not os.path.isabs(path):
        fail("configuration path must be absolute")
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for component in path.split("/"):
            if not component:
                continue
            if component in (".", ".."):
                fail("invalid directory component")
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            try:
                child = os.open(component, flags, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                os.mkdir(component, 0o700, dir_fd=fd)
                child = os.open(component, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def split_target(path, create_parent=False):
    path = os.path.abspath(path)
    parent, name = os.path.split(path)
    if not name or name in (".", ".."):
        fail("invalid configuration filename")
    return open_directory(parent, create_parent), name


def stat_snapshot(info):
    # Creating the recoverable hard-link backup changes ctime and link count
    # without changing the file being edited; compare its data and ACL below.
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_uid,
        info.st_gid,
        info.st_size,
        info.st_mtime_ns,
    )


def read_access_acl(fd):
    try:
        return os.getxattr(fd, ACCESS_ACL_XATTR)
    except OSError as error:
        unsupported = {errno.ENODATA, errno.ENOTSUP, errno.EOPNOTSUPP}
        if error.errno in unsupported:
            return None
        raise


def restore_access_acl(fd, access_acl):
    try:
        if access_acl is None:
            os.removexattr(fd, ACCESS_ACL_XATTR)
        else:
            os.setxattr(fd, ACCESS_ACL_XATTR, access_acl)
    except OSError as error:
        unsupported = {errno.ENODATA, errno.ENOTSUP, errno.EOPNOTSUPP}
        if error.errno not in unsupported or access_acl is not None:
            raise


def read_fd(fd, limit):
    chunks = []
    remaining = limit + 1
    while remaining:
        chunk = os.read(fd, min(remaining, 8192))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    data = b"".join(chunks)
    if len(data) > limit:
        fail("configuration file exceeds size limit")
    return data


def snapshots_match(left, right):
    left_info, left_data, left_acl = left
    right_info, right_data, right_acl = right
    if left_info is None or right_info is None:
        return left_info is None and right_info is None
    return (stat_snapshot(left_info) == stat_snapshot(right_info)
            and left_data == right_data and left_acl == right_acl)


def read_snapshot_at(dir_fd, name, limit, missing_ok=False):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    try:
        fd = os.open(name, flags, dir_fd=dir_fd)
    except FileNotFoundError:
        if missing_ok:
            return None, b"", None
        raise
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            fail("configuration path is not a regular file")
        if info.st_size > limit:
            fail("configuration file exceeds size limit")
        data = read_fd(fd, limit)
        access_acl = read_access_acl(fd)
        latest = os.fstat(fd)
        if stat_snapshot(latest) != stat_snapshot(info):
            fail("configuration file changed during read; retry after saving edits")
        return info, data, access_acl
    finally:
        os.close(fd)


def verify_unchanged_file(dir_fd, name, expected_snapshot, limit, conflict_exit_code=1):
    latest_snapshot = read_snapshot_at(dir_fd, name, limit, missing_ok=True)
    if not snapshots_match(latest_snapshot, expected_snapshot):
        if conflict_exit_code == 4:
            print("workspace navigator: configuration changed since it was read",
                  file=sys.stderr)
            raise SystemExit(conflict_exit_code)
        fail("configuration file changed during update; retry after saving edits")


def atomic_write(path, limit, content, expected_snapshot=NO_EXPECTED_SNAPSHOT,
                 conflict_exit_code=1):
    data = content.encode("utf-8")
    if len(data) > limit:
        fail("configuration data exceeds size limit")
    dir_fd, name = split_target(path, create_parent=True)
    temporary = ".workspace-navigator-" + secrets.token_hex(12) + ".tmp"
    fd = None
    try:
        current_snapshot = read_snapshot_at(dir_fd, name, limit, missing_ok=True)
        current, _current_data, current_acl = current_snapshot
        mode = stat.S_IMODE(current.st_mode) if current is not None else 0o600
        fd = os.open(temporary,
                     os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                     mode, dir_fd=dir_fd)
        if current is not None:
            os.fchown(fd, current.st_uid, current.st_gid)
        os.fchmod(fd, mode)
        if current is not None:
            restore_access_acl(fd, current_acl)
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                fail("could not finish writing configuration file")
            view = view[written:]
        os.fsync(fd)
        os.close(fd)
        fd = None

        snapshot_to_preserve = (current_snapshot if expected_snapshot is NO_EXPECTED_SNAPSHOT
                                else expected_snapshot)
        verify_unchanged_file(dir_fd, name, snapshot_to_preserve, limit,
                              conflict_exit_code)
        if snapshot_to_preserve[0] is None:
            try:
                os.link(temporary, name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd,
                        follow_symlinks=False)
            except FileExistsError:
                fail("configuration path appeared during write")
            os.unlink(temporary, dir_fd=dir_fd)
        else:
            os.replace(temporary, name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
        os.fsync(dir_fd)
    finally:
        if fd is not None:
            os.close(fd)
        try:
            os.unlink(temporary, dir_fd=dir_fd)
        except FileNotFoundError:
            pass
        os.close(dir_fd)


def read_file(path, limit):
    dir_fd, _name, data, _info, _access_acl = read_bytes(path, limit)
    try:
        sys.stdout.buffer.write(data)
    finally:
        os.close(dir_fd)


def read_bytes(path, limit):
    dir_fd, name = split_target(path)
    try:
        info, data, access_acl = read_snapshot_at(dir_fd, name, limit)
        return dir_fd, name, data, info, access_acl
    except BaseException:
        os.close(dir_fd)
        raise


def make_loader_backup(dir_fd, name):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = name + ".workspace-navigator-" + stamp + ".bak"
    for suffix in range(100):
        backup = base if suffix == 0 else base[:-4] + "-" + str(suffix) + ".bak"
        try:
            os.link(name, backup, src_dir_fd=dir_fd, dst_dir_fd=dir_fd,
                    follow_symlinks=False)
            return
        except FileExistsError:
            continue
    fail("could not create a unique bindings backup")


def managed_loader_span(text):
    marker = re.compile(r"^\s*(?:--\s*)*(-- (?:BEGIN|END) "
                        + re.escape(PLUGIN_ID)
                        + r" managed keybindings)\s*$", re.MULTILINE)
    found = list(marker.finditer(text))
    if len(found) not in (0, 2):
        fail("incomplete or duplicate managed keybinding markers")
    if not found:
        return None
    if (not found[0].group(1).startswith(LOADER_BEGIN)
            or not found[1].group(1).startswith(LOADER_END)):
        fail("managed keybinding markers are out of order")

    start = text.rfind("\n", 0, found[0].start()) + 1
    end = text.find("\n", found[1].end())
    if end < 0:
        end = len(text)
    else:
        end += 1
    return start, end


def sync_loader(path, limit):
    try:
        dir_fd, name, data, info, access_acl = read_bytes(path, limit)
        existed = True
    except FileNotFoundError:
        dir_fd, name = split_target(path, create_parent=True)
        data = b""
        info = None
        existed = False

    try:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            fail("bindings file is not valid UTF-8")

        span = managed_loader_span(text)
        if span:
            start, end = span
            updated = text[:start] + LOADER_BLOCK + "\n" + text[end:]
        else:
            separator = "" if not text or text.endswith("\n") else "\n"
            updated = text + separator + LOADER_BLOCK + "\n"

        if updated == text:
            print("unchanged")
            return

        # Refuse to overwrite a file that changed while the block was built.
        if existed:
            verify_unchanged_file(dir_fd, name, (info, data, access_acl), limit)

        # Preserve an exact, recoverable copy before replacing an existing
        # config. The hard link cannot follow a symlink and keeps its mode/data.
        if existed:
            make_loader_backup(dir_fd, name)

        atomic_write(path, limit, updated,
                     expected_snapshot=(info, data, access_acl))
        print("changed")
    finally:
        os.close(dir_fd)


def remove_loader(path, limit):
    try:
        dir_fd, name, data, info, access_acl = read_bytes(path, limit)
    except FileNotFoundError:
        print("unchanged")
        return

    try:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            fail("bindings file is not valid UTF-8")

        span = managed_loader_span(text)
        if not span:
            print("unchanged")
            return
        start, end = span
        updated = text[:start] + text[end:]
        if updated == text:
            print("unchanged")
            return

        verify_unchanged_file(dir_fd, name, (info, data, access_acl), limit)
        make_loader_backup(dir_fd, name)
        atomic_write(path, limit, updated,
                     expected_snapshot=(info, data, access_acl))
        print("changed")
    finally:
        os.close(dir_fd)


def snapshot_revision(snapshot):
    info, data, access_acl = snapshot
    if info is None:
        return "missing"
    fields = [
        stat_snapshot(info),
        hashlib.sha256(data).hexdigest(),
        hashlib.sha256(access_acl).hexdigest() if access_acl is not None else None,
    ]
    encoded = json.dumps(fields, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def read_snapshot(path, limit):
    dir_fd, name, data, info, access_acl = read_bytes(path, limit)
    try:
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError:
            fail("configuration file is not valid UTF-8")
        snapshot = (info, data, access_acl)
        result = {"content": content, "revision": snapshot_revision(snapshot)}
        sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    finally:
        os.close(dir_fd)


def read_stdin_json_text(limit):
    wire = sys.stdin.buffer.readline(limit * 6 + 3)
    if not wire.endswith(b"\n"):
        fail("configuration input exceeds size limit or is incomplete")
    try:
        content = json.loads(wire.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        fail("configuration input is not valid JSON text")
    if not isinstance(content, str):
        fail("configuration input must be a JSON string")
    if len(content.encode("utf-8")) > limit:
        fail("configuration data exceeds size limit")
    return content


def write_snapshot(path, limit, expected_revision):
    content = read_stdin_json_text(limit)
    dir_fd, name = split_target(path, create_parent=True)
    try:
        current_snapshot = read_snapshot_at(dir_fd, name, limit, missing_ok=True)
    finally:
        os.close(dir_fd)

    if snapshot_revision(current_snapshot) != expected_revision:
        print("workspace navigator: configuration changed since it was read",
              file=sys.stderr)
        raise SystemExit(4)

    atomic_write(path, limit, content, expected_snapshot=current_snapshot,
                 conflict_exit_code=4)


def main():
    if len(sys.argv) < 4:
        fail("usage: safe-config-file.py read|read-snapshot|write|write-snapshot|sync-loader|remove-loader PATH LIMIT [REVISION]")
    operation, path, limit_text = sys.argv[1:4]
    try:
        limit = int(limit_text)
    except ValueError:
        fail("invalid size limit")
    if limit <= 0 or limit > 65536:
        fail("size limit is out of range")
    if operation == "read" and len(sys.argv) == 4:
        read_file(path, limit)
    elif operation == "read-snapshot" and len(sys.argv) == 4:
        read_snapshot(path, limit)
    elif operation == "write" and len(sys.argv) == 5:
        atomic_write(path, limit, sys.argv[4])
    elif operation == "write-snapshot" and len(sys.argv) == 5:
        write_snapshot(path, limit, sys.argv[4])
    elif operation == "sync-loader" and len(sys.argv) == 4:
        sync_loader(path, limit)
    elif operation == "remove-loader" and len(sys.argv) == 4:
        remove_loader(path, limit)
    else:
        fail("invalid operation")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError:
        raise SystemExit(3)
    except OSError as error:
        fail(str(error))
