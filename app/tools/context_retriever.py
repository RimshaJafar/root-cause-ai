
import ast
import re
from pathlib import Path

from app.tools.project_scanner import scan_project
from app.tools.dependency_mapper import map_project_dependencies


TRACEBACK_FILE_PATTERN = re.compile(
    r'File ["\'](.+?)["\'], line (\d+)'
)

IDENTIFIER_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _extract_traceback_locations(traceback: str, project_root: Path):
    locations = []

    for match in TRACEBACK_FILE_PATTERN.finditer(traceback or ""):
        raw_path = Path(match.group(1))
        line_number = int(match.group(2))

        if not raw_path.is_absolute():
            candidate = (project_root / raw_path).resolve()
        else:
            candidate = raw_path.resolve()

        try:
            relative_path = candidate.relative_to(project_root).as_posix()
        except ValueError:
            continue

        locations.append({
            "file": relative_path,
            "line": line_number,
        })

    return locations


def _extract_keywords(text: str):
    return {
        word.lower()
        for word in IDENTIFIER_PATTERN.findall(text or "")
        if len(word) > 2
    }



def _get_source_chunks(source: str, relative_path: str):
    try:
        tree = ast.parse(source, filename=relative_path)
    except SyntaxError:
        return []

    lines = source.splitlines()
    chunks = []

    for node in tree.body:
        if not isinstance(
            node,
            (
                ast.FunctionDef,
                ast.AsyncFunctionDef,
                ast.ClassDef,
            ),
        ):
            continue

        start = node.lineno
        end = node.end_lineno

        if not end:
            continue

        chunks.append({
            "name": node.name,
            "type": (
                "class"
                if isinstance(node, ast.ClassDef)
                else "function"
            ),
            "line_start": start,
            "line_end": end,
            "code": "\n".join(lines[start - 1:end]),
        })

    if not chunks and source.strip():
        chunks.append({
            "name": Path(relative_path).stem,
            "type": "module",
            "line_start": 1,
            "line_end": len(lines),
            "code": source,
        })

    return chunks

def _score_chunk(
    chunk,
    relative_path,
    keywords,
    traceback_locations,
):
    score = 0
    name = chunk["name"].lower()
    path = relative_path.lower()

    if name in keywords:
        score += 10

    if any(
        keyword in name
        for keyword in keywords
    ):
        score += 4

    if any(
        keyword in path
        for keyword in keywords
    ):
        score += 3

    for location in traceback_locations:
        if location["file"] == relative_path:
            score += 8

            if (
                chunk["line_start"]
                <= location["line"]
                <= chunk["line_end"]
            ):
                score += 20

    code_keywords = _extract_keywords(chunk["code"])

    score += min(
        len(keywords.intersection(code_keywords)),
        10,
    )

    return score


def retrieve_relevant_context(
    project_root: str,
    bug_description: str,
    traceback: str = "",
    max_results: int = 8,
    max_chars_per_chunk: int = 6000,
) -> dict:
    root = Path(project_root).expanduser().resolve()

    if not root.exists() or not root.is_dir():
        return {
            "status": "ERROR",
            "error": "Project directory does not exist.",
        }

    if max_results <= 0:
        return {
            "status": "ERROR",
            "error": "max_results must be greater than zero.",
        }

    if max_chars_per_chunk <= 0:
        return {
            "status": "ERROR",
            "error": "max_chars_per_chunk must be greater than zero.",
        }

    scan_result = scan_project(str(root))

    if scan_result["status"] != "SUCCESS":
        return scan_result

    dependency_result = map_project_dependencies(str(root))

    if dependency_result["status"] != "SUCCESS":
        return dependency_result

    traceback_locations = _extract_traceback_locations(
        traceback,
        root,
    )

    keywords = _extract_keywords(
        f"{bug_description}\n{traceback}"
    )

    python_files = [
        item["path"]
        for item in scan_result["files"]
        if item["extension"].lower() == ".py"
    ]

    module_to_file = {
        node["module"]: node["file"]
        for node in dependency_result["nodes"]
    }

    file_to_module = {
        file_path: module
        for module, file_path in module_to_file.items()
    }

    direct_related_files = set()

    for location in traceback_locations:
        direct_related_files.add(location["file"])

    for edge in dependency_result["edges"]:
        if edge["source"] in file_to_module.values():
            pass

        source_file = module_to_file.get(edge["source"])
        target_file = module_to_file.get(edge["target"])

        if source_file in direct_related_files:
            if target_file:
                direct_related_files.add(target_file)

        if target_file in direct_related_files:
            if source_file:
                direct_related_files.add(source_file)

    candidates = []

    for relative_path in python_files:
        file_path = root / relative_path

        try:
            source = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        chunks = _get_source_chunks(source, relative_path)

        for chunk in chunks:
            score = _score_chunk(
                chunk=chunk,
                relative_path=relative_path,
                keywords=keywords,
                traceback_locations=traceback_locations,
            )

            if relative_path in direct_related_files:
                score += 5

            if score > 0:
                candidates.append({
                    "file": relative_path,
                    "module": file_to_module.get(relative_path),
                    "name": chunk["name"],
                    "type": chunk["type"],
                    "line_start": chunk["line_start"],
                    "line_end": chunk["line_end"],
                    "score": score,
                    "code": chunk["code"][:max_chars_per_chunk],
                })

    candidates.sort(
        key=lambda item: (
            -item["score"],
            item["file"],
            item["line_start"],
        )
    )

    selected = candidates[:max_results]

    selected_files = {
        item["file"]
        for item in selected
    }

    return {
        "status": "SUCCESS",
        "project_root": str(root),
        "query": {
            "bug_description": bug_description,
            "traceback_locations": traceback_locations,
            "keywords": sorted(keywords),
        },
        "context": selected,
        "summary": {
            "total_python_files": len(python_files),
            "total_candidates": len(candidates),
            "total_selected": len(selected),
            "selected_files": sorted(selected_files),
        },
    }
