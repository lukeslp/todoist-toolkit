"""Regression tests for clean exits on Ctrl-C."""

from cli_test_support import CliTestCase, run_cli


class InterruptTests(CliTestCase):
    def test_keyboard_interrupt_exits_cleanly(self):
        # The README is silent on interrupts. The brief requires a clean exit.
        self.api.get_tasks.side_effect = KeyboardInterrupt

        try:
            result = run_cli("tasks")
        except KeyboardInterrupt:
            self.fail("KeyboardInterrupt escaped from the CLI.")

        self.assertNotEqual(result.exit_code, 0)
        self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_keyboard_interrupt_exits_130_with_stderr_message(self):
        for args, method in (
            (("tasks",), self.api.get_tasks),
            (("projects",), self.api.get_projects),
            (("add", "Buy groceries"), self.api.add_task),
            (("complete", "task-1"), self.api.complete_task),
            (("delete", "task-1"), self.api.delete_task),
            (("get", "task-1"), self.api.get_task),
            (("update", "task-1", "--content", "Read"), self.api.update_task),
        ):
            with self.subTest(args=args):
                method.side_effect = KeyboardInterrupt

                result = run_cli(*args)

                self.assertEqual(result.exit_code, 130)
                self.assertEqual(result.stdout, "")
                self.assertIn("Interrupted", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_keyboard_interrupt_during_sdk_initialization(self):
        self.client.side_effect = KeyboardInterrupt

        result = run_cli("projects")

        self.assertEqual(result.exit_code, 130)
        self.assertEqual(result.stdout, "")
        self.assertIn("Interrupted", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.api.get_projects.assert_not_called()
