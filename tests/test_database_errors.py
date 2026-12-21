"""Žurnāla pārbaude bez datubāzes pieslēguma."""
import os
import unittest
from unittest.mock import patch

import psycopg

import database


class DatabaseErrorTests(unittest.TestCase):
    @patch.dict(os.environ, {"DATABASE_URL": "unused"})
    @patch("database.psycopg.connect")
    def test_connection_errors_log_only_category(self, connect):
        cases = [
            ("format", 'missing "=" after'),
            ("dns", "failed to resolve host"),
            ("timeout", "connection timeout expired"),
            ("pooler", "Tenant or user not found"),
            ("authentication", "password authentication failed for user"),
            ("permission", "permission denied for schema"),
            ("ssl", "SSL error: certificate verify failed"),
            ("connection", "connection refused"),
        ]
        for category, message in cases:
            with self.subTest(category=category):
                error = psycopg.OperationalError(message + " PRIVATE_TEST_MARKER")
                connect.side_effect = error
                with self.assertLogs("database", level="ERROR") as logs:
                    with self.assertRaises(psycopg.OperationalError) as caught:
                        with database.connection():
                            self.fail("Pieslēgumam bija jābeidzas ar kļūdu.")
                self.assertIs(caught.exception, error)
                self.assertEqual(logs.output, [f"ERROR:database:PlanMingle DB: {category}"])
                self.assertNotIn("PRIVATE_TEST_MARKER", repr(logs.records[0].args))
                self.assertIsNone(logs.records[0].exc_info)

    @patch.dict(os.environ, {"DATABASE_URL": "unused"})
    @patch("database.psycopg.connect")
    def test_query_errors_and_validation(self, connect):
        with self.assertLogs("database", level="ERROR") as logs:
            with self.assertRaises(psycopg.ProgrammingError):
                with database.connection():
                    raise psycopg.ProgrammingError("PRIVATE_TEST_MARKER")
        self.assertEqual(logs.output, ["ERROR:database:PlanMingle DB: database"])
        with self.assertNoLogs("database", level="ERROR"):
            with self.assertRaises(ValueError):
                with database.connection():
                    raise ValueError("Ievades kļūda")
