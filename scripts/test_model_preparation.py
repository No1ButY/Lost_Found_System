import copy
import hashlib
from http.client import IncompleteRead
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'ai'))
import check_model
import download_model


class FakeResponse(io.BytesIO):
    def __init__(self, contents, url, content_length=True):
        super().__init__(contents)
        self.url = url
        self.headers = {'Content-Length': str(len(contents))} if content_length else {}

    def geturl(self):
        return self.url


class FakeOpener:
    def __init__(self, contents, content_length=True):
        self.contents = contents
        self.content_length = content_length
        self.urls = []

    def open(self, request, timeout):
        self.urls.append(request.full_url)
        name = urllib.parse.unquote(urllib.parse.urlsplit(request.full_url).path.rsplit('/', 1)[-1])
        return FakeResponse(self.contents[name], request.full_url, self.content_length)


class InterruptedResponse(FakeResponse):
    def read(self, size=-1):
        raise IncompleteRead(b'partial response', 100)


class ModelPreparationTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='lostfound-model-preparation-')
        self.fixture_root = Path(self.temporary.name)
        self.model_root = self.fixture_root / 'models' / check_model.MODEL_NAME
        self.model_root.mkdir(parents=True)
        self.contents = {name: (name + '\n').encode() for name in sorted(check_model.MODEL_FILES)}
        self.manifest = {
            'repository': check_model.REPOSITORY,
            'revision': check_model.REVISION,
            'files': [{'name': name, 'bytes': len(contents), 'sha256': hashlib.sha256(contents).hexdigest()} for name, contents in self.contents.items()],
        }
        self.manifest_path = self.model_root / 'manifest.json'
        self.write_manifest(self.manifest)
        for name, contents in self.contents.items():
            (self.model_root / name).write_bytes(contents)
        self.root_patches = [patch.object(check_model, 'ROOT', self.fixture_root), patch.object(download_model, 'ROOT', self.fixture_root)]
        for root_patch in self.root_patches:
            root_patch.start()
        self.addCleanup(self.temporary.cleanup)
        for root_patch in self.root_patches:
            self.addCleanup(root_patch.stop)

    def write_manifest(self, manifest):
        self.manifest_path.write_text(json.dumps(manifest), encoding='utf-8')

    def entry(self, name='model.safetensors'):
        return next(entry for entry in self.manifest['files'] if entry['name'] == name)

    def prepare(self, opener):
        with patch.object(download_model.urllib.request, 'build_opener', return_value=opener), patch.object(download_model.time, 'sleep'), patch('builtins.print'):
            download_model.download('https://example.com/mirror')

    def assert_no_temporary_files(self):
        self.assertEqual(list(self.model_root.glob('.*.part')), [])

    def test_fixed_source_manifest_has_expected_model_files(self):
        manifest = json.loads((ROOT / 'models' / check_model.MODEL_NAME / 'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['repository'], check_model.REPOSITORY)
        self.assertEqual(manifest['revision'], check_model.REVISION)
        self.assertEqual({entry['name'] for entry in manifest['files']}, check_model.MODEL_FILES)
        weight = next(entry for entry in manifest['files'] if entry['name'] == 'model.safetensors')
        self.assertEqual(weight['bytes'], 204561688)
        self.assertEqual(weight['sha256'], '479441f5aa472bc2f7b7a3043bb7c0d7ce10870650028f712efd5bc9034323f1')

    def test_valid_files_are_reused_without_network_or_changes(self):
        opener = FakeOpener({})
        before = {path.name: path.read_bytes() for path in self.model_root.iterdir()}
        self.prepare(opener)
        self.assertEqual(opener.urls, [])
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.model_root.iterdir()})

    def test_missing_weight_is_repaired_using_pinned_revision(self):
        (self.model_root / 'model.safetensors').unlink()
        manifest_before = self.manifest_path.read_bytes()
        opener = FakeOpener(self.contents)
        self.prepare(opener)
        self.assertEqual(opener.urls, [f'https://example.com/mirror/{check_model.REPOSITORY}/resolve/{check_model.REVISION}/model.safetensors'])
        self.assertEqual((self.model_root / 'model.safetensors').read_bytes(), self.contents['model.safetensors'])
        self.assertEqual(self.manifest_path.read_bytes(), manifest_before)
        self.assert_no_temporary_files()

    def test_same_length_corruption_is_detected_and_repaired(self):
        target = self.model_root / 'config.json'
        target.write_bytes(b'x' * target.stat().st_size)
        self.assertFalse(check_model.valid_file(target, self.entry('config.json')))
        opener = FakeOpener(self.contents)
        self.prepare(opener)
        self.assertEqual(len(opener.urls), 1)
        self.assertEqual(target.read_bytes(), self.contents['config.json'])

    def test_missing_file_has_actionable_offline_error(self):
        (self.model_root / 'tokenizer.json').unlink()
        with self.assertRaisesRegex(ValueError, '准备模型.cmd'):
            check_model.verify()

    def test_size_mismatch_fails_offline_validation(self):
        target = self.model_root / 'config.json'
        target.write_bytes(target.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'config.json'):
            check_model.verify()

    def test_invalid_manifest_shapes_and_versions_fail(self):
        invalid_values = [[], {}, {**self.manifest, 'repository': 'other/model'}, {**self.manifest, 'revision': 'newest'}, {**self.manifest, 'files': []}]
        invalid_bytes = copy.deepcopy(self.manifest)
        invalid_bytes['files'][0]['bytes'] = True
        invalid_values.append(invalid_bytes)
        invalid_hash = copy.deepcopy(self.manifest)
        invalid_hash['files'][0]['sha256'] = 'not-a-checksum'
        invalid_values.append(invalid_hash)
        for manifest in invalid_values:
            with self.subTest(manifest=manifest):
                self.write_manifest(manifest)
                with self.assertRaises(ValueError):
                    check_model.load_manifest()

    def test_manifest_rejects_unknown_parent_and_duplicate_paths(self):
        for invalid_name in ['../outside.txt', 'unknown.json', self.manifest['files'][1]['name']]:
            with self.subTest(name=invalid_name):
                manifest = copy.deepcopy(self.manifest)
                manifest['files'][0]['name'] = invalid_name
                self.write_manifest(manifest)
                with self.assertRaises(ValueError):
                    check_model.load_manifest()

    def test_non_https_and_credential_endpoints_are_rejected(self):
        for endpoint in ['http://example.com', 'file:///models', 'https://user:secret@example.com', 'https://example.com?token=secret', 'https://example.com#fragment']:
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                download_model.checked_endpoint(endpoint)

    def test_non_https_redirect_is_rejected(self):
        handler = download_model.HttpsRedirectHandler()
        with self.assertRaises(ValueError):
            handler.redirect_request(urllib.request.Request('https://example.com'), None, 302, 'Found', {}, 'http://example.com/model')

    def test_hash_failure_preserves_original_and_cleans_temporary_files(self):
        target = self.model_root / 'model.safetensors'
        original = b'original local file'
        target.write_bytes(original)
        corrupted = {**self.contents, 'model.safetensors': b'x' * self.entry()['bytes']}
        with self.assertRaises(RuntimeError):
            self.prepare(FakeOpener(corrupted))
        self.assertEqual(target.read_bytes(), original)
        self.assert_no_temporary_files()

    def test_oversized_stream_without_length_is_rejected(self):
        target = self.model_root / 'model.safetensors'
        original = b'original local file'
        target.write_bytes(original)
        oversized = {**self.contents, 'model.safetensors': self.contents['model.safetensors'] + b'extra'}
        with self.assertRaises(RuntimeError):
            self.prepare(FakeOpener(oversized, content_length=False))
        self.assertEqual(target.read_bytes(), original)
        self.assert_no_temporary_files()

    def test_interrupted_download_preserves_original_and_cleans_temporary_files(self):
        target = self.model_root / 'model.safetensors'
        original = b'original local file'
        target.write_bytes(original)
        opener = FakeOpener(self.contents)
        with patch.object(opener, 'open', side_effect=lambda request, timeout: InterruptedResponse(self.contents['model.safetensors'], request.full_url)), self.assertRaises(RuntimeError):
            self.prepare(opener)
        self.assertEqual(target.read_bytes(), original)
        self.assert_no_temporary_files()

    def test_replace_failure_preserves_original_and_cleans_temporary_files(self):
        target = self.model_root / 'model.safetensors'
        original = b'original local file'
        target.write_bytes(original)
        with patch.object(download_model.os, 'replace', side_effect=PermissionError('simulated file lock')), self.assertRaises(RuntimeError):
            self.prepare(FakeOpener(self.contents))
        self.assertEqual(target.read_bytes(), original)
        self.assert_no_temporary_files()


if __name__ == '__main__':
    unittest.main(verbosity=2)
