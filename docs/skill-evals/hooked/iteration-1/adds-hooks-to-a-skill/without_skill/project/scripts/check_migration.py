#!/usr/bin/env python3
"""Check one Alembic migration file. Exit 1 and print the problems, or exit 0."""

import ast
import re
import sys
from pathlib import Path


def problems(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    found = []
    names = {node.targets[0].id for node in tree.body
             if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    if "down_revision" not in names:
        found.append("down_revision is missing")
    downgrade = next((n for n in tree.body
                      if isinstance(n, ast.FunctionDef) and n.name == "downgrade"), None)
    if downgrade is None:
        found.append("downgrade() is missing")
    elif all(isinstance(s, ast.Pass) or
             (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
             for s in downgrade.body):
        found.append("downgrade() is empty")
    lines = text.splitlines()
    for number, line in enumerate(lines, 1):
        if re.search(r"op\.drop_(table|column)\(", line):
            near = lines[max(0, number - 2):number]
            if not any("# safe-drop:" in item for item in near):
                found.append(f"line {number}: drop with no '# safe-drop:' comment")
    return found


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: check_migration.py <file>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    found = problems(path)
    for item in found:
        print(f"{path}: {item}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
