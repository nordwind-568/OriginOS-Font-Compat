"""Safe destination checks and publication of completed files."""

import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile


def check_destination(destination: Path, sources: Sequence[Path], overwrite: bool) -> None:
    if os.name == "nt" and ":" in destination.name:
        raise ValueError(f"Output must be a regular Windows filename: {destination}")
    if destination.is_symlink():
        raise ValueError(f"Output path is a symbolic link: {destination}")
    resolved = destination.resolve()
    if any(resolved == source.resolve() for source in sources):
        raise ValueError(f"Output would replace a source font: {destination}")
    if destination.exists():
        if not destination.is_file():
            raise ValueError(f"Output path is not a file: {destination}")
        if any(source.exists() and destination.samefile(source) for source in sources):
            raise ValueError(f"Output is a hard link to a source font: {destination}")
        if not overwrite:
            raise FileExistsError(f"Output exists: {destination}. Use --overwrite to replace it.")


@contextmanager
def staged_output(destination: Path, sources: Sequence[Path], overwrite: bool) -> Iterator[Path]:
    check_destination(destination, sources, overwrite)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # The last extension prevents batch discovery from treating this file as a font.
    with NamedTemporaryFile(
        dir=destination.parent, prefix=".originos-", suffix=".tmp", delete=False
    ) as file:
        temporary = Path(file.name)
    try:
        yield temporary
        check_destination(destination, sources, overwrite)
        if overwrite:
            os.replace(temporary, destination)
        elif os.name == "nt":
            os.rename(temporary, destination)
        else:
            os.link(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
