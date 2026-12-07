"""Seeded checks of argument round-tripping and pagination invariance."""

import random
import string
from unittest.mock import call

from cli_test_support import CliTestCase, make_task, run_cli


CASES = 300


class CliPropertyTests(CliTestCase):
    def setUp(self):
        super().setUp()
        self.api.add_task.side_effect = lambda content, priority: make_task("task-1", content, priority)
        self.api.update_task.return_value = True

    def test_seeded_content_round_trips_through_add_and_update(self):
        seed = 0xC017E17
        rng = random.Random(seed)
        alphabet = string.ascii_letters + string.digits + " \t\n\"'\\$;&|<>*?`[]{}()!éñ東京🙂🚀"

        for index in range(CASES):
            content = rng.choice(("", "-", "--")) + "".join(rng.choices(alphabet, k=rng.randint(1, 100)))
            context = "seed={:#x}, case={}, content={!r}".format(seed, index, content)
            self.api.reset_mock()

            added = run_cli("add", "--", content)
            updated = run_cli("update", "task-1", "--content=" + content)

            self.assertEqual((added.exit_code, added.stderr), (0, ""), "add: " + context)
            self.assertEqual((updated.exit_code, updated.stderr), (0, ""), "update: " + context)
            self.assertEqual(self.api.method_calls, [
                call.add_task(content=content, priority=1),
                call.update_task(task_id="task-1", content=content),
            ], context)

    def test_seeded_valid_priorities_use_the_api_mapping(self):
        seed = 0xA110
        rng = random.Random(seed)
        display = {1: "P4 (Normal)", 2: "P3", 3: "P2", 4: "P1 (High)"}

        for index in range(CASES):
            priority = rng.randint(1, 4)
            context = "seed={:#x}, case={}, -P {!r}".format(seed, index, str(priority))
            self.api.reset_mock()

            added = run_cli("add", "Buy groceries", "-P", str(priority))
            updated = run_cli("update", "task-1", "-P", str(priority))

            self.assertEqual((added.exit_code, added.stderr), (0, ""), "add: " + context)
            self.assertEqual((updated.exit_code, updated.stderr), (0, ""), "update: " + context)
            self.assertIn("  Priority: " + display[priority], added.stdout.splitlines(), context)
            self.assertEqual(self.api.method_calls, [
                call.add_task(content="Buy groceries", priority=priority),
                call.update_task(task_id="task-1", priority=priority),
            ], context)

    def test_seeded_invalid_priorities_are_rejected(self):
        seed = 0xBAD
        rng = random.Random(seed)

        for index in range(CASES):
            priority = rng.choice((str(rng.randint(-10000, 0)), str(rng.randint(5, 10000)),
                                   "invalid" + str(rng.randint(0, 10000))))
            for command in (("add", "Buy groceries"), ("update", "task-1")):
                args = (*command, "-P", priority)
                context = "seed={:#x}, case={}, argv={!r}".format(seed, index, args)

                result = run_cli(*args)

                self.assertNotEqual(result.exit_code, 0, context)
                self.assertIn("priority", result.stderr, context)
                self.assertIn(repr(priority), result.stderr, context)
                self.assertNotIn("Traceback", result.stdout + result.stderr, context)
                self.assertEqual(self.client.call_count, 0, context)

    def test_seeded_page_splits_keep_the_same_listing(self):
        seed = 0xA6E5
        rng = random.Random(seed)
        tasks = [make_task("task-{}".format(i), "Task {} 東京".format(i), i % 4 + 1,
                           "next Friday" if i % 2 else None) for i in range(24)]
        self.api.get_tasks.return_value = iter([tasks])
        expected = run_cli("tasks")
        self.assertEqual((expected.exit_code, expected.stderr), (0, ""),
                         "seed={:#x}, single-page input={!r}".format(seed, tasks))

        for index in range(CASES):
            cuts = sorted(rng.choices(range(len(tasks) + 1), k=rng.randint(0, 24)))
            boundaries = [0, *cuts, len(tasks)]
            pages = [tasks[start:end] for start, end in zip(boundaries, boundaries[1:])]
            page_ids = [[task.id for task in page] for page in pages]
            context = "seed={:#x}, case={}, page task IDs={!r}".format(seed, index, page_ids)
            self.api.get_tasks.return_value = (iter(page) for page in pages)

            self.assertEqual(run_cli("tasks"), expected, context)
