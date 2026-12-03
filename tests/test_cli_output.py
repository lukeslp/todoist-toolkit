"""Paginated task and project listings and task detail output."""

from types import SimpleNamespace

from cli_test_support import CliTestCase, make_task, run_cli


class OutputTests(CliTestCase):
    def test_task_rows_preserve_page_order_and_display_fields(self):
        # The CLI documents the columns in format_task_row and uses "No Date" for an undated task.
        content = "  Réunion 東京 🗓 " * 120 + "\n  bring notes  "
        tasks = [
            make_task("task-3", "Buy groceries", 4, "tomorrow 3pm"),
            make_task("task-1", content, 2),
            make_task("task-2", "Read", 3, "next Friday"),
        ]
        for pages in ((tasks,), (tasks[:1], [], tasks[1:])):
            with self.subTest(page_lengths=[len(page) for page in pages]):
                self.api.get_tasks.return_value = (iter(page) for page in pages)

                result = run_cli("tasks")

                self.assertEqual((result.exit_code, result.stderr), (0, ""))
                header, _, first, second, continuation, third = result.stdout.splitlines()
                self.assertEqual(header.split(), ["ID", "|", "Priority", "|", "Due", "|", "Content"])
                for row, expected in (
                    (first, ("task-3", "P1 (High)", "tomorrow 3pm", "Buy groceries")),
                    (second + "\n" + continuation, ("task-1", "P3", "No Date", content)),
                    (third, ("task-2", "P2", "next Friday", "Read")),
                ):
                    task_id, priority, due, task_content = row.split(" | ", 3)
                    self.assertEqual((task_id.strip(), priority.strip(), due.strip(), task_content), expected)

    def test_project_rows_preserve_page_order(self):
        projects = [
            SimpleNamespace(id="z", name="Home"),
            SimpleNamespace(id="a", name="Équipe 東京", parent_id="z"),
            SimpleNamespace(id="b", name="Work"),
        ]
        for pages in ((projects,), (projects[:2], [], projects[2:])):
            with self.subTest(page_lengths=[len(page) for page in pages]):
                self.api.get_projects.return_value = (iter(page) for page in pages)

                result = run_cli("projects")

                self.assertEqual((result.exit_code, result.stderr), (0, ""))
                header, _, *rows = result.stdout.splitlines()
                self.assertEqual(header.split(), ["ID", "|", "Name"])
                normalized = [tuple(column.strip() for column in row.split(" | ", 1)) for row in rows]
                self.assertEqual(normalized, [("z", "Home"), ("a", "Équipe 東京"), ("b", "Work")])

    def test_only_empty_pages_have_no_results(self):
        for command, method, message in (
            ("tasks", self.api.get_tasks, "No active tasks found."),
            ("projects", self.api.get_projects, "No projects found."),
        ):
            with self.subTest(command=command):
                method.return_value = (iter(page) for page in ([], []))

                result = run_cli(command)

                self.assertEqual((result.exit_code, result.stderr), (0, ""))
                self.assertEqual(result.stdout.strip(), message)

    def test_get_displays_priority_and_due_date_for_requested_id(self):
        for due in ("next Friday", None):
            with self.subTest(due=due):
                self.api.get_task.reset_mock()
                self.api.get_task.return_value = make_task("task-7", "Review plans", 4, due)

                result = run_cli("get", "task-7")

                self.assertEqual((result.exit_code, result.stderr), (0, ""))
                fields = dict(line.strip().split(":", 1) for line in result.stdout.splitlines()[2:])
                self.assertEqual(fields["ID"].strip(), "task-7")
                self.assertEqual(fields["Content"].strip(), "Review plans")
                self.assertEqual(fields["Priority"].strip(), "P1 (High)")
                self.assertEqual(fields["Due"].strip(), due if due is not None else "No date")
                self.api.get_task.assert_called_once_with(task_id="task-7")
