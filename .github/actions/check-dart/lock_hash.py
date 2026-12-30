#!/usr/bin/env python3
"""Hashes the dependencies 'flutter pub get' resolved, for the identity of a reusable result.

Run after 'flutter pub get'. Writes 'hash=<sha256>' to GITHUB_OUTPUT, or nothing when the lock file
pub used cannot be determined, which makes reuse.py run the checks in full and store nothing.

It covers the lock file of the package (or of its pub workspace) and every other lock file under the
working directory, such as the one of 'example/', which 'flutter pub get' resolves too.
"""

import hashlib
import json
import os
import sys
from pathlib import Path

# Generated directories, which hold no lock file of a resolved package.
SKIPPED = ('.git', '.dart_tool', 'build')


def raise_error(error):
  """Makes os.walk fail instead of skipping what it cannot read."""
  raise error


def used_lock(start, root):
  """Returns the lock file pub used for the package at or above 'start', inside the checkout."""
  packages = (d for d in (start, *start.parents) if d.is_relative_to(root) and (d / 'pubspec.yaml').is_file())
  package = next(packages, None)
  if package is None:
    raise ValueError('no pubspec.yaml between the working directory and the checkout root')
  reference = package / '.dart_tool' / 'pub' / 'workspace_ref.json'
  if reference.is_file():
    # Written by pub for every member of a workspace; relative to the reference's directory.
    workspace = (reference.parent / json.loads(reference.read_text(encoding='utf-8'))['workspaceRoot']).resolve()
  elif (package / '.dart_tool' / 'package_config.json').is_file():
    workspace = package
  else:
    raise ValueError('pub left no trace of where it resolved this package')
  lock = (workspace / 'pubspec.lock').resolve(strict=True)
  if not lock.is_relative_to(root):
    raise ValueError(f'{lock} is outside the checkout')
  return lock


def lock_hash(env):
  """Returns one digest of the names and contents of the lock files."""
  root = Path(env['GITHUB_WORKSPACE']).resolve(strict=True)
  start = Path(env.get('WORKING_DIRECTORY') or '.').resolve(strict=True)
  locks = {used_lock(start, root)}
  for current, directories, names in os.walk(start, onerror=raise_error):
    directories[:] = [name for name in directories if name not in SKIPPED]
    if 'pubspec.lock' in names:
      locks.add(Path(current, 'pubspec.lock'))
  digest = hashlib.sha256()
  for lock in sorted(locks):
    name = os.path.relpath(lock, root)
    digest.update(f'{name}\0{hashlib.sha256(lock.read_bytes()).hexdigest()}\n'.encode())
  return digest.hexdigest()


def main(env):
  """Writes the hash as a step output; every problem leaves it unset."""
  try:
    value = lock_hash(env)
    with open(env['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
      output.write(f'hash={value}\n')
  except Exception as error:  # This feature must never fail a job.
    print(f'reuse-results: cannot hash the resolved dependencies ({type(error).__name__}: {error})')
  return 0


if __name__ == '__main__':
  sys.exit(main(os.environ))
