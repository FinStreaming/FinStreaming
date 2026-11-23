import unittest

from tools.pr_review.diff_parser import changed_lines_from_patch, extract_patch_context


class DiffParserTests(unittest.TestCase):
    def test_tracks_added_and_modified_lines(self):
        patch = """@@ -1,3 +1,4 @@
 one
-two
+two changed
+three
 four"""
        self.assertEqual(changed_lines_from_patch(patch), {2, 3})

    def test_deleted_lines_do_not_count(self):
        patch = """@@ -10,2 +10,1 @@
 keep
-remove"""
        self.assertEqual(changed_lines_from_patch(patch), set())

    def test_context_truncation(self):
        files = [{"filename": "a.py", "patch": "+" + ("x" * 1000)}]
        text, truncated = extract_patch_context(files, max_chars=400)
        self.assertTrue(truncated)
        self.assertLessEqual(len(text), 500)


if __name__ == "__main__":
    unittest.main()
