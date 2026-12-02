"""Offline checks of CLI behavior using the SDK interface the CLI expects."""

import contextlib
import importlib
import io
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch


# Import without installing the SDK or constructing a real client.
sdk = types.ModuleType("todoist_api_python")
sdk_api = types.ModuleType("todoist_api_python.api")
sdk_api.TodoistAPI = Mock()
with patch.dict(sys.modules, {sdk.__name__: sdk, sdk_api.__name__: sdk_api}):
    cli = importlib.import_module("todoist_cli")


class CliTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.api_patch = patch.object(cli, "get_api", return_value=self.api)
        self.api_patch.start()
        self.addCleanup(self.api_patch.stop)
        self.task = types.SimpleNamespace(
            id="task-1", content="Buy groceries", priority=4,
            due=types.SimpleNamespace(string="tomorrow"),
            created_at="2026-02-14", description="Shopping list", labels=["home"],
        )

    def run_cli(self, *args):
        output = io.StringIO()
        with patch.object(sys, "argv", ["todoist", *args]), contextlib.redirect_stdout(output):
            cli.main()
        return output.getvalue()

    def test_help_without_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(SystemExit) as result:
                self.run_cli("--help")
        self.assertEqual(result.exception.code, 0)
        self.api.assert_not_called()
        cli.get_api.assert_not_called()

    def test_missing_api_key(self):
        with patch.dict(os.environ, {}, clear=True), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as result:
                cli.get_api_key()
        self.assertEqual(result.exception.code, 1)

    def test_tasks_filter_searches_all_project_pages(self):
        self.api.get_projects.return_value = iter([
            [types.SimpleNamespace(id="home", name="Home")],
            [types.SimpleNamespace(id="work", name="Work")],
        ])
        undated = types.SimpleNamespace(id="task-2", content="Read", priority=1, due=None)
        self.api.get_tasks.return_value = iter([[self.task], [undated]])
        output = self.run_cli("tasks", "-p", "WORK")
        self.api.get_tasks.assert_called_once_with(project_id="work")
        for text in ("Buy groceries", "tomorrow", "P1 (High)", "Read", "No Date"):
            self.assertIn(text, output)

    def test_empty_tasks(self):
        self.api.get_tasks.return_value = iter([])
        self.assertIn("No active tasks found.", self.run_cli("tasks"))

    def test_projects_include_all_pages_and_nested_projects(self):
        self.api.get_projects.return_value = iter([
            [types.SimpleNamespace(id="home", name="Home")],
            [types.SimpleNamespace(id="child", name="Errands", parent_id="home")],
        ])
        output = self.run_cli("projects")
        self.assertIn("| Home", output)
        self.assertIn("|   Errands", output)

    def test_add_passes_optional_fields_and_priority(self):
        self.api.add_task.return_value = self.task
        output = self.run_cli("add", "Buy groceries", "-d", "tomorrow", "-P", "4",
                              "--project-id", "home")
        self.api.add_task.assert_called_once_with(
            content="Buy groceries", priority=4, due_string="tomorrow", project_id="home",
        )
        self.assertIn("Task created successfully!", output)

    def test_get_displays_task_attributes(self):
        self.api.get_task.return_value = self.task
        output = self.run_cli("get", "task-1")
        self.api.get_task.assert_called_once_with(task_id="task-1")
        for text in ("Buy groceries", "2026-02-14", "Shopping list", "home"):
            self.assertIn(text, output)

    def test_update_passes_requested_fields(self):
        self.api.update_task.return_value = True
        self.assertIn("updated successfully", self.run_cli(
            "update", "task-1", "--content", "Read", "-d", "today", "-P", "2",
        ))
        self.api.update_task.assert_called_once_with(
            task_id="task-1", content="Read", due_string="today", priority=2,
        )

    def test_update_without_changes_fails(self):
        with self.assertRaises(SystemExit) as result:
            self.run_cli("update", "task-1")
        self.assertEqual(result.exception.code, 1)
        self.api.update_task.assert_not_called()

    def test_complete_and_delete_handle_success_and_failure(self):
        for command, method, message in (
            ("complete", self.api.complete_task, "marked as completed"),
            ("delete", self.api.delete_task, "deleted"),
        ):
            with self.subTest(command=command):
                method.return_value = True
                self.assertIn(message, self.run_cli(command, "task-1"))
                method.assert_called_once_with(task_id="task-1")
                method.return_value = False
                with self.assertRaises(SystemExit) as result:
                    self.run_cli(command, "task-1")
                self.assertEqual(result.exception.code, 1)

    def test_sdk_exception_exits_with_error(self):
        self.api.get_tasks.side_effect = RuntimeError("service unavailable")
        with self.assertRaises(SystemExit) as result:
            self.run_cli("tasks")
        self.assertEqual(result.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
