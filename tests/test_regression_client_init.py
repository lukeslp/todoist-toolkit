"""Regression tests for exceptions from the SDK constructor."""

import os
from unittest.mock import patch

from cli_test_support import CliTestCase, run_cli


class ClientInitializationTests(CliTestCase):
    def test_sdk_initialization_error_exits_cleanly(self):
        # The README requires network access. The brief requires clean SDK errors.
        self.client.side_effect = ConnectionError("network unavailable")

        try:
            result = run_cli("tasks")
        except ConnectionError:
            self.fail("SDK client initialization raised ConnectionError out of the CLI.")

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("network unavailable", result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_sdk_initialization_error_redacts_key_for_each_command(self):
        token = f"  {self.token}\t "
        self.client.side_effect = ValueError(f"Invalid credentials ({token}) ({self.token})")

        with patch.dict(os.environ, {"TODOIST_API_KEY": token}):
            for args, message in (
                (("tasks",), "Error fetching tasks"),
                (("projects",), "Error fetching projects"),
                (("add", "Buy groceries"), "Error creating task"),
                (("complete", "task-1"), "Error completing task"),
                (("delete", "task-1"), "Error deleting task"),
                (("get", "task-1"), "Error fetching task"),
                (("update", "task-1", "--content", "Read"), "Error updating task"),
            ):
                with self.subTest(args=args):
                    self.client.reset_mock()

                    result = run_cli(*args)

                    self.assertEqual(result.exit_code, 1)
                    output = result.stdout + result.stderr
                    self.assertIn(f"{message}: Invalid credentials ([redacted]) ([redacted])", output)
                    self.assertNotIn(self.token, output)
                    self.assertNotIn("Traceback", output)
                    self.client.assert_called_once_with(token)
                    self.assertEqual(self.api.mock_calls, [])
