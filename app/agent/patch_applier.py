
import os
import tempfile
from pathlib import Path

from app.agent.patch_validator import validate_fix_proposal


def apply_validated_patches(
    workspace_path: str,
    proposal_data: dict,
) -> dict:
    """
    Apply validated changes to an isolated workspace.

    The original project is never accessed or modified.
    All changes are validated before any file is written.
    """

    validation = validate_fix_proposal(
        workspace_path,
        proposal_data,
    )

    if validation["status"] != "VALID":
        return {
            "status": "REJECTED",
            "applied_files": [],
            "errors": validation.get("errors", []),
        }

    workspace = Path(workspace_path).resolve(strict=True)
    changes = validation["validated_changes"]

    original_contents = {}
    updated_contents = {}

    # Prepare every updated file before writing anything.
    for change in changes:
        relative_path = change["file_path"]
        target = workspace / relative_path

        try:
            resolved = target.resolve(strict=True)
            resolved.relative_to(workspace)

            if target.is_symlink() or not resolved.is_file():
                raise ValueError("Unsafe target file.")

            original = resolved.read_text(encoding="utf-8")

            if original.count(change["original_code"]) != 1:
                raise ValueError(
                    "Original code changed after validation."
                )

            updated = original.replace(
                change["original_code"],
                change["proposed_code"],
                1,
            )

            original_contents[resolved] = original
            updated_contents[resolved] = updated

        except Exception as error:
            return {
                "status": "REJECTED",
                "applied_files": [],
                "errors": [
                    f"{relative_path}: {error}"
                ],
            }

    written_files = []

    try:
        # Write each file atomically using a temporary file.
        for target, updated_content in updated_contents.items():
            file_descriptor, temporary_path = tempfile.mkstemp(
                prefix=".rootcause_",
                suffix=".tmp",
                dir=str(target.parent),
            )

            try:
                with os.fdopen(
                    file_descriptor,
                    "w",
                    encoding="utf-8",
                    newline="",
                ) as temporary_file:
                    temporary_file.write(updated_content)
                    temporary_file.flush()
                    os.fsync(temporary_file.fileno())

                os.replace(temporary_path, target)
                written_files.append(target)

            finally:
                if os.path.exists(temporary_path):
                    os.unlink(temporary_path)

        return {
            "status": "APPLIED",
            "applied_files": [
                str(path.relative_to(workspace)).replace("\\", "/")
                for path in written_files
            ],
            "errors": [],
        }

    except Exception as error:
        # Roll back any files already written.
        rollback_errors = []

        for target in reversed(written_files):
            try:
                target.write_text(
                    original_contents[target],
                    encoding="utf-8",
                )
            except OSError as rollback_error:
                rollback_errors.append(str(rollback_error))

        return {
            "status": (
                "ROLLBACK_FAILED"
                if rollback_errors
                else "FAILED"
            ),
            "applied_files": [],
            "errors": [
                str(error),
                *rollback_errors,
            ],
        }
