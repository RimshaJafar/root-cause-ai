
import ast
from pathlib import Path


def _get_source_name(node):
    try:
        return ast.unparse(node)
    except Exception:
        return type(node).__name__


def _get_arguments(args):
    positional = [
        argument.arg
        for argument in args.posonlyargs + args.args
    ]

    keyword_only = [
        argument.arg
        for argument in args.kwonlyargs
    ]

    return {
        "positional": positional,
        "keyword_only": keyword_only,
        "vararg": args.vararg.arg if args.vararg else None,
        "kwarg": args.kwarg.arg if args.kwarg else None,
    }


def _get_decorators(node):
    return [
        _get_source_name(decorator)
        for decorator in node.decorator_list
    ]


def _parse_imports(tree):
    imports = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.append({
                "type": "import",
                "module": None,
                "names": [
                    {
                        "name": alias.name,
                        "alias": alias.asname,
                    }
                    for alias in node.names
                ],
                "level": 0,
                "line": node.lineno,
            })

        elif isinstance(node, ast.ImportFrom):
            imports.append({
                "type": "from",
                "module": node.module,
                "names": [
                    {
                        "name": alias.name,
                        "alias": alias.asname,
                    }
                    for alias in node.names
                ],
                "level": node.level,
                "line": node.lineno,
            })

    return sorted(imports, key=lambda item: item["line"])


def _parse_function(node):
    return {
        "name": node.name,
        "line_start": node.lineno,
        "line_end": node.end_lineno,
        "is_async": isinstance(node, ast.AsyncFunctionDef),
        "arguments": _get_arguments(node.args),
        "decorators": _get_decorators(node),
    }


def _parse_class(node):
    methods = []

    for item in node.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.append(_parse_function(item))

    return {
        "name": node.name,
        "line_start": node.lineno,
        "line_end": node.end_lineno,
        "bases": [
            _get_source_name(base)
            for base in node.bases
        ],
        "decorators": _get_decorators(node),
        "methods": methods,
    }


def parse_python_source(
    source: str,
    file_path: str = "<memory>",
) -> dict:
    try:
        tree = ast.parse(source, filename=file_path)

    except SyntaxError as error:
        return {
            "status": "ERROR",
            "file_path": file_path,
            "error": {
                "type": "SyntaxError",
                "message": error.msg,
                "line": error.lineno,
                "column": error.offset,
            },
            "imports": [],
            "functions": [],
            "classes": [],
        }

    functions = []
    classes = []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(_parse_function(node))

        elif isinstance(node, ast.ClassDef):
            classes.append(_parse_class(node))

    return {
        "status": "SUCCESS",
        "file_path": file_path,
        "imports": _parse_imports(tree),
        "functions": functions,
        "classes": classes,
        "summary": {
            "total_imports": len(_parse_imports(tree)),
            "total_functions": len(functions),
            "total_classes": len(classes),
            "total_methods": sum(
                len(class_info["methods"])
                for class_info in classes
            ),
        },
    }


def parse_python_file(
    file_path: str,
    project_root: str,
    max_file_size_bytes: int = 1_000_000,
) -> dict:
    root = Path(project_root).expanduser().resolve()
    target = Path(file_path)

    if not target.is_absolute():
        target = root / target

    target = target.resolve()

    try:
        target.relative_to(root)
    except ValueError:
        return {
            "status": "ERROR",
            "error": "File is outside the selected project directory.",
        }

    if not root.is_dir():
        return {
            "status": "ERROR",
            "error": "Project directory does not exist.",
        }

    if not target.exists():
        return {
            "status": "ERROR",
            "error": f"File does not exist: {file_path}",
        }

    if not target.is_file():
        return {
            "status": "ERROR",
            "error": "Path is not a file.",
        }

    if target.suffix.lower() != ".py":
        return {
            "status": "ERROR",
            "error": "Only Python files are supported.",
        }

    if max_file_size_bytes <= 0:
        return {
            "status": "ERROR",
            "error": "max_file_size_bytes must be greater than zero.",
        }

    try:
        if target.stat().st_size > max_file_size_bytes:
            return {
                "status": "ERROR",
                "error": "File exceeds the maximum allowed size.",
            }

        source = target.read_text(encoding="utf-8")

    except (OSError, UnicodeDecodeError) as error:
        return {
            "status": "ERROR",
            "error": f"Unable to read file: {error}",
        }

    relative_path = target.relative_to(root).as_posix()

    return parse_python_source(
        source=source,
        file_path=relative_path,
    )
