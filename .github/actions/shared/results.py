"""Collects, verifies and restores the result files of a check for reuse.py.

An entry of RESULT_FILES is a file, or a directory when it ends in '/', relative to the working
directory. Both are turned into names relative to the checkout, so a path such as '../build' works
as long as it stays inside it. Any doubt raises, which reuse.py treats as a miss.
"""

import hashlib
import io
import json
import os
import posixpath
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import NamedTuple

MAX_BYTES = 200 * 1024 * 1024
MANIFEST = 'marker.json'


class Entry(NamedTuple):
  """An expected result: its name relative to the checkout, its real path and its kind."""

  name: str
  path: Path
  is_directory: bool


def in_git(name):
  """Tells whether a relative path goes through a '.git' directory."""
  return any(part.lower() == '.git' for part in name.split('/'))


def locate(env, entry):
  """Resolves a RESULT_FILES entry, refusing anything that is not safely inside the checkout."""
  is_directory = entry.endswith('/')
  relative = entry.rstrip('/') if is_directory else entry
  if not relative or os.path.isabs(entry):
    raise ValueError(f"'{entry}' is not a relative path")
  root = Path(env['GITHUB_WORKSPACE']).resolve(strict=True)
  base = Path(env.get('WORKING_DIRECTORY') or '.').resolve()
  joined = os.path.join(base, relative)
  if os.path.islink(joined):
    raise ValueError(f"'{entry}' is a symbolic link")
  path = Path(os.path.realpath(joined))
  name = path.relative_to(root).as_posix()
  if name == '.' or in_git(name):
    raise ValueError(f"'{entry}' is the checkout itself or inside .git")
  # A directory is replaced as a whole on restore, so it must never hold the sources.
  if is_directory and base.is_relative_to(path):
    raise ValueError(f"'{entry}' contains the working directory")
  return Entry(name, path, is_directory)


def usable(name, content, member=False):
  """Tells whether a result file can stand in for a freshly generated one.

  Members of a result directory may be empty (Gradle writes empty output files).
  """
  if Path(name).name == 'lcov.info':
    return b'SF:' in content and b'end_of_record' in content
  return member or bool(content)


def raise_error(error):
  """Makes os.walk fail instead of skipping what it cannot read."""
  raise error


def walk(directory):
  """Returns every regular file under a directory, refusing links, special files and '.git'."""
  files = []
  for current, directories, names in os.walk(directory, onerror=raise_error, followlinks=False):
    for name in [*directories, *names]:
      path = Path(current, name)
      if path.is_symlink() or name.lower() == '.git' or not (path.is_dir() or path.is_file()):
        raise ValueError(f'{path} cannot be stored')
    files.extend(Path(current, name) for name in names)
  return sorted(files)


def require_untracked(env, entry):
  """Refuses a result directory that holds files of the repository."""
  command = ['git', '-C', env.get('WORKING_DIRECTORY') or '.', 'ls-files', '-z', '--', str(entry.path)]
  if subprocess.run(command, check=True, capture_output=True, timeout=30).stdout:
    raise ValueError(f'{entry.name} holds files of the repository')


def collect(env, entries):
  """Returns {name: content} of the expected results, raising when any of them cannot be stored."""
  contents, total = {}, 0
  for entry in [locate(env, line) for line in entries]:
    if entry.is_directory:
      if not entry.path.is_dir():
        raise ValueError(f'{entry.name}/ is missing')
      require_untracked(env, entry)
      paths = walk(entry.path)
      if not any(path.stat().st_size for path in paths):
        raise ValueError(f'{entry.name}/ is empty')
    elif entry.path.is_file():
      paths = [entry.path]
    else:
      raise ValueError(f'{entry.name} is missing')
    for path in paths:
      name = f'{entry.name}/{path.relative_to(entry.path).as_posix()}' if entry.is_directory else entry.name
      total += path.stat().st_size
      if total > MAX_BYTES:
        raise ValueError('the results are too large')
      content = path.read_bytes()
      if not usable(name, content, entry.is_directory):
        raise ValueError(f'{name} is unusable')
      contents[name] = content
  return contents


def check_names(names, entries):
  """Verifies that the names of a marker are exactly what the expected entries allow."""
  plain = {entry.name for entry in entries if not entry.is_directory}
  directories = [f'{entry.name}/' for entry in entries if entry.is_directory]
  if not plain <= names:
    raise ValueError('the marker lacks a result file')
  for prefix in directories:
    if not any(name.startswith(prefix) for name in names):
      raise ValueError(f'the marker has nothing in {prefix}')
  for name in names:
    canonical = posixpath.normpath(name) == name and not name.startswith(('/', '../')) and '\0' not in name
    if not canonical or name in ('.', '..') or in_git(name):
      raise ValueError(f'the marker names an unsafe path: {name!r}')
    if name not in plain and not name.startswith(tuple(directories)):
      raise ValueError(f'the marker names an unexpected path: {name!r}')
    if any(parent.as_posix() in names for parent in Path(name).parents):
      raise ValueError(f'the marker uses a file as a directory: {name!r}')


def check_targets(env, root, names, entries):
  """Verifies that the checkout can receive every name, before anything is changed."""
  replaced = [entry.path for entry in entries if entry.is_directory]
  for directory in replaced:
    if any(os.path.lexists(p) and not p.is_dir() for p in directory.parents):
      raise ValueError(f'{directory} cannot be written')
  for entry in entries:
    if entry.is_directory and os.path.lexists(entry.path):
      require_untracked(env, entry)
      walk(entry.path)  # Also raises when it is not a directory.
  for name in names:
    target = root / name
    if any(target.is_relative_to(directory) for directory in replaced):
      continue
    if target.is_dir() or any(os.path.lexists(p) and not p.is_dir() for p in target.parents):
      raise ValueError(f'{name} cannot be written')


def restore(env, data, identity, entries):
  """Verifies a marker zip and writes its result files into the checkout."""
  entries = [locate(env, line) for line in entries]
  with zipfile.ZipFile(io.BytesIO(data)) as archive:
    if sum(info.file_size for info in archive.infolist()) > MAX_BYTES:
      raise ValueError('the marker is too large')
    manifest = json.loads(archive.read(MANIFEST))
    if manifest['identity'] != identity:
      raise ValueError('the marker does not describe this check')
    hashes = manifest['files']
    check_names(set(hashes), entries)
    # Only the verified names are ever written, whatever else the archive holds.
    contents = {name: archive.read(f'files/{name}') for name in hashes}
  plain = {entry.name for entry in entries if not entry.is_directory}
  for name, content in contents.items():
    if hashlib.sha256(content).hexdigest() != hashes[name] or not usable(name, content, name not in plain):
      raise ValueError(f'{name} is corrupt or unusable')
  root = Path(env['GITHUB_WORKSPACE']).resolve(strict=True)
  check_targets(env, root, contents, entries)
  for entry in entries:
    if entry.is_directory and entry.path.is_dir():
      shutil.rmtree(entry.path)
  for name, content in contents.items():
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    target.write_bytes(content)
