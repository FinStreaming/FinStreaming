import unittest

from tools.pr_review.schemas import normalize_finding
from tools.pr_review.report_generator import make_inline_comments, deduplicate


class SchemaTests(unittest.TestCase):
    def test_normalizes_finding(self):
        item = normalize_finding({
            "title": "Missing validation",
            "file": "src/events.py",
            "line": "12",
            "severity": "high",
            "problem": "Invalid input is accepted",
        })
        self.assertEqual(item["severity"], "HIGH")
        self.assertEqual(item["line"], 12)

    def test_rejects_incomplete_finding(self):
        self.assertIsNone(normalize_finding({"title": "No path"}))

    def test_inline_comment_only_on_changed_line(self):
        finding = normalize_finding({
            "title": "Issue",
            "file": "src/events.py",
            "line": 12,
            "problem": "Problem",
            "recommendation": "Fix it",
        })
        comments = make_inline_comments([finding], {"src/events.py": {12}})
        self.assertEqual(len(comments), 1)
        self.assertEqual(comments[0]["line"], 12)

    def test_deduplicates(self):
        finding = normalize_finding({
            "title": "Issue", "file": "a.py", "line": 2, "problem": "Problem"
        })
        self.assertEqual(len(deduplicate([finding, finding])), 1)


if __name__ == "__main__":
    unittest.main()
