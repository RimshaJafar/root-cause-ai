
import os
from pathlib import Path


DEFAULT_IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".idea",
    ".vscode",
    "dist",
    "build",
    "coverage",
}

LANGUAGE_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".dart": "Dart",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".hpp": "C++",
    ".cs": "C#",
    ".go": "Go",
    ".rs": "Rust",
    ".php": "PHP",
    ".rb": "Ruby",
    ".swift": "Swift",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sql": "SQL",
    ".sh": "Shell",
    ".ps1": "PowerShell",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".xml": "XML",
    ".md": "Markdown",
}


def scan_project(
    project_root: str,
    ignored_dirs: set[str] | None = None,
    max_files: int = 10000,
) -> dict:
    root = Path(project_root).expanduser().resolve()

    if not root.exists():
        return {
            "status": "ERROR",
            "error": f"Project directory does not exist: {root}",
        }

    if not root.is_dir():
        return {
            "status": "ERROR",
            "error": f"Project path is not a directory: {root}",
        }

    if max_files <= 0:
        return {
            "status": "ERROR",
            "error": "max_files must be greater than zero.",
        }

    ignored = (
        DEFAULT_IGNORED_DIRS
        if ignored_dirs is None
        else DEFAULT_IGNORED_DIRS | set(ignored_dirs)
    )

    files = []
    directories = []
    language_counts = {}
    extension_counts = {}
    total_size = 0
    errors = []
    truncated = False

    for current_root, dir_names, file_names in os.walk(
        root,
        topdown=True,
        followlinks=False,
    ):
        current_path = Path(current_root)

        dir_names[:] = sorted(
            name
            for name in dir_names
            if name not in ignored
            and not (current_path / name).is_symlink()
        )

        if current_path != root:
            directories.append(
                current_path.relative_to(root).as_posix()
            )

        for file_name in sorted(file_names):
            file_path = current_path / file_name

            if file_path.is_symlink() or not file_path.is_file():
                continue

            if len(files) >= max_files:
                truncated = True
                break

            try:
                size = file_path.stat().st_size
            except OSError as error:
                errors.append(
                    f"{file_path.relative_to(root).as_posix()}: {error}"
                )
                continue

            relative_path = file_path.relative_to(root).as_posix()
            extension = file_path.suffix.lower()
            language = LANGUAGE_MAP.get(extension, "Unknown")

            files.append({
                "path": relative_path,
                "name": file_name,
                "extension": extension,
                "language": language,
                "size_bytes": size,
            })

            language_counts[language] = (
                language_counts.get(language, 0) + 1
            )

            extension_counts[extension or "[no extension]"] = (
                extension_counts.get(extension or "[no extension]", 0) + 1
            )

            total_size += size

        if truncated:
            break

    return {
        "status": "SUCCESS",
        "project_root": str(root),
        "directories": sorted(directories),
        "files": files,
        "summary": {
            "total_files": len(files),
            "total_directories": len(directories),
            "total_size_bytes": total_size,
            "language_counts": language_counts,
            "extension_counts": extension_counts,
        },
        "truncated": truncated,
        "errors": errors,
    }
