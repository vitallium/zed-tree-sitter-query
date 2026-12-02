"""Check the arguments the extension's POSIX tasks pass to Tree-sitter."""

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

CONFIG = Path(__file__).resolve().parents[1] / "languages/test/tasks.json"
TASKS = json.loads(re.sub(r"(?m)^\s*//[^\n]*", "", CONFIG.read_text()))


def run_task(tag, filename, title):
    task = next(task for task in TASKS if tag in task["tags"])
    variables = {"ZED_FILENAME": filename, "ZED_SYMBOL": title}

    # Model Zed's substitution of known task variables before running the shell.
    def resolve(value):
        return re.sub(r"\$(ZED_FILENAME|ZED_SYMBOL)\b", lambda m: variables[m[1]], value)

    env = {**os.environ, **variables, "Q": "expanded"}
    env.update({key: resolve(value) for key, value in task.get("env", {}).items()})
    with tempfile.TemporaryDirectory() as worktree:
        cli = Path(worktree) / "node_modules/.bin/tree-sitter"
        cli.parent.mkdir(parents=True)
        cli.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
        cli.chmod(0o755)
        command = " ".join(map(resolve, [task["command"], *task.get("args", [])]))
        shell = task.get("shell", {}).get("program", "sh")
        result = subprocess.run(
            [shell, "-c", command], cwd=worktree, env=env,
            capture_output=True, text=True, check=True,
        )
        return result.stdout.splitlines()


class CorpusRunnables(unittest.TestCase):
    def test_file_name_reaches_cli_unchanged(self):
        self.assertEqual(
            run_task("tree-sitter-test-file", "sales $Q.txt", "Example"),
            ["test", "--file-name", "sales $Q.txt"],
        )

    def test_title_reaches_cli_without_shell_expansion(self):
        self.assertEqual(
            run_task("tree-sitter-test", "sample file.txt", "Parses $Q"),
            ["test", "--include", r"^Parses \$Q$", "--file-name", "sample file.txt"],
        )

    def test_title_regex_selects_only_the_literal_title(self):
        args = run_task("tree-sitter-test", "example.txt", "Parses (empty)")
        pattern = args[args.index("--include") + 1]
        titles = ["Parses (empty)", "Parses empty", "Parses (empty) again"]
        self.assertEqual(
            [title for title in titles if re.search(pattern, title)],
            ["Parses (empty)"],
        )


if __name__ == "__main__":
    unittest.main()
