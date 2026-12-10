

from pathlib import Path, PurePosixPath, PureWindowsPath
from app.agent.fix_proposal import FixProposal
from app.tools.file_tools import is_sensitive_path


MAX_SOURCE_FILE_SIZE = 100_000


def _validate_relative_path(file_path: str) -> tuple[bool, str]:
    """Reject absolute paths and paths that can escape the project."""

    if not file_path or "\x00" in file_path:
        return False, "Empty or invalid file path."

    normalized = file_path.replace("\\", "/")
    path = PurePosixPath(normalized)

    if (
        path.is_absolute()
        or PureWindowsPath(file_path).is_absolute()
        or ".." in path.parts
        or "." in path.parts
        or ":" in path.parts[0]
    ):
        return False, "Unsafe or absolute file path."

    return True, normalized


def _resolve_project_file(
    project_root: str,
    relative_path: str,
) -> tuple[Path | None, str | None]:
    """Resolve a file while rejecting symlinks and outside paths."""

    try:
        root = Path(project_root).resolve(strict=True)

        if not root.is_dir():
            return None, "Project root is not a directory."

        candidate = root

        for part in PurePosixPath(relative_path).parts:
            candidate = candidate / part

            if candidate.is_symlink():
                return None, "Symbolic links are not allowed."

        resolved = candidate.resolve(strict=True)

        try:
            resolved.relative_to(root)
        except ValueError:
            return None, "File is outside the project directory."

        if not resolved.is_file():
            return None, "Target is not a regular file."

        if is_sensitive_path(resolved):
            return None, "Sensitive or excluded file."

        if resolved.stat().st_size > MAX_SOURCE_FILE_SIZE:
            return None, "Source file exceeds the size limit."

        return resolved, None

    except FileNotFoundError:
        return None, "Target file does not exist."

    except (OSError, RuntimeError, ValueError):
        return None, "Could not safely resolve the target file."


def validate_fix_proposal(
    project_root: str,
    proposal_data: dict,
) -> dict:
    """
    Validate every proposed change against actual source files.

    This function is read-only. It never writes or applies patches.
    """

    try:
        proposal = FixProposal.model_validate(proposal_data)
    except Exception:
        return {
            "status": "INVALID",
            "validated_changes": [],
            "errors": ["Fix proposal has an invalid structure."],
        }

    if proposal.status != "READY":
        return {
            "status": "INSUFFICIENT_EVIDENCE",
            "validated_changes": [],
            "errors": ["The proposal is not marked READY."],
        }

    if not proposal.changes:
        return {
            "status": "INVALID",
            "validated_changes": [],
            "errors": ["Proposal contains no changes."],
        }

    validated_changes = []
    errors = []
    seen_paths = set()

    for change in proposal.changes:
        valid_path, normalized_path = _validate_relative_path(
            change.file_path
        )

        if not valid_path:
            errors.append(f"{change.file_path}: {normalized_path}")
            continue

        if normalized_path in seen_paths:
            errors.append(
                f"{normalized_path}: Duplicate file entry."
            )
            continue

        seen_paths.add(normalized_path)

        target, error = _resolve_project_file(
            project_root,
            normalized_path,
        )

        if error:
            errors.append(f"{normalized_path}: {error}")
            continue

        try:
            source = target.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            errors.append(
                f"{normalized_path}: File could not be read as UTF-8."
            )
            continue

        if not change.original_code:
            errors.append(
                f"{normalized_path}: Original code is empty."
            )
            continue

        occurrences = source.count(change.original_code)

        if occurrences == 0:
            errors.append(
                f"{normalized_path}: Original code does not match "
                "the current source file."
            )
            continue

        if occurrences > 1:
            errors.append(
                f"{normalized_path}: Original code is ambiguous "
                f"({occurrences} occurrences)."
            )
            continue

        if change.original_code == change.proposed_code:
            errors.append(
                f"{normalized_path}: Proposed code is unchanged."
            )
            continue

        validated_changes.append(
            {
                "file_path": normalized_path,
                "original_code": change.original_code,
                "proposed_code": change.proposed_code,
                "change_summary": change.change_summary,
            }
        )

    # Atomic validation: do not accept a partial proposal.
    if errors:
        return {
            "status": "INVALID",
            "validated_changes": [],
            "errors": errors,
        }

    return {
        "status": "VALID",
        "validated_changes": validated_changes,
        "errors": [],
    }
