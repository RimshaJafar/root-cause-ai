
from pathlib import Path

from app.tools.project_scanner import scan_project
from app.tools.code_parser import parse_python_file


def _build_module_index(files):
    module_index = {}

    for file_info in files:
        relative_path = file_info["path"]

        if Path(relative_path).suffix.lower() != ".py":
            continue

        path = Path(relative_path)
        parts = list(path.with_suffix("").parts)

        if parts[-1] == "__init__":
            parts.pop()

        if not parts:
            continue

        module_name = ".".join(parts)
        module_index[module_name] = relative_path

    return module_index


def _get_import_targets(
    imported,
    current_file,
    module_index,
):
    current_path = Path(current_file)
    current_parts = list(current_path.with_suffix("").parts)

    is_package_init = current_parts[-1] == "__init__"

    if is_package_init:
        package_parts = current_parts[:-1]
    else:
        package_parts = current_parts[:-1]

    if imported["type"] == "import":
        targets = []

        for item in imported["names"]:
            module_name = item["name"]

            if module_name in module_index:
                targets.append(module_name)

        return targets

    level = imported.get("level", 0)
    module = imported.get("module")

    if level > 0:
        base_parts = package_parts[:len(package_parts) - level + 1]

        if level > len(package_parts) + 1:
            return []

        if module:
            base_parts.extend(module.split("."))

        base_module = ".".join(base_parts)
    else:
        base_module = module or ""

    targets = []

    if base_module in module_index:
        targets.append(base_module)

    for item in imported["names"]:
        name = item["name"]

        if name == "*":
            continue

        candidate = (
            f"{base_module}.{name}"
            if base_module
            else name
        )

        if candidate in module_index:
            targets.append(candidate)

    return list(dict.fromkeys(targets))


def map_project_dependencies(project_root: str) -> dict:
    scan_result = scan_project(project_root)

    if scan_result["status"] != "SUCCESS":
        return scan_result

    files = scan_result["files"]
    module_index = _build_module_index(files)

    nodes = []
    edges = []
    unresolved_imports = []

    for module_name, relative_path in sorted(module_index.items()):
        nodes.append({
            "module": module_name,
            "file": relative_path,
        })

    for module_name, relative_path in sorted(module_index.items()):
        parse_result = parse_python_file(
            file_path=relative_path,
            project_root=project_root,
        )

        if parse_result["status"] != "SUCCESS":
            unresolved_imports.append({
                "file": relative_path,
                "reason": parse_result.get("error", "Unable to parse file."),
            })
            continue

        for imported in parse_result["imports"]:
            targets = _get_import_targets(
                imported=imported,
                current_file=relative_path,
                module_index=module_index,
            )

            if targets:
                for target in targets:
                    edges.append({
                        "source": module_name,
                        "target": target,
                        "import_type": imported["type"],
                        "line": imported["line"],
                    })
            else:
                unresolved_imports.append({
                    "file": relative_path,
                    "module": imported.get("module"),
                    "names": [
                        item["name"]
                        for item in imported["names"]
                    ],
                    "level": imported.get("level", 0),
                    "line": imported["line"],
                })

    unique_edges = []
    seen_edges = set()

    for edge in edges:
        edge_key = (
            edge["source"],
            edge["target"],
            edge["line"],
        )

        if edge_key not in seen_edges:
            seen_edges.add(edge_key)
            unique_edges.append(edge)

    dependency_counts = {
        node["module"]: 0
        for node in nodes
    }

    dependent_counts = {
        node["module"]: 0
        for node in nodes
    }

    for edge in unique_edges:
        dependency_counts[edge["source"]] += 1
        dependent_counts[edge["target"]] += 1

    return {
        "status": "SUCCESS",
        "project_root": scan_result["project_root"],
        "nodes": nodes,
        "edges": unique_edges,
        "unresolved_imports": unresolved_imports,
        "summary": {
            "total_modules": len(nodes),
            "total_dependencies": len(unique_edges),
            "total_unresolved_imports": len(unresolved_imports),
            "dependency_counts": dependency_counts,
            "dependent_counts": dependent_counts,
        },
    }
