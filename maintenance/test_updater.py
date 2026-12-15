from unittest import TestCase
from unittest.mock import patch

from maintenance import updater as u


class PlannerTests(TestCase):
    sha = "a" * 40
    manifest = (u.PREFIX + "refs/heads/0.9.zip\r\nFlask>=2.2\r\n").encode()

    def run_plan(self, manifest=None, overlap=False, requires=">=3.8", release="0.10.0"):
        def file(ref, name):
            return {
                "README.md": u.PREFIX + "refs/heads/0.10.zip",
                "identity/version.py": f'__version__ = "{release if ref == self.sha else "0.9.2"}"',
                "setup.cfg": f"[metadata]\nname=ms-identity-python\n[options]\npython_requires={requires}\n"
                             "[options.extras_require]\nflask=Flask-Session",
            }[name]

        def api(path, pages=False):
            if not pages:
                return {"sha": self.sha}
            if "/files?" in path:
                return [{"filename": "requirements.txt"}]
            return [{"number": 7}] if overlap else []

        with patch.object(u, "source_file", file), patch.object(u, "api", api):
            return u.plan(self.manifest if manifest is None else manifest, "owner/sample", "main")

    def test_update_then_current(self):
        result, candidate = self.run_plan()
        self.assertEqual(result["status"], "update")
        self.assertEqual(candidate, self.manifest.replace(b"refs/heads/0.9", self.sha.encode()))
        self.assertEqual(self.run_plan(candidate)[0]["status"], "current")

    def test_overlap_leaves_manifest_unchanged(self):
        result, candidate = self.run_plan(overlap=True)
        self.assertEqual((result["status"], candidate), ("overlap", self.manifest))

    def test_blocks_invalid_or_unproven_candidates(self):
        for kwargs in ({"manifest": b"msal==1"}, {"manifest": self.manifest * 2},
                       {"requires": ">=3.9"}, {"release": "0.10.0rc1"}, {"release": "1.0.0"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.run_plan(**kwargs)
