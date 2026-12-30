"""Tests of result directories, path containment and crafted markers.

Run with: python3 -m unittest discover -s tests/reuse
"""

import hashlib
import io
import json
import os
import subprocess
import unittest
import zipfile

from fixtures import ReuseFixture, reuse

TREE_FILES = {
  'build/test-results/test/TEST-a.xml': b'<testsuite/>',
  'build/test-results/test/binary/results.bin': b'\x00\x01',
  'build/test-results/test/binary/output.bin': b'',
}


class ResultsTest(ReuseFixture):
  """Drives 'pack' and 'lookup' with directory entries and unsafe paths.
  """

  def write(self, root, files):
    """Writes {relative name: content} under a directory."""
    for name, content in files.items():
      path = root / name
      path.parent.mkdir(parents=True, exist_ok=True)
      path.write_bytes(content)

  def entry_env(self, directory, entries, workspace=None, **overrides):
    """The environment of an action with the given RESULT_FILES entries."""
    env = self.env(directory, RESULT_FILES='\n'.join(entries), **overrides)
    if workspace:
      env['GITHUB_WORKSPACE'] = str(workspace)
    return env

  def pack(self, env):
    """Packs and serves the marker; returns the staging directory or None."""
    env['IDENTITY'] = reuse.compute_identity(env, self.tree)
    outputs, _ = self.run_command(env, 'pack')
    if 'path' not in outputs:
      return None
    staging = reuse.Path(outputs['path'])
    self.serve(staging)
    return staging

  def craft(self, env, files):
    """Serves a marker with a valid identity and hashes but arbitrary names."""
    identity = reuse.compute_identity(env, self.tree)
    manifest = {'identity': identity, 'files': {n: hashlib.sha256(c).hexdigest() for n, c in files.items()}}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
      archive.writestr('marker.json', json.dumps(manifest))
      for name, content in files.items():
        archive.writestr(f'files/{name}', content)
    self.api.zip = buffer.getvalue()

  def lookup(self, env):
    """Runs a lookup and tells whether it hit."""
    return self.run_command(env, 'lookup')[0].get('hit') == 'true'

  def snapshot(self):
    """Every path of the temporary area that a restore could touch."""
    return sorted(str(p) for p in self.root.rglob('*') if p.name not in ('output', 'summary') and '.git' not in p.parts)

  def test_directory_roundtrip_removes_stale_files(self):
    entries = ['build/test-results/', 'report.xml']
    self.write(self.producer, {**TREE_FILES, 'report.xml': b'<report/>'})
    self.assertIsNotNone(self.pack(self.entry_env(self.producer, entries)))
    self.write(self.consumer, {'build/test-results/stale.xml': b'old', 'build/keep.txt': b'keep'})
    self.assertTrue(self.lookup(self.entry_env(self.consumer, entries)))
    for name, content in TREE_FILES.items():
      self.assertEqual((self.consumer / name).read_bytes(), content)
    self.assertFalse((self.consumer / 'build/test-results/stale.xml').exists())
    self.assertTrue((self.consumer / 'build/keep.txt').exists())

  def test_empty_or_missing_directory_is_not_stored(self):
    env = self.entry_env(self.producer, ['out/'])
    self.assertIsNone(self.pack(env))
    (self.producer / 'out' / 'nested').mkdir(parents=True)
    self.assertIsNone(self.pack(env))
    (self.producer / 'out' / 'empty').write_bytes(b'')
    self.assertIsNone(self.pack(env))

  def test_symlinks_are_not_stored(self):
    outside = self.root / 'secret'
    outside.write_bytes(b'secret')
    self.write(self.producer, {'out/a.xml': b'a', 'real.xml': b'r'})
    os.symlink(outside, self.producer / 'out' / 'link')
    self.assertIsNone(self.pack(self.entry_env(self.producer, ['out/'])))
    os.symlink(self.producer / 'real.xml', self.producer / 'linked.xml')
    self.assertIsNone(self.pack(self.entry_env(self.producer, ['linked.xml'])))
    os.symlink(self.root, self.producer / 'away')
    self.assertIsNone(self.pack(self.entry_env(self.producer, ['away/secret'])))

  def test_unsafe_entries_are_neither_stored_nor_restored(self):
    (self.root / 'outside.xml').write_bytes(b'x')
    self.write(self.producer, {'a.xml': b'a'})
    for entry in (str(self.producer / 'a.xml'), '../outside.xml', '.git/HEAD', '.GIT/config', './', '../', '/'):
      with self.subTest(entry):
        env = self.entry_env(self.producer, [entry])
        self.assertIsNone(self.pack(env))
        self.craft(env, {'a.xml': b'a'})
        self.assertFalse(self.lookup(env))

  def test_directory_with_tracked_files_is_left_alone(self):
    for root in (self.producer, self.consumer):
      self.write(root, {'src/main.go': b'package main\n'})
    subprocess.run(['git', '-C', str(self.producer), 'add', 'src'], check=True)
    self.assertIsNone(self.pack(self.entry_env(self.producer, ['src/'])))
    subprocess.run(['git', '-C', str(self.consumer), 'add', 'src'], check=True)
    env = self.entry_env(self.consumer, ['src/'])
    self.craft(env, {'src/other.go': b'x'})
    self.assertFalse(self.lookup(env))
    self.assertEqual((self.consumer / 'src/main.go').read_bytes(), b'package main\n')

  def test_crafted_names_write_nothing(self):
    self.write(self.consumer, {'out/old': b'old'})
    env = self.entry_env(self.consumer, ['out/', 'report.xml'])
    good = {'out/a': b'a', 'report.xml': b'r'}
    cases = {
      'traversal': 'out/../../evil', 'parent': '../evil', 'absolute': str(self.root / 'evil'), 'git': '.git/hooks/x',
      'nested git': 'out/.git/config', 'unexpected': 'evil', 'not canonical': 'out//a2',
      'file as directory': 'out/a/b',
    }
    before = self.snapshot()
    for label, name in cases.items():
      with self.subTest(label):
        self.craft(env, {**good, name: b'evil'})
        self.assertFalse(self.lookup(env))
        self.assertEqual(self.snapshot(), before)
    for label, files in (('missing plain', {'out/a': b'a'}), ('empty directory', {'report.xml': b'r'})):
      with self.subTest(label):
        self.craft(env, files)
        self.assertFalse(self.lookup(env))
        self.assertEqual(self.snapshot(), before)
    self.craft(env, good)
    self.assertTrue(self.lookup(env))

  def test_corrupt_file_or_blocked_target_writes_nothing(self):
    env = self.entry_env(self.consumer, ['lcov.info', 'sub/report.xml'])
    self.craft(env, {'lcov.info': b'SF:a\nend_of_record\n', 'sub/report.xml': b''})
    self.assertFalse(self.lookup(env))
    self.assertFalse((self.consumer / 'lcov.info').exists())
    self.craft(env, {'lcov.info': b'SF:a\nend_of_record\n', 'sub/report.xml': b'r'})
    (self.consumer / 'sub').write_bytes(b'a file where a directory must go')
    self.assertFalse(self.lookup(env))
    self.assertFalse((self.consumer / 'lcov.info').exists())

  def test_parent_paths_inside_the_checkout(self):
    entries = ['../build/reports/jacoco.xml', '../build/results/']
    for root in (self.producer, self.consumer):
      (root / 'android').mkdir()
    self.write(self.producer, {'build/reports/jacoco.xml': b'<report/>', 'build/results/t.xml': b't'})
    directory = str(self.producer / 'android')
    staging = self.pack(self.entry_env(directory, entries, workspace=self.producer))
    self.assertTrue((staging / 'files' / 'build' / 'reports' / 'jacoco.xml').is_file())
    env = self.entry_env(str(self.consumer / 'android'), entries, workspace=self.consumer)
    self.assertTrue(self.lookup(env))
    self.assertEqual((self.consumer / 'build/reports/jacoco.xml').read_bytes(), b'<report/>')
    self.assertEqual((self.consumer / 'build/results/t.xml').read_bytes(), b't')

  def test_extra_identity(self):
    env = self.env(self.consumer)
    base = reuse.compute_identity(env, self.tree)
    one = reuse.compute_identity({**env, 'IDENTITY_EXTRA': 'rustc 1.90.0'}, self.tree)
    two = reuse.compute_identity({**env, 'IDENTITY_EXTRA': 'rustc 1.91.0'}, self.tree)
    self.assertEqual(len({base, one, two}), 3)

  def test_unknown_extra_identity_neither_reuses_nor_stores(self):
    self.store()
    for value in ('', '\n'):
      outputs, log = self.run_command(self.env(self.consumer, IDENTITY_EXTRA=value), 'lookup')
      self.assertEqual(outputs, {})
      self.assertIn('unknown', log)

  def test_coverage_artifact_name_is_not_part_of_the_identity(self):
    base = reuse.compute_identity(self.env(self.consumer), self.tree)
    other = self.env(self.consumer, inputs={'coverage-artifact-name': 'x'})
    self.assertEqual(reuse.compute_identity(other, self.tree), base)


if __name__ == '__main__':
  unittest.main()
