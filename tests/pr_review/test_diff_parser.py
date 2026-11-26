from tools.pr_review.diff_parser import added_line_numbers, build_diff


def test_added_line_numbers_tracks_new_file_lines():
    patch = """@@ -1,2 +1,3 @@
 context
-old
+new
+another
"""
    assert added_line_numbers(patch) == {2, 3}


def test_added_line_numbers_multiple_hunks():
    patch = """@@ -1 +1,2 @@
 a
+b
@@ -10,2 +11,3 @@
 c
+d
 e
"""
    assert added_line_numbers(patch) == {2, 12}


def test_build_diff_contains_filename_and_patch():
    result = build_diff([{"filename": "src/a.py", "patch": "@@ -1 +1 @@\n-old\n+new"}])
    assert "FILE: src/a.py" in result
    assert "+new" in result
