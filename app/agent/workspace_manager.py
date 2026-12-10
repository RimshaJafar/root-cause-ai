
import os
import shutil
import uuid
from pathlib import Path

from app.tools.file_tools import is_sensitive_path


def _paths_overlap(first: Path, second: Path) -> bool:
    """Check whether either directory is inside the other."""

    return (
        first == second
        or first.is_relative_to(second)
        or second.is_relative_to(first)
    )


def create_workspace(
    project_root: str,
    workspace_root: str,
) -> dict:
    """
    Create a separate copy of a project.

    Sensitive files, ignored directories, and symbolic links
    are excluded. The original project is never modified.
    """

    try:
        source = Path(project_root).resolve(strict=True)

        if not source.is_dir():
            return {
                "status": "INVALID",
                "error": "Project root is not a directory.",
            }

        workspace_base = Path(workspace_root).resolve()

        # Prevent copying into the source or creating overlapping paths.
        if _paths_overlap(source, workspace_base):
            return {
                "status": "INVALID",
                "error": (
                    "Project and workspace directories must be "
                    "separate and must not overlap."
                ),
            }

        workspace_base.mkdir(parents=True, exist_ok=True)

        run_id = uuid.uuid4().hex
        run_directory = workspace_base / f"run_{run_id}"
        destination = run_directory / source.name

        run_directory.mkdir(parents=False, exist_ok=False)

        copied_files = []
        skipped_files = []

        try:
            for current_root, directories, filenames in os.walk(
                source,
                topdown=True,
                followlinks=False,
            ):
                current_path = Path(current_root)
                relative_directory = current_path.relative_to(source)

                # Exclude ignored, sensitive, and symbolic-link directories.
                safe_directories = []

                for directory in directories:
                    directory_path = current_path / directory
                    relative_path = relative_directory / directory

                    if (
                        directory_path.is_symlink()
                        or is_sensitive_path(relative_path)
                    ):
                        skipped_files.append(relative_path.as_posix())
                        continue

                    safe_directories.append(directory)

                directories[:] = safe_directories

                for filename in filenames:
                    source_file = current_path / filename
                    relative_file = (
                        relative_directory / filename
                    )

                    if source_file.is_symlink():
                        skipped_files.append(relative_file.as_posix())
                        continue

                    if is_sensitive_path(relative_file):
                        skipped_files.append(relative_file.as_posix())
                        continue

                    if not source_file.is_file():
                        skipped_files.append(relative_file.as_posix())
                        continue

                    target_file = destination / relative_file

                    target_file.parent.mkdir(
                        parents=True,
                        exist_ok=True,
                    )

                    shutil.copy2(source_file, target_file)

                    copied_files.append(relative_file.as_posix())

            return {
                "status": "CREATED",
                "run_id": run_id,
                "workspace_path": str(destination),
                "copied_count": len(copied_files),
                "skipped_count": len(skipped_files),
                "copied_files": copied_files,
                "skipped_files": skipped_files,
                "errors": [],
            }

        except Exception:
            # Do not leave a partially copied workspace behind.
            shutil.rmtree(run_directory, ignore_errors=True)
            raise

    except (OSError, RuntimeError, ValueError) as error:
        return {
            "status": "FAILED",
            "error": str(error),
        }
