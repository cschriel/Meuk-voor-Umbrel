import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import update_checkmate as updater

DIGEST = 'sha256:' + 'd' * 64
COMPOSE = '\n'.join([
    '    image: ghcr.io/bluewave-labs/checkmate:v3.12.0@sha256:' + 'a' * 64,
    '    image: ghcr.io/bluewave-labs/capture:v1.4.0@sha256:' + 'b' * 64,
    '    image: mongo:8.0@sha256:' + 'c' * 64,
])
MANIFEST = 'version: "3.12.0.1"\n  Capture 1.4.0 is included\nreleaseNotes: "Old notes"\n'
README = ('| Capture (included with Checkmate) | [1.4.0](https://github.com/bluewave-labs/capture/releases/tag/v1.4.0) |\n'
          '| Checkmate | [3.12.0](https://github.com/bluewave-labs/Checkmate/releases/tag/v3.12.0) |')


class UpdateTests(unittest.TestCase):
    def test_no_release_preserves_packaging_revision(self):
        self.assertEqual(updater.update(MANIFEST, COMPOSE, README, {}), (MANIFEST, COMPOSE, README))

    def test_capture_only_bumps_packaging_revision(self):
        m, c, r = updater.update(MANIFEST, COMPOSE, README, {'capture': ('v1.5.0', DIGEST)})
        self.assertIn('version: "3.12.0.2"', m)
        self.assertIn('Capture 1.5.0 is included', m)
        self.assertIn('[1.5.0]', r)
        self.assertIn('/capture/releases/tag/v1.5.0', r)
        self.assertIn('checkmate:v3.12.0@', c)
        self.assertIn(COMPOSE.splitlines()[-1], c)

    def test_both_updates_reset_packaging_revision(self):
        m, c, r = updater.update(MANIFEST, COMPOSE, README, {'checkmate': ('v3.13.0', DIGEST), 'capture': ('v1.5.0', DIGEST)})
        self.assertIn('version: "3.13.0"', m)
        self.assertIn('checkmate:v3.13.0@' + DIGEST, c)
        self.assertIn('[3.13.0]', r)
        self.assertIn('/Checkmate/releases/tag/v3.13.0', r)
        self.assertIn(COMPOSE.splitlines()[-1], c)

    def test_capture_only_without_existing_revision(self):
        m, _, _ = updater.update(MANIFEST.replace('3.12.0.1', '3.12.0'), COMPOSE, README, {'capture': ('v1.5.0', DIGEST)})
        self.assertIn('version: "3.12.0.1"', m)

    def test_refuse_unstable_downgrade_and_retag(self):
        for tag in ('v3.13.0-rc.1', 'latest', 'v3.11.0', 'v3.12.0'):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                updater.update(MANIFEST, COMPOSE, README, {'checkmate': (tag, DIGEST)})

    def test_reject_bad_digest_and_mismatched_package(self):
        with self.assertRaises(ValueError):
            updater.update(MANIFEST, COMPOSE, README, {'capture': ('v1.5.0', 'invalid')})
        with self.assertRaises(ValueError):
            updater.update(MANIFEST.replace('3.12.0.1', '3.11.0'), COMPOSE, README, {'capture': ('v1.5.0', DIGEST)})

    def registry(self, arches=('amd64', 'arm64'), bad_digest=False, missing_child=False,
                 arm_revision='a' * 40, corrupt_config=False):
        blobs = {}
        def store(obj):
            raw = json.dumps(obj).encode()
            digest = 'sha256:' + hashlib.sha256(raw).hexdigest()
            blobs[digest] = raw
            return digest
        manifests = []
        for arch in arches:
            rev = arm_revision if arch == 'arm64' else 'a' * 40
            labels = {'org.opencontainers.image.revision': rev} if rev else {}
            config = store({'config': {'Labels': labels}})
            child = store({'schemaVersion': 2, 'config': {'digest': config}})
            manifests.append({'platform': {'os': 'linux', 'architecture': arch}, 'digest': child})
        index = json.dumps({'manifests': manifests}).encode()
        index_digest = 'sha256:' + hashlib.sha256(index).hexdigest()
        def fetch(url, headers=None):
            if url == 'https://api.github.com/repos/bluewave-labs/Checkmate/commits/v3.13.0':
                return json.dumps({'sha': 'a' * 40}).encode(), {}
            if '/token?' in url:
                return b'{"token":"test"}', {}
            ref = url.rsplit('/', 1)[-1]
            if ref in blobs:
                if missing_child:
                    raise OSError('Platform image unavailable')
                if corrupt_config and '/blobs/' in url:
                    return b'{}', {}
                return blobs[ref], {'Docker-Content-Digest': ref}
            return index, {'Docker-Content-Digest': DIGEST if bad_digest else index_digest}
        return fetch, index_digest

    def test_verify_both_platforms_and_digest(self):
        fetch, digest = self.registry()
        with patch.object(updater, 'fetch', side_effect=fetch) as mock:
            self.assertEqual(updater.verified_image('capture', 'v1.5.0'), digest)
            self.assertEqual(mock.call_count, 4)

    def test_checkmate_requires_release_commit_on_both_platforms(self):
        fetch, digest = self.registry()
        with patch.object(updater, 'fetch', side_effect=fetch):
            self.assertEqual(updater.verified_image('checkmate', 'v3.13.0'), digest)
        for options, message in [({'arm_revision': 'b' * 40}, 'linux/arm64'),
                                 ({'arm_revision': None}, 'linux/arm64'),
                                 ({'corrupt_config': True}, 'configuration digest')]:
            with self.subTest(options=options):
                fetch, _ = self.registry(**options)
                with patch.object(updater, 'fetch', side_effect=fetch), self.assertRaisesRegex(ValueError, message):
                    updater.verified_image('checkmate', 'v3.13.0')

    def test_refuse_incomplete_or_corrupted_images(self):
        for options, error in [({'arches': ('amd64',)}, ValueError), ({'bad_digest': True}, ValueError), ({'missing_child': True}, OSError)]:
            with self.subTest(options=options):
                fetch, _ = self.registry(**options)
                with patch.object(updater, 'fetch', side_effect=fetch), self.assertRaises(error):
                    updater.verified_image('capture', 'v1.5.0')

    def test_validator_rejects_mount_that_crashed_umbrel(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scripts = root / '.github/scripts'
            scripts.mkdir(parents=True)
            validator = scripts / 'validate_checkmate.rb'
            validator.write_text(Path(__file__).with_name('validate_checkmate.rb').read_text())
            app = root / 'koningkoffie-checkmate'
            app.mkdir()
            (app / 'umbrel-app.yml').write_text('{}')
            (app / 'docker-compose.yml').write_text(json.dumps({'services': {'capture': {'volumes': [
                {'type': 'bind', 'source': '/', 'target': '/host/root', 'read_only': True}
            ]}}}))
            result = subprocess.run(['ruby', str(validator)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Umbrel 1.7.x requires string-form mounts', result.stderr)


if __name__ == '__main__':
    unittest.main()
