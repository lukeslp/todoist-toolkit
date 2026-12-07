"""Command aliases, help, and console script targets."""

import configparser
import importlib
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cli_test_support import CliTestCase, cli, make_task, run_cli


class DispatchTests(CliTestCase):
    def test_documented_aliases_dispatch_to_the_same_handlers(self):
        task = make_task("task-1", "Buy groceries")
        self.api.get_tasks.return_value = [[task]]
        self.api.get_projects.return_value = [[SimpleNamespace(id="home", name="Home")]]
        self.api.add_task.return_value = task
        self.api.complete_task.return_value = True
        self.api.delete_task.return_value = True
        self.api.get_task.return_value = task
        self.api.update_task.return_value = True

        for command, handler_name, args, aliases in (
            ("tasks", "list_tasks", (), ("ls", "list")),
            ("projects", "list_projects", (), ("proj",)),
            ("add", "add_task", ("Buy groceries",), ("new", "create")),
            ("complete", "complete_task", ("task-1",), ("done", "close", "finish")),
            ("delete", "delete_task", ("task-1",), ("rm", "remove")),
            ("get", "get_task", ("task-1",), ("show", "view")),
            ("update", "update_task", ("task-1", "--content", "Read"), ("edit", "modify")),
        ):
            with self.subTest(command=command):
                self.api.reset_mock()
                with patch.object(cli, handler_name, wraps=getattr(cli, handler_name)) as handler:
                    expected = run_cli(command, *args)
                    handler.assert_called_once()
                    self.assertEqual((expected.exit_code, expected.stderr), (0, ""))
                    self.assertTrue(expected.stdout)
                    expected_calls = self.api.method_calls
                    self.assertTrue(expected_calls)

                    for alias in aliases:
                        with self.subTest(alias=alias):
                            self.api.reset_mock()
                            handler.reset_mock()
                            self.assertEqual(run_cli(alias, *args), expected)
                            handler.assert_called_once()
                            self.assertEqual(self.api.method_calls, expected_calls)

    def test_no_arguments_displays_the_same_help_as_help_flag(self):
        # The README lists the commands. The brief also requires both ways of reaching help.
        help_result = run_cli("--help")
        self.assertEqual((help_result.exit_code, help_result.stderr), (0, ""))
        self.assertIn("usage: todoist", help_result.stdout)
        self.assertIn("TODOIST_API_KEY", help_result.stdout)
        for command in ("tasks", "projects", "add", "complete", "delete", "get", "update"):
            with self.subTest(command=command):
                self.assertIn(command, help_result.stdout)
        self.assertEqual(run_cli(), help_result)
        self.client.assert_not_called()

    def test_console_scripts_point_at_the_same_main(self):
        manifest = Path(__file__).resolve().parents[1] / "pyproject.toml"
        # This table contains simple string assignments. Read just that table so the
        # test also works on Python 3.8, which lacks a standard-library TOML parser.
        table = re.search(r"^\[project\.scripts\][^\S\n]*\n([^\[]*)",
                          manifest.read_text(encoding="utf-8"), re.MULTILINE)
        self.assertIsNotNone(table, "pyproject.toml lacks a [project.scripts] table")
        scripts = configparser.ConfigParser(interpolation=None)
        scripts.read_string("[scripts]\n" + table.group(1))
        for script in ("todoist", "todoist-toolkit"):
            with self.subTest(script=script):
                target = scripts["scripts"][script].strip("\"'")
                module, separator, attribute = target.partition(":")
                self.assertEqual(separator, ":")
                self.assertIs(getattr(importlib.import_module(module), attribute), cli.main)
