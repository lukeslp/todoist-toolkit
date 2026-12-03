"""Shared offline SDK stand-in and CLI runner."""

import contextlib
import importlib
import io
import os
import sys
import types
import unittest
from collections import namedtuple
from unittest.mock import Mock, patch


# Import without installing the SDK or constructing a real client.
sdk = types.ModuleType("todoist_api_python")
sdk_api = types.ModuleType("todoist_api_python.api")
sdk_api.TodoistAPI = Mock()
with patch.dict(sys.modules, {sdk.__name__: sdk, sdk_api.__name__: sdk_api}):
    cli = importlib.import_module("todoist_cli")
# patch.dict restores the module cache, so keep the CLI loaded with the stand-in.
sys.modules[cli.__name__] = cli


CliResult = namedtuple("CliResult", "stdout stderr exit_code")


def run_cli(*args):
    stdout = io.StringIO()
    stderr = io.StringIO()
    exit_code = 0
    with patch.object(sys, "argv", ["todoist", *args]), \
            contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            cli.main()
        except SystemExit as error:
            exit_code = error.code
    return CliResult(stdout.getvalue(), stderr.getvalue(), exit_code)


def make_task(task_id, content, priority=1, due=None):
    return types.SimpleNamespace(
        id=task_id, content=content, priority=priority,
        due=types.SimpleNamespace(string=due) if due is not None else None,
        created_at="2026-02-14", description="", labels=[],
    )


class CliTestCase(unittest.TestCase):
    token = "offline-test-token"

    def setUp(self):
        env_patch = patch.dict(os.environ, {"TODOIST_API_KEY": self.token}, clear=True)
        env_patch.start()
        self.addCleanup(env_patch.stop)

        self.api = Mock(spec=[
            "get_tasks", "get_projects", "add_task", "complete_task",
            "delete_task", "get_task", "update_task",
        ])
        api_patch = patch.object(cli, "TodoistAPI", return_value=self.api)
        self.client = api_patch.start()
        self.addCleanup(api_patch.stop)
