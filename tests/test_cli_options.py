"""Project filters and task creation and update options."""

from types import SimpleNamespace
from unittest.mock import call

from cli_test_support import CliTestCase, make_task, run_cli


class ProjectFilterTests(CliTestCase):
    def test_project_name_with_spaces_and_unicode_is_case_insensitive(self):
        self.api.get_projects.return_value = iter([
            [SimpleNamespace(id="home", name="Home")],
            [],
            [SimpleNamespace(id="team", name="Équipe 東京")],
        ])
        self.api.get_tasks.return_value = [[make_task("task-1", "Review plans")]]

        result = run_cli("tasks", "--project", "ÉQUIPE 東京")

        self.assertEqual((result.exit_code, result.stderr), (0, ""))
        self.assertIn("Review plans", result.stdout)
        self.assertEqual(self.api.method_calls, [call.get_projects(), call.get_tasks(project_id="team")])

    def test_unknown_project_warns_and_lists_unfiltered_tasks(self):
        # The README leaves a missing project unspecified. The CLI warns and falls back to all tasks.
        self.api.get_projects.return_value = [[SimpleNamespace(id="home", name="Home")]]
        self.api.get_tasks.return_value = [[make_task("task-1", "Buy groceries")]]

        result = run_cli("tasks", "-p", "Missing project")

        self.assertEqual((result.exit_code, result.stderr), (0, ""))
        self.assertIn("Warning: Project 'Missing project' not found. Showing all tasks.", result.stdout)
        self.assertIn("Buy groceries", result.stdout)
        self.api.get_tasks.assert_called_once_with()

    def test_duplicate_project_names_use_the_first_case_insensitive_match(self):
        # The README leaves duplicate names unspecified. The CLI uses SDK result order.
        self.api.get_projects.return_value = iter([
            [SimpleNamespace(id="first", name="Work")],
            [SimpleNamespace(id="second", name="WORK")],
        ])
        self.api.get_tasks.return_value = [[make_task("task-1", "Review plans")]]

        result = run_cli("tasks", "-p", "work")

        self.assertEqual((result.exit_code, result.stderr), (0, ""))
        self.assertIn("Review plans", result.stdout)
        self.api.get_tasks.assert_called_once_with(project_id="first")


class TaskOptionsTests(CliTestCase):
    def setUp(self):
        super().setUp()
        self.api.add_task.side_effect = lambda content, priority, due_string=None, project_id=None: (
            make_task("task-1", content, priority, due_string)
        )
        self.api.update_task.return_value = True

    def test_add_priority_table_and_default(self):
        for flags, priority, display in (
            (("-P", "4"), 4, "P1 (High)"),
            (("-P", "3"), 3, "P2"),
            (("-P", "2"), 2, "P3"),
            (("-P", "1"), 1, "P4 (Normal)"),
            ((), 1, "P4 (Normal)"),
        ):
            with self.subTest(flags=flags):
                self.api.add_task.reset_mock()

                result = run_cli("add", "Meeting", "-d", "tomorrow 3pm", *flags)

                self.assertEqual((result.exit_code, result.stderr), (0, ""))
                self.api.add_task.assert_called_once_with(
                    content="Meeting", priority=priority, due_string="tomorrow 3pm",
                )
                self.assertIn("  Due: tomorrow 3pm", result.stdout.splitlines())
                self.assertIn("  Priority: " + display, result.stdout.splitlines())

    def test_add_accepts_long_due_and_priority_options(self):
        result = run_cli("add", "Meeting", "--due", "next Friday at 6pm", "--priority", "2",
                         "--project-id", "work-1")

        self.assertEqual((result.exit_code, result.stderr), (0, ""))
        self.api.add_task.assert_called_once_with(
            content="Meeting", priority=2, due_string="next Friday at 6pm", project_id="work-1",
        )

    def test_add_accepts_flag_like_content_after_end_of_options(self):
        result = run_cli("add", "--", "-x")

        self.assertEqual((result.exit_code, result.stderr), (0, ""))
        self.api.add_task.assert_called_once_with(content="-x", priority=1)
        self.assertIn("  Content: -x", result.stdout.splitlines())

    def test_add_and_update_preserve_long_multiline_unicode_content(self):
        content = "Réunion 東京 🗓 " * 256 + "\n  bring notes  "

        added = run_cli("add", content)
        updated = run_cli("update", "task-1", "--content", content)

        self.assertEqual((added.exit_code, added.stderr), (0, ""))
        self.assertEqual((updated.exit_code, updated.stderr), (0, ""))
        self.api.add_task.assert_called_once_with(content=content, priority=1)
        self.api.update_task.assert_called_once_with(task_id="task-1", content=content)
        self.assertIn("  Content: " + content + "\n", added.stdout)

    def test_update_flags_work_individually_in_short_and_long_forms(self):
        for short, long, value, fields in (
            ("-c", "--content", "New task name", {"content": "New task name"}),
            ("-d", "--due", "tomorrow 3pm", {"due_string": "tomorrow 3pm"}),
            ("-P", "--priority", "4", {"priority": 4}),
        ):
            for flag in (short, long):
                with self.subTest(flag=flag):
                    self.api.update_task.reset_mock()

                    result = run_cli("update", "task-1", flag, value)

                    self.assertEqual((result.exit_code, result.stderr), (0, ""))
                    self.api.update_task.assert_called_once_with(task_id="task-1", **fields)
                    self.assertIn("Task task-1 updated successfully.", result.stdout)

    def test_invalid_priorities_give_a_parser_error_before_sdk_initialization(self):
        for args in (("add", "Meeting"), ("update", "task-1")):
            for priority in ("0", "5", "-1", "x"):
                with self.subTest(command=args[0], priority=priority):
                    result = run_cli(*args, "-P", priority)

                    self.assertNotEqual(result.exit_code, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("priority", result.stderr)
                    self.assertIn(repr(priority), result.stderr)
                    self.assertRegex(result.stderr, r"invalid (choice|int value)")
                    self.assertNotIn("Traceback", result.stderr)
                    self.client.assert_not_called()
