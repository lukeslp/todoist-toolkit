"""Credential handling and failures at the SDK boundary."""

import os
from unittest.mock import patch
from urllib.error import HTTPError

from cli_test_support import CliTestCase, run_cli


OPERATIONS = (
    (("tasks",), "get_tasks", "Error fetching tasks"),
    (("tasks", "-p", "Work"), "get_projects", "Error fetching tasks"),
    (("projects",), "get_projects", "Error fetching projects"),
    (("add", "Buy groceries"), "add_task", "Error creating task"),
    (("complete", "task-1"), "complete_task", "Error completing task"),
    (("delete", "task-1"), "delete_task", "Error deleting task"),
    (("get", "task-1"), "get_task", "Error fetching task"),
    (("update", "task-1", "--content", "Read"), "update_task", "Error updating task"),
)


class CredentialTests(CliTestCase):
    def test_missing_or_empty_key_fails_before_any_sdk_call(self):
        for environment in ({}, {"TODOIST_API_KEY": ""}):
            with patch.dict(os.environ, environment, clear=True):
                for args, _, _ in OPERATIONS:
                    with self.subTest(args=args, environment=environment):
                        self.client.reset_mock()

                        result = run_cli(*args)

                        self.assertNotEqual(result.exit_code, 0)
                        self.assertIn("TODOIST_API_KEY environment variable not set", result.stdout + result.stderr)
                        self.assertNotIn("Traceback", result.stdout + result.stderr)
                        self.client.assert_not_called()

    def test_key_with_whitespace_reaches_client_unchanged_without_being_printed(self):
        # The README is silent on whitespace. get_api_key returns the environment value.
        token = "  offline test token\t "
        self.api.get_tasks.return_value = iter([])

        with patch.dict(os.environ, {"TODOIST_API_KEY": token}):
            result = run_cli("tasks")

        self.assertEqual((result.exit_code, result.stderr), (0, ""))
        self.client.assert_called_once_with(token)
        self.assertNotIn(token.strip(), result.stdout + result.stderr)


class SdkErrorTests(CliTestCase):
    def test_each_sdk_operation_reports_network_404_and_401_errors(self):
        url = "https://api.example.invalid"
        for args, method_name, message in OPERATIONS:
            method = getattr(self.api, method_name)
            for error, error_args, detail in (
                (ConnectionError, ("network unavailable",), "network unavailable"),
                (HTTPError, (url, 404, "Not Found", None, None), "404"),
                (HTTPError, (url, 401, "Unauthorized", None, None), "401"),
            ):
                with self.subTest(args=args, error=detail):
                    method.reset_mock()
                    method.side_effect = error(*error_args)

                    result = run_cli(*args)

                    self.assertNotEqual(result.exit_code, 0)
                    output = result.stdout + result.stderr
                    self.assertIn(message, output)
                    self.assertIn(detail, output)
                    self.assertNotIn("Traceback", output)
                    self.assertNotIn(self.token, output)
                    method.assert_called_once()

    def test_failed_update_is_reported(self):
        # The README leaves the SDK's false result unspecified, so exercise it
        # alongside the existing false-result checks for complete and delete.
        self.api.update_task.return_value = False

        result = run_cli("update", "task-1", "--content", "Read")

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("Could not update task task-1", result.stdout + result.stderr)
