#!/usr/bin/env python3
"""Reuses the result of an earlier successful check of identical content.

Two commands, both driven by environment variables and both writing to GITHUB_OUTPUT:

  lookup  Computes the identity of this check, searches a trusted marker artifact for it and,
          on a hit, restores the result files. Outputs: hit, store, name, identity, run-url.
  pack    Copies the result files of a successful run into a directory to upload as the marker.
          Outputs: path.

Every problem is a miss: the script never fails the job. See README.md next to this file for
the design and the trust model.
"""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

SCHEMA = 1
# Events whose runs may vouch for content; see the trust model in README.md.
TRUSTED_EVENTS = ('pull_request', 'push', 'merge_group')
# Inputs that name artifacts or configure this feature, without changing the result of a check.
IGNORED_INPUTS = ('artifact-name', 'upload-artifact', 'reuse-results', 'reuse-retention-days')
REQUEST_TIMEOUT = 10
TOTAL_TIMEOUT = 60
MAX_CANDIDATES = 5
MAX_BYTES = 200 * 1024 * 1024
MANIFEST = 'marker.json'


class NoRedirect(urllib.request.HTTPRedirectHandler):
  """Returns redirects to the caller, so the token is never sent to the storage host."""

  def redirect_request(self, *args, **kwargs):
    """Disables automatic redirects."""
    return None


class GitHub:
  """Minimal read-only client of the GitHub REST API, bounded by an overall deadline."""

  def __init__(self, env, opener=None):
    self.base = f"{env.get('GITHUB_API_URL', 'https://api.github.com')}/repos/{env['GITHUB_REPOSITORY']}"
    self.token = env['GH_TOKEN']
    self.opener = opener or urllib.request.build_opener(NoRedirect)
    self.deadline = time.monotonic() + TOTAL_TIMEOUT

  def _read(self, request):
    if time.monotonic() > self.deadline:
      raise TimeoutError('the GitHub API took too long')
    with self.opener.open(request, timeout=REQUEST_TIMEOUT) as response:
      chunks, size = [], 0
      while chunk := response.read(65536):
        size += len(chunk)
        if size > MAX_BYTES or time.monotonic() > self.deadline:
          raise TimeoutError('the download is too large or too slow')
        chunks.append(chunk)
    return b''.join(chunks)

  def _request(self, path):
    return urllib.request.Request(f'{self.base}/{path}', headers={
      'Accept': 'application/vnd.github+json',
      'Authorization': f'Bearer {self.token}',
    })

  def get(self, path):
    """Returns the decoded JSON of a repository endpoint."""
    return json.loads(self._read(self._request(path)))

  def download(self, artifact_id):
    """Returns the zip of an artifact, following the redirect without credentials."""
    request = self._request(f'actions/artifacts/{int(artifact_id)}/zip')
    try:
      return self._read(request)
    except urllib.error.HTTPError as error:
      location = error.headers.get('Location')
      if error.code not in (301, 302, 307) or not location:
        raise
    return self._read(urllib.request.Request(location))


def log(message):
  """Writes a line to the job log."""
  print(f'reuse-results: {message}', flush=True)


def set_outputs(env, **values):
  """Appends step outputs; underscores in names become dashes."""
  with open(env['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
    for key, value in values.items():
      output.write(f'{key.replace("_", "-")}={value}\n')


def result_files(env):
  """Returns the result files of this check, relative to the working directory."""
  if json.loads(env['INPUTS']).get('run-tests') != 'true':
    return []
  return [line.strip() for line in env.get('RESULT_FILES', '').splitlines() if line.strip()]


def usable(name, content):
  """Tells whether a result file can stand in for a freshly generated one."""
  if Path(name).name == 'lcov.info':
    return b'SF:' in content and b'end_of_record' in content
  return bool(content)


def action_hash(action_path):
  """Hashes the files of the action and this script, which identifies the action's version."""
  digest = hashlib.sha256()
  root = Path(action_path).resolve()
  files = sorted(p for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
  for path in [*files, Path(__file__).resolve()]:
    name = path.relative_to(root).as_posix() if path.is_relative_to(root) else path.name
    digest.update(f'{name}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n'.encode())
  return digest.hexdigest()


def checked_out_tree(env):
  """Returns the git tree hash of the commit checked out at the working directory."""
  command = ['git', '-C', env.get('WORKING_DIRECTORY') or '.', 'rev-parse', 'HEAD^{tree}']
  return subprocess.run(command, check=True, capture_output=True, text=True, timeout=30).stdout.strip()


def compute_identity(env, tree):
  """Hashes everything that decides the result of this check."""
  inputs = json.loads(env['INPUTS'])
  parts = {
    'schema': SCHEMA,
    'action': env['ACTION_NAME'],
    'version': action_hash(env['ACTION_PATH']),
    'tree': tree,
    'inputs': {k: v for k, v in inputs.items() if k not in IGNORED_INPUTS},
    'matrix': json.loads(env.get('MATRIX') or 'null'),
    # GITHUB_WORKFLOW_REF is 'owner/repo/.github/workflows/file.yaml@ref'.
    'workflow': env.get('GITHUB_WORKFLOW_REF', '').split('@')[0],
    'job': env.get('GITHUB_JOB'),
    'runner': [env.get('RUNNER_OS'), env.get('RUNNER_ARCH'), env.get('ImageOS')],
  }
  return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def trusted_run(api, env, artifact, tree):
  """Returns the id of the run that produced an artifact, or None when it cannot be trusted."""
  repository = int(env['GITHUB_REPOSITORY_ID'])
  source = artifact['workflow_run']
  if artifact['expired'] is not False:
    return None
  if source['repository_id'] != repository or source['head_repository_id'] != repository:
    return None
  run = api.get(f"actions/runs/{int(source['id'])}")
  if run['event'] not in TRUSTED_EVENTS or run['head_repository']['id'] != repository:
    return None
  if run['head_sha'] != source['head_sha']:
    return None
  # The head commit of the producing run must hold exactly this content, so a branch with other
  # content (such as an edited workflow) cannot vouch for it.
  if api.get(f"git/commits/{run['head_sha']}")['tree']['sha'] != tree:
    return None
  return int(source['id'])


def restore(data, identity, files, working_directory):
  """Verifies a marker zip and writes its result files into the working directory."""
  with zipfile.ZipFile(io.BytesIO(data)) as archive:
    if sum(entry.file_size for entry in archive.infolist()) > MAX_BYTES:
      raise ValueError('the marker is too large')
    manifest = json.loads(archive.read(MANIFEST))
    if manifest['identity'] != identity or sorted(manifest['files']) != sorted(files):
      raise ValueError('the marker does not describe this check')
    # Only the expected names are ever written, whatever else the archive holds.
    contents = {name: archive.read(f'files/{name}') for name in files}
  for name, content in contents.items():
    if hashlib.sha256(content).hexdigest() != manifest['files'][name] or not usable(name, content):
      raise ValueError(f'{name} is corrupt or unusable')
  for name, content in contents.items():
    target = Path(working_directory, name)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    target.write_bytes(content)


def search(api, env, name, identity, tree):
  """Restores the newest trusted marker and returns the URL of its run, or None."""
  listing = api.get(f'actions/artifacts?name={name}&per_page=30')
  matches = [a for a in listing['artifacts'] if a['name'] == name]
  for artifact in matches[:MAX_CANDIDATES]:
    run_id = trusted_run(api, env, artifact, tree)
    if run_id is None:
      log(f"ignoring untrusted or expired artifact {artifact['id']}")
      continue
    data = api.download(artifact['id'])
    restore(data, identity, result_files(env), env.get('WORKING_DIRECTORY') or '.')
    return f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}/actions/runs/{run_id}"
  return None


def lookup(env, opener=None):
  """Runs the 'lookup' command."""
  event = env.get('GITHUB_EVENT_NAME')
  # Other events (schedule, workflow_dispatch, ...) are explicit requests to run the checks.
  if event not in TRUSTED_EVENTS:
    log(f"event '{event}' always runs the checks")
    return
  tree = checked_out_tree(env)
  identity = compute_identity(env, tree)
  name = f"reuse-{env['ACTION_NAME']}-{identity}"
  url = None
  if env.get('CACHE_MISSING') == 'true':
    # A full run saves it, so the next push of the same content can skip.
    log('the toolchain cache of this check is not saved for this branch yet, running the checks')
  # A re-run is an explicit request to run the checks again.
  elif env.get('GITHUB_RUN_ATTEMPT', '1') == '1':
    try:
      url = search(GitHub(env, opener), env, name, identity, tree)
    except urllib.error.HTTPError as error:
      if error.code in (403, 404):
        print(f"::notice::reuse-results is off: the GitHub API answered {error.code}. Add 'actions: read' to the "
              "job permissions to enable it. Running the checks.", flush=True)
      else:
        log(f'lookup failed with HTTP {error.code}, running the checks')
    except Exception as error:  # Any problem is a miss.
      log(f'lookup failed ({type(error).__name__}: {error}), running the checks')
  if url is None:
    log(f'no reusable result for tree {tree}')
    set_outputs(env, hit='false', store='true', name=name, identity=identity)
    return
  message = f"{env['ACTION_NAME']}: identical code already passed in run {url}; checks skipped."
  print(f'::notice::{message}', flush=True)
  if summary := env.get('GITHUB_STEP_SUMMARY'):
    with open(summary, 'a', encoding='utf-8') as output:
      output.write(f'{message}\n')
  # The original marker stays valid until it expires; storing a new one would extend it forever.
  set_outputs(env, hit='true', store='false', name=name, identity=identity, run_url=url)


def pack(env):
  """Runs the 'pack' command."""
  files = result_files(env)
  root = Path(env.get('WORKING_DIRECTORY') or '.')
  contents = {}
  for name in files:
    path = root / name
    content = path.read_bytes() if path.is_file() else b''
    if not usable(name, content):
      log(f'not storing this result: {name} is missing or unusable')
      return
    contents[name] = content
  staging = Path(tempfile.mkdtemp(prefix='reuse-', dir=env.get('RUNNER_TEMP')))
  for name, content in contents.items():
    target = staging / 'files' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
  hashes = {name: hashlib.sha256(content).hexdigest() for name, content in contents.items()}
  (staging / MANIFEST).write_text(json.dumps({'identity': env['IDENTITY'], 'files': hashes}), encoding='utf-8')
  set_outputs(env, path=staging)


def main(argv, env):
  """Dispatches a command and swallows every error."""
  try:
    {'lookup': lookup, 'pack': pack}[argv[1]](env)
  except Exception as error:  # This feature must never fail a job.
    log(f'skipped ({type(error).__name__}: {error})')
  return 0


if __name__ == '__main__':
  sys.exit(main(sys.argv, os.environ))
