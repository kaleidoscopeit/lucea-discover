"""Read an indexed ordinary file without following symlinks."""

import os
import stat
from pathlib import PurePosixPath

from app_errors import AppError


def open_regular(root, *paths):
    """Anchor each lookup to the previous descriptor to reject symlink swaps."""
    parts = []
    for value in paths:
        parsed = PurePosixPath(value)
        if parsed.is_absolute() or ".." in parsed.parts:
            raise AppError("PATH_INVALID")
        parts.extend(parsed.parts)
    if not parts:
        raise AppError("PATH_INVALID")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        if not stat.S_ISREG(os.fstat(file_fd).st_mode):
            os.close(file_fd)
            raise AppError("FILE_INVALID")
        return os.fdopen(file_fd, "rb")
    finally:
        os.close(fd)
