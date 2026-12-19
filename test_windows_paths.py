import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("check_windows_paths.py")

class GitTreeTests(unittest.TestCase):
    def git(self, *args, data=None):
        return subprocess.run(["git", "-C", self.temp.name, *args], input=data,
                              capture_output=True, check=True).stdout.strip()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.git("init", "--bare")
        self.blob = self.git("hash-object", "-w", "--stdin", data=b"inert fixture\n")

    def tree(self, *entries):
        raw = b"".join(mode + b" " + kind + b" " + obj + b"\t" + name + b"\0"
                       for mode, kind, obj, name in entries)
        return self.git("mktree", "-z", data=raw).decode()

    def blobs(self, *names):
        return self.tree(*[(b"100644", b"blob", self.blob, x.encode()) for x in names])

    def run_check(self, ref):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", self.temp.name, "--ref", ref],
            capture_output=True, text=True, check=False,
        )

    def test_valid_utf8_names(self):
        r = self.run_check(self.blobs("catalog.json", "café file.md", "COM10.txt"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["issues"], [])

    def test_colon_in_model_filename(self):
        r = self.run_check(self.blobs("deepseek-v4.1-flash:free.json"))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)["issues"],
                         [{"path": "deepseek-v4.1-flash:free.json", "reason": "invalid-character"}])

    def test_reserved_names_and_trailing_periods(self):
        r = self.run_check(self.blobs("Nul.txt", "LPT²", "trail.", "space "))
        self.assertEqual(r.returncode, 1)
        reasons = {entry["path"]: entry["reason"] for entry in json.loads(r.stdout)["issues"]}
        self.assertEqual(reasons, {"Nul.txt": "reserved-device-name", "LPT²": "reserved-device-name",
                                   "trail.": "trailing-space-or-period", "space ": "trailing-space-or-period"})

    def test_invalid_directory_reported_once(self):
        inner = self.blobs("neutral.txt")
        root = self.tree((b"040000", b"tree", inner.encode(), b"bad:dir"))
        r = self.run_check(root)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)["issues"],
                         [{"path": "bad:dir", "reason": "invalid-character"}])

    def test_sibling_case_collision_reports_both_spellings(self):
        r = self.run_check(self.blobs("Candidate.mo", "candidate.mo", "unrelated.mo"))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)["issues"], [
            {"path": "Candidate.mo", "reason": "case-collision"},
            {"path": "candidate.mo", "reason": "case-collision"},
        ])

    def test_distinct_children_still_collide_when_directories_differ_by_case(self):
        first, second = self.blobs("first.txt"), self.blobs("second.txt")
        root = self.tree((b"040000", b"tree", first.encode(), b"Source"),
                         (b"040000", b"tree", second.encode(), b"source"))
        r = self.run_check(root)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)["issues"], [
            {"path": "Source", "reason": "case-collision"},
            {"path": "source", "reason": "case-collision"},
        ])

    def test_blob_and_tree_can_collide(self):
        child = self.blobs("old.txt")
        root = self.tree((b"100644", b"blob", self.blob, b"Readme"),
                         (b"040000", b"tree", child.encode(), b"README"))
        r = self.run_check(root)
        self.assertEqual(r.returncode, 1)
        self.assertEqual({entry["path"] for entry in json.loads(r.stdout)["issues"]},
                         {"Readme", "README"})

    def test_same_basename_in_different_directories_is_allowed(self):
        root = self.tree((b"040000", b"tree", self.blobs("Name.so").encode(), b"src"),
                         (b"040000", b"tree", self.blobs("name.so").encode(), b"test"))
        r = self.run_check(root)
        self.assertEqual(r.returncode, 0, r.stderr)


    def test_invalid_ref_distinct_from_clean(self):
        r = self.run_check("no-such-ref")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Could not read Git tree", r.stderr)

if __name__ == "__main__":
    unittest.main()
