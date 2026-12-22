import re
import unittest
from unittest.mock import patch

import update_scrypted as updater


class ScryptedUpdates(unittest.TestCase):
    def setUp(self):
        self.files = tuple(p.read_text() for p in (updater.APP / "umbrel-app.yml",
                                                  updater.APP / "docker-compose.yml",
                                                  updater.ROOT / "README.md"))
        self.digest = "sha256:" + "a" * 64
        self.image = {"digest": self.digest, "images": [
            {"os": "linux", "architecture": arch} for arch in ("amd64", "arm64")
        ]}

    def test_preserve_packaging_revision_when_image_is_current(self):
        manifest, compose, readme = self.files
        image = re.search(r"v([0-9.]+)-noble-full@(sha256:[a-f0-9]{64})", compose)
        version, digest = image.groups()
        revised = re.sub(r'^version: .*$', f'version: "{version}.2"', manifest, flags=re.MULTILINE)
        files = (revised, compose, readme)
        self.assertEqual(updater.update(*files, version, digest), files)

    def test_update_and_repeat(self):
        version = "99.1.2"
        result = updater.update(*self.files, version, self.digest)
        manifest, compose, readme = result
        self.assertIn(f'version: "{version}"', manifest)
        self.assertIn(f"v{version}-noble-full@{self.digest}", compose)
        self.assertIn(f"| Scrypted | [{version}]({updater.SOURCE}{version}) |", readme)
        self.assertIn("requiresHttps: true", manifest)
        self.assertEqual(updater.update(*result, version, self.digest), result)
        with self.assertRaises(ValueError):
            updater.update(*result, version, "sha256:" + "b" * 64)
        with self.assertRaises(ValueError):
            updater.update(*result, "99.1.1", self.digest)

    def test_reject_incomplete_or_unstable_images(self):
        stable = {"version": "1.2.3"}
        for responses in (
            [{"version": "1.2.3-beta"}],
            [stable, self.image, {"digest": "sha256:" + "b" * 64}],
            [stable, dict(self.image, images=self.image["images"][:1]), self.image],
        ):
            with self.subTest(responses=responses), patch.object(updater, "fetch", side_effect=responses):
                with self.assertRaises(ValueError):
                    updater.stable_image()
