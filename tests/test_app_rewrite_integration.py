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

    rewrite_engine_assignments = [
        node
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name)
            and target.id == "rewrite_engine"
            for target in node.targets
        )
    ]

    assert imported_batch_engine
    assert len(rewrite_engine_assignments) == 1
    assert isinstance(rewrite_engine_assignments[0].value, ast.Call)
    assert rewrite_engine_assignments[0].value.func.id == "BatchRewriteEngine"
