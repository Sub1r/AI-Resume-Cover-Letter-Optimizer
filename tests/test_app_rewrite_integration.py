import ast
from pathlib import Path


APP_PATH = Path(__file__).parents[1] / "app.py"


def test_app_uses_batch_rewrite_engine():
    tree = ast.parse(APP_PATH.read_text(encoding="utf-8"))

    imported_batch_engine = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "ats.rewrite.batch_rewrite_engine"
        and any(alias.name == "BatchRewriteEngine" for alias in node.names)
        for node in tree.body
    )

    batch_engine_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "BatchRewriteEngine"
    ]

    rewrite_report_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "rewrite_report"
    ]

    assert imported_batch_engine
    assert len(batch_engine_calls) == 1
    assert len(rewrite_report_calls) == 1
