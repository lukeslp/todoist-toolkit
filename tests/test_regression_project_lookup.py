import unittest

from cli_test_support import CliTestCase, cli, make_task, run_cli
from types import SimpleNamespace


class ProjectLookupTests(CliTestCase):
    def projects(self, *names):
        self.api.get_projects.return_value = iter([[
            SimpleNamespace(id=f"p{i}", name=name, parent_id=None) for i, name in enumerate(names)
        ]])

    def test_lookup_matches_unicode_case_equivalents(self):
        # "Straße" and "STRASSE" are the same name once case is ignored.
        self.projects("Home", "Straße")
        self.assertEqual(cli.get_project_id_by_name(self.api, "STRASSE"), "p1")

    def test_lookup_matches_ordinary_case_differences(self):
        for typed in ("work", "WORK", "Work"):
            self.projects("Work")
            self.assertEqual(cli.get_project_id_by_name(self.api, typed), "p0", typed)

    def test_lookup_misses_a_different_name(self):
        self.projects("Work")
        self.assertIsNone(cli.get_project_id_by_name(self.api, "Home"))

    def test_task_filter_uses_the_matching_project(self):
        self.projects("Straße")
        self.api.get_tasks.return_value = iter([[make_task("t1", "Sweep")]])
        result = run_cli("tasks", "-p", "STRASSE")
        self.assertEqual(result.exit_code, 0)
        self.api.get_tasks.assert_called_once_with(project_id="p0")


if __name__ == "__main__":
    unittest.main()
