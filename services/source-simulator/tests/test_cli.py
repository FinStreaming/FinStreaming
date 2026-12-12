"""Test the Source Simulator CLI's JSON output and argument validation."""

import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from finstream_source_simulator.__main__ import main


class TestCommandLineInterface(unittest.TestCase):
    def test_generates_json_for_requested_scenario(self) -> None:
        output = StringIO()
        with redirect_stdout(output):
            exit_code = main(["--count", "1", "--seed", "42", "--scenario", "declined"])

        events = json.loads(output.getvalue())

        self.assertEqual(exit_code, 0)
        self.assertEqual(
            [event["event_type"] for event in events],
            ["PAYMENT_INITIATED", "PAYMENT_DECLINED"],
        )

    def test_rejects_negative_count(self) -> None:
        error_output = StringIO()
        with redirect_stderr(error_output), self.assertRaises(SystemExit) as error:
            main(["--count", "-1"])

        self.assertEqual(error.exception.code, 2)
        self.assertIn("--count must be greater than or equal to zero", error_output.getvalue())
