"""Regression tests for credentials in SDK errors."""

import os
from unittest.mock import patch
from urllib.error import HTTPError

from cli_test_support import CliTestCase, run_cli


class TokenRedactionTests(CliTestCase):
    def test_sdk_error_does_not_disclose_key(self):
        # Token redaction is required by the test brief. The README only covers setup.
        self.api.get_tasks.side_effect = HTTPError(
            "https://api.example.invalid/tasks", 401,
            "Unauthorized (Authorization: Bearer " + self.token + ")", None, None,
        )

        result = run_cli("tasks")

        self.assertNotEqual(result.exit_code, 0)
        output = result.stdout + result.stderr
        self.assertIn("Error fetching tasks", output)
        self.assertNotIn("Traceback", output)
        self.assertFalse(self.token in output, "The CLI printed the API token from the SDK error.")

    def test_sdk_error_redacts_repeated_raw_and_stripped_keys(self):
        token = f"  {self.token}.+[abc]\t "
        stripped = token.strip()
        self.api.add_task.side_effect = ConnectionError(
            f"Unauthorized ({token}) ({stripped}) ({token}) ({stripped})"
        )

        with patch.dict(os.environ, {"TODOIST_API_KEY": token}):
            result = run_cli("add", "Buy groceries")

        self.assertEqual(result.exit_code, 1)
        output = result.stdout + result.stderr
        self.assertNotIn(stripped, output)
        self.assertIn("Unauthorized ([redacted]) ([redacted]) ([redacted]) ([redacted])", output)

    def test_sdk_error_redacts_key_in_exception_repr(self):
        class ReprError(Exception):
            def __str__(self):
                return repr(self)

        self.api.get_task.side_effect = ReprError(f"Unauthorized for {self.token}")

        result = run_cli("get", "task-1")

        self.assertEqual(result.exit_code, 1)
        output = result.stdout + result.stderr
        self.assertIn("ReprError('Unauthorized for [redacted]')", output)
        self.assertNotIn(self.token, output)

    def test_sdk_error_does_not_disclose_key_in_chained_cause(self):
        def get_projects():
            try:
                raise ValueError(f"Unauthorized for {self.token}")
            except ValueError as cause:
                raise ConnectionError("network unavailable") from cause

        self.api.get_projects.side_effect = get_projects

        result = run_cli("projects")

        self.assertEqual(result.exit_code, 1)
        output = result.stdout + result.stderr
        self.assertIn("network unavailable", output)
        self.assertNotIn(self.token, output)
        self.assertNotIn("Traceback", output)
