"""公開配布の検証境界を、改変した一時配布物で確認する。通信・配備は行わない。"""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tarfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent


def run(script, *args):
    return subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'scripts' / script), *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True)


def refresh(directory):
    """内容の整合検査を試すため、外側のhashだけを正しく更新する。"""
    manifest = json.loads((directory / 'manifest.json').read_text())
    manifest['artifacts'] = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
                             for name in manifest['artifacts']}
    (directory / 'manifest.json').write_text(json.dumps(manifest))
    names = sorted(list(manifest['artifacts']) + ['manifest.json'])
    (directory / 'SHA256SUMS').write_text(''.join(
        hashlib.sha256((directory / name).read_bytes()).hexdigest() + '  ' + name + '\n' for name in names))


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = run('build_release.py')
        if result.returncode: raise RuntimeError(result.stderr)
        cls.original = ROOT / 'dist/v0.1.0'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='tagging-release-test-')
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name) / 'release'
        shutil.copytree(self.original, self.directory)

    def verify(self, valid=False, *args):
        result = run('verify_release.py', self.directory, *args)
        self.assertEqual(result.returncode == 0, valid, result.stdout + result.stderr)

    def change_json(self, name, key, value):
        path = self.directory / name
        data = json.loads(path.read_text()); data[key] = value
        path.write_text(json.dumps(data))

    def test_valid(self):
        self.verify(True)

    def test_bilingual_primary_documents_are_packaged(self):
        # 配布物の利用者が両言語の説明へ辿れることを、実archiveのbytesで確認する。
        documents = ['README.md', 'README.ja.md', 'INSTRUCTION.md', 'INSTRUCTION.ja.md', 'POLICY.md', 'POLICY.ja.md', 'CHANGELOG.md', 'CHANGELOG.ja.md']
        archive = self.directory / 'konnect-cost-mgmt-tagging-0.1.0.tar.gz'
        with tarfile.open(archive) as package:
            for document in documents:
                member = 'konnect-cost-mgmt-tagging-0.1.0/' + document
                self.assertEqual(package.extractfile(member).read(), (ROOT / document).read_bytes())

    def test_deployment_inputs_are_packaged(self):
        archive = self.directory / 'konnect-cost-mgmt-tagging-0.1.0.tar.gz'
        with tarfile.open(archive) as package:
            for name in ['deploy/streaming.yaml', 'deploy/installed.yaml', 'docker/Dockerfile', '.dockerignore']:
                self.assertEqual(package.extractfile('konnect-cost-mgmt-tagging-0.1.0/' + name).read(), (ROOT / name).read_bytes())

    def test_empty_checksums(self):
        (self.directory / 'SHA256SUMS').write_text('')
        self.verify()

    def test_duplicate_checksums(self):
        path = self.directory / 'SHA256SUMS'
        path.write_text(path.read_text() * 2)
        self.verify()

    def test_manifest_hash(self):
        self.change_json('manifest.json', 'artifacts', {})
        self.verify()

    def test_schema_registration(self):
        for mode in ['streaming', 'installed']:
            self.change_json(mode + '/custom-policy.json', 'schema', 'return {name="other"}')
        refresh(self.directory)
        self.verify()

    def test_installed_schema(self):
        (self.directory / 'installed/schema.lua').write_text('return {}')
        refresh(self.directory)
        self.verify()

    def test_registration_name(self):
        self.change_json('streaming/custom-policy.json', 'name', 'other')
        refresh(self.directory)
        self.verify()

    def test_policy_scope(self):
        for mode in ['streaming', 'installed']:
            self.change_json(mode + '/policy.json', 'global', False)
        refresh(self.directory)
        self.verify()

    def test_policy_difference(self):
        self.change_json('installed/policy.json', 'config', {})
        refresh(self.directory)
        self.verify()

    def test_license(self):
        (self.directory / 'installed/LICENSE').write_text('MIT License')
        refresh(self.directory)
        self.verify()

    def test_extra_file(self):
        (self.directory / 'unexpected.json').write_text('{}')
        self.verify()

    def test_symlink(self):
        path = self.directory / 'installed/LICENSE'
        path.unlink(); path.symlink_to(self.directory / 'streaming/LICENSE')
        self.verify()

    def test_dirty_release(self):
        self.change_json('manifest.json', 'working_tree_dirty', True)
        refresh(self.directory)
        self.verify(False, '--require-clean')

    def test_reproducible(self):
        before = (self.original / 'SHA256SUMS').read_bytes()
        result = run('build_release.py')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, (self.original / 'SHA256SUMS').read_bytes())

    def test_builder_rejects_stale_output(self):
        # repo全体を複写せず、生成先の余分なファイルを検出する入口までだけ実行する。
        root = Path(self.tmp.name) / 'builder'
        (root / 'scripts').mkdir(parents=True)
        shutil.copyfile(ROOT / 'scripts/build_release.py', root / 'scripts/build_release.py')
        plugin = root / 'kong/plugins/cost-mgmt-tagging'; plugin.mkdir(parents=True)
        for name in ['handler.lua', 'schema.lua']:
            shutil.copyfile(ROOT / 'kong/plugins/cost-mgmt-tagging' / name, plugin / name)
        (root / 'kong-plugin-cost-mgmt-tagging-0.1.0-1.rockspec').write_text('')
        output = root / 'dist/v0.1.0'; output.mkdir(parents=True)
        (output / 'private-stale.json').write_text('{}')
        result = subprocess.run([sys.executable, '-I', '-B', str(root / 'scripts/build_release.py')], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('想定外', result.stderr)
        self.assertEqual((output / 'private-stale.json').read_text(), '{}')

    def test_builder_excludes_untracked_source(self):
        root = Path(self.tmp.name) / 'sources'; root.mkdir()
        for name in ['README.md', 'README.ja.md', 'INSTRUCTION.md', 'INSTRUCTION.ja.md', 'POLICY.md', 'POLICY.ja.md', 'CHANGELOG.md', 'CHANGELOG.ja.md', 'LICENSE', 'AGENTS.md', 'CLAUDE.md', '.dockerignore', 'kong-plugin-cost-mgmt-tagging-0.1.0-1.rockspec',
                     'kong/plugins/cost-mgmt-tagging/handler.lua', 'kong/plugins/cost-mgmt-tagging/schema.lua']:
            path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, path)
        (root / 'tests/fixtures').mkdir(parents=True)
        (root / 'tests/fixtures/tracked.json').write_text('{}')
        (root / 'tests/fixtures/private-local.json').write_text('{"sentinel":"local-only"}')
        spec = importlib.util.spec_from_file_location('release_builder', ROOT / 'scripts/build_release.py')
        builder = importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)

        def git(command, **kwargs):
            value = b'tests/fixtures/tracked.json\0' if command[1] == 'ls-files' else 'a' * 40 if command[1] == 'rev-parse' else ''
            return subprocess.CompletedProcess(command, 0, value, '')

        with patch.object(builder, 'ROOT', root), patch.object(builder, 'PLUGIN', root / 'kong/plugins/cost-mgmt-tagging'), patch.object(builder.subprocess, 'run', git):
            builder.main()
        with tarfile.open(root / 'dist/v0.1.0/konnect-cost-mgmt-tagging-0.1.0.tar.gz') as archive:
            names = archive.getnames()
            self.assertIn('konnect-cost-mgmt-tagging-0.1.0/tests/fixtures/tracked.json', names)
            self.assertNotIn('konnect-cost-mgmt-tagging-0.1.0/tests/fixtures/private-local.json', names)

        # 実際のnested directory symlinkに置換し、外部sentinelを収録しない。
        outside = Path(self.tmp.name) / 'outside'; outside.mkdir()
        (outside / 'tracked.json').write_text('{"sentinel":"outside-only"}')
        (root / 'tests/fixtures/tracked.json').unlink()
        (root / 'tests/fixtures/private-local.json').unlink()
        (root / 'tests/fixtures').rmdir()
        (root / 'tests/fixtures').symlink_to(outside, target_is_directory=True)
        archive_path = root / 'dist/v0.1.0/konnect-cost-mgmt-tagging-0.1.0.tar.gz'
        before = archive_path.read_bytes()
        with patch.object(builder, 'ROOT', root), patch.object(builder, 'PLUGIN', root / 'kong/plugins/cost-mgmt-tagging'), patch.object(builder.subprocess, 'run', git):
            with self.assertRaisesRegex(SystemExit, 'symlink'):
                builder.main()
        self.assertEqual(archive_path.read_bytes(), before)

    def test_builder_rejects_plugin_parent_symlink_before_read(self):
        root = Path(self.tmp.name) / 'plugin-parent'; (root / 'scripts').mkdir(parents=True)
        shutil.copyfile(ROOT / 'scripts/build_release.py', root / 'scripts/build_release.py')
        outside = Path(self.tmp.name) / 'outside-plugin'; outside.mkdir()
        (outside / 'handler.lua').write_text('external-sentinel')
        (root / 'kong/plugins').mkdir(parents=True)
        (root / 'kong/plugins/cost-mgmt-tagging').symlink_to(outside, target_is_directory=True)
        result = subprocess.run([sys.executable, '-I', '-B', str(root / 'scripts/build_release.py')], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('symlink', result.stderr)
        self.assertNotIn('external-sentinel', result.stderr)
        self.assertFalse((root / 'dist').exists())


if __name__ == '__main__':
    unittest.main()
