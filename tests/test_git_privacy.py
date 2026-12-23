import unittest
from unittest.mock import patch

import git_privacy as guard


class GitPrivacyTests(unittest.TestCase):
    def test_identity(self):
        for email in [
            "123+p@users.noreply.github.com",
            "noreply@github.com",
            "local@localhost",
        ]:
            guard.check_identity(f"Test <{email}> 123 +0000")
        with self.assertRaises(ValueError):
            guard.check_identity("Test <pilot@example.invalid> 123 +0000")

    def test_message(self):
        with self.assertRaises(ValueError) as caught:
            guard.check_text("Co-authored-by: Test <pilot@example.invalid>")
        self.assertNotIn("@", str(caught.exception))

    def test_annotated_tag(self):
        with patch.object(
            guard,
            "git",
            return_value="object abc\ntagger Test <pilot@example.invalid> 123 +0000\n\nv1",
        ):
            with self.assertRaises(ValueError):
                guard.inspect_object("abc", "tag")

    def test_old_commit_in_history(self):
        with (
            patch.object(
                guard, "git", side_effect=["false", "abc", "commit", "abc\ndef"]
            ),
            patch.object(
                guard, "inspect_object", side_effect=[None, ValueError("blocked")]
            ),
        ):
            with self.assertRaisesRegex(ValueError, "def: blocked"):
                guard.audit(["HEAD"])
