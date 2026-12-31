"""Offline checks for runner failures observed in release v0.29.5."""

import unittest
from unittest.mock import Mock, patch

from macos import allocation_failure, qualify

UNASSIGNED = dict(id=1, runner_id=0, runner_name="", steps=[], conclusion="cancelled")
REASON = [
    {
        "message": "The job was not acquired by Runner of type hosted even after multiple attempts"
    }
]
START = dict(workflow_run_id=123, html_url="https://github.com/example")
FAIL = dict(run_attempt=1, status="completed", conclusion="failure")
BLOCKED = [{"jobs": [UNASSIGNED]}, REASON]


@patch.dict("os.environ", GITHUB_SHA="abc", TAG="v1")
class RetryTests(unittest.TestCase):
    def test_capacity_only(self):
        self.assertTrue(allocation_failure(UNASSIGNED, REASON))
        for args in (dict(runner_id=123), dict(runner_name="Mac"), dict(steps=[{}])):
            self.assertFalse(allocation_failure({**UNASSIGNED, **args}, REASON))
        self.assertFalse(allocation_failure(UNASSIGNED, []))

    def test_third_attempt_success(self):
        api = Mock(
            side_effect=[
                START,
                FAIL,
                *BLOCKED,
                {},
                FAIL,
                dict(FAIL, run_attempt=2),
                *BLOCKED,
                {},
                dict(FAIL, run_attempt=3, conclusion="success"),
            ]
        )
        sleep = Mock()
        qualify(api, sleep, Mock())
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [30, 15, 60])
        self.assertEqual(
            api.call_args_list[0].args[1]["inputs"], {"sha": "abc", "tag": "v1"}
        )
        posts = [c.args[0] for c in api.call_args_list if len(c.args) == 2]
        self.assertEqual(posts[1:], ["actions/runs/123/rerun-failed-jobs"] * 2)

    def test_exhaustion(self):
        api = Mock(
            side_effect=[
                START,
                FAIL,
                *BLOCKED,
                {},
                dict(FAIL, run_attempt=2),
                *BLOCKED,
                {},
                dict(FAIL, run_attempt=3),
                *BLOCKED,
            ]
        )
        with self.assertRaisesRegex(RuntimeError, "after 3 attempts"):
            qualify(api, Mock(), Mock())

    def test_no_retry_for_test_failure_or_user_cancellation(self):
        for tail in (
            [FAIL, {"jobs": [dict(UNASSIGNED, runner_id=2, conclusion="failure")]}, []],
            [dict(FAIL, conclusion="cancelled")],
        ):
            sleep = Mock()
            with self.assertRaises(RuntimeError):
                qualify(Mock(side_effect=[START, *tail]), sleep, Mock())
            sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
