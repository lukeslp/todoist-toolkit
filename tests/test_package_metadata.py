"""The declared minimums must match what the CLI calls.

The CLI iterates pages from get_tasks and get_projects and calls complete_task.
In todoist-api-python 2.x those return flat lists and the method is close_task;
paginated iterators and complete_task arrive in 3.1.0, which itself needs
Python 3.9 or newer.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PYPROJECT = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")


def version(text):
    return tuple(int(part) for part in text.split("."))


class PackageMetadataTests(unittest.TestCase):
    def test_sdk_minimum_has_the_paginated_api_the_cli_uses(self):
        match = re.search(r'"todoist-api-python>=([\d.]+)"', PYPROJECT)
        self.assertIsNotNone(match, "no todoist-api-python lower bound found")
        self.assertGreaterEqual(version(match.group(1)), (3, 1, 0))

    def test_python_minimum_is_not_below_the_sdk_minimum(self):
        match = re.search(r'requires-python = ">=([\d.]+)"', PYPROJECT)
        self.assertIsNotNone(match)
        self.assertGreaterEqual(version(match.group(1)), (3, 9))

    def test_classifiers_do_not_list_unsupported_pythons(self):
        minimum = version(re.search(r'requires-python = ">=([\d.]+)"', PYPROJECT).group(1))
        for major, minor in re.findall(r"Python :: (\d+)\.(\d+)\"", PYPROJECT):
            self.assertGreaterEqual((int(major), int(minor)), minimum)

    def test_readme_states_the_same_python_minimum(self):
        minimum = re.search(r'requires-python = ">=([\d.]+)"', PYPROJECT).group(1)
        self.assertIn(f"requires Python {minimum} or newer", README)


if __name__ == "__main__":
    unittest.main()
