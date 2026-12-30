"""Tests of the Dart lock file hash, over the file layout 'flutter pub get' leaves behind.

Run with: python3 -m unittest discover -s tests/reuse
"""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from fixtures import ACTIONS, reuse

sys.path.insert(0, str(ACTIONS / 'check-dart'))

import lock_hash  # noqa: E402


class LockHashTest(unittest.TestCase):
  """Builds small checkouts and hashes them."""

  def setUp(self):
    self.root = Path(tempfile.mkdtemp()).resolve()
    self.addCleanup(shutil.rmtree, self.root)
    self.checkout = self.root / 'checkout'
    self.checkout.mkdir()

  def write(self, name, content=''):
    """Writes a file of the checkout."""
    path = self.checkout / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)

  def package(self, directory, lock='a: 1'):
    """A resolved package outside any workspace."""
    self.write(f'{directory}/pubspec.yaml')
    self.write(f'{directory}/.dart_tool/package_config.json', '{}')
    if lock is not None:
      self.write(f'{directory}/pubspec.lock', lock)

  def hash(self, directory='.'):
    """Returns the step output, or '' when it was left unset."""
    output = self.root / 'output'
    output.write_text('')
    env = {'GITHUB_WORKSPACE': str(self.checkout), 'WORKING_DIRECTORY': str(self.checkout / directory),
           'GITHUB_OUTPUT': str(output)}
    with contextlib.redirect_stdout(io.StringIO()):
      self.assertEqual(lock_hash.main(env), 0)
    return output.read_text().removeprefix('hash=').strip()

  def test_the_hash_follows_the_lock(self):
    self.package('.')
    first = self.hash()
    self.assertEqual(len(first), 64)
    self.assertEqual(self.hash(), first)
    self.write('pubspec.lock', 'a: 2')
    self.assertNotEqual(self.hash(), first)

  def test_example_lock_counts(self):
    self.package('.')
    self.package('example')
    first = self.hash()
    self.write('example/pubspec.lock', 'a: 2')
    self.assertNotEqual(self.hash(), first)

  def test_workspace_member_uses_the_root_lock(self):
    self.write('pubspec.yaml')
    self.write('pubspec.lock', 'a: 1')
    self.write('packages/one/pubspec.yaml')
    self.write('packages/one/.dart_tool/pub/workspace_ref.json', json.dumps({'workspaceRoot': '../../../..'}))
    # A stale lock in the member does not stand in for the one pub used.
    self.write('packages/one/pubspec.lock', 'stale')
    first = self.hash('packages/one')
    self.assertTrue(first)
    self.write('pubspec.lock', 'a: 2')
    self.assertNotEqual(self.hash('packages/one'), first)
    (self.checkout / 'pubspec.lock').unlink()
    self.assertEqual(self.hash('packages/one'), '')

  def test_no_lock_leaves_the_hash_blank(self):
    self.assertEqual(self.hash(), '')
    self.package('pkg', lock=None)
    self.assertEqual(self.hash('pkg'), '')
    # A parent's lock is not used unless pub pointed there.
    self.write('pubspec.lock', 'a: 1')
    self.assertEqual(self.hash('pkg'), '')

  def test_workspace_outside_the_checkout_is_refused(self):
    self.write('pubspec.yaml')
    (self.root / 'pubspec.lock').write_text('a: 1')
    self.write('.dart_tool/pub/workspace_ref.json', json.dumps({'workspaceRoot': '../../..'}))
    self.assertEqual(self.hash(), '')

  def test_the_hash_reaches_the_identity(self):
    env = {'ACTION_NAME': 'check-dart', 'ACTION_PATH': str(ACTIONS / 'check-dart'), 'INPUTS': '{}'}
    values = {reuse.compute_identity({**env, 'IDENTITY_EXTRA': value}, 'tree') for value in ('1', '2')}
    self.assertEqual(len(values), 2)


if __name__ == '__main__':
  unittest.main()
