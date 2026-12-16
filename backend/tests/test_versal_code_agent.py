import unittest

from scripts.versal_code_agent import allowed_path, validate_patch_structure


def make_patch(header_path="backend/app/example.py", old_path=None, new_path=None):
    old_path = old_path or header_path
    new_path = new_path or header_path
    return (
        f"diff --git a/{header_path} b/{header_path}\n"
        "index 1111111..2222222 100644\n"
        f"--- a/{old_path}\n"
        f"+++ b/{new_path}\n"
        "@@ -1 +1 @@\n"
        "-value = 1\n"
        "+value = 2\n"
    )


class CodeAgentPatchValidationTests(unittest.TestCase):
    def test_accepts_matching_allowlisted_patch(self):
        self.assertEqual(
            validate_patch_structure(make_patch()),
            ["backend/app/example.py"],
        )

    def test_rejects_mismatched_old_path(self):
        with self.assertRaisesRegex(ValueError, "old path"):
            validate_patch_structure(
                make_patch(old_path="backend/app/security.py")
            )

    def test_rejects_mismatched_new_path(self):
        with self.assertRaisesRegex(ValueError, "new path"):
            validate_patch_structure(
                make_patch(new_path="backend/app/security.py")
            )

    def test_rejects_protected_file(self):
        with self.assertRaises(ValueError):
            validate_patch_structure(make_patch("backend/app/security.py"))

    def test_rejects_dot_segment_alias_of_protected_file(self):
        self.assertFalse(allowed_path("backend/app/./security.py"))
        with self.assertRaises(ValueError):
            validate_patch_structure(make_patch("backend/app/./security.py"))

    def test_rejects_duplicate_file_headers(self):
        patch = make_patch() + make_patch()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_patch_structure(patch)

    def test_rejects_new_file_patch(self):
        patch = (
            "diff --git a/backend/app/example.py b/backend/app/example.py\n"
            "--- /dev/null\n"
            "+++ b/backend/app/example.py\n"
            "@@ -0,0 +1 @@\n"
            "+value = 2\n"
        )
        with self.assertRaises(ValueError):
            validate_patch_structure(patch)


if __name__ == "__main__":
    unittest.main()
