"""Shared fixtures of the result reuse tests: a mocked GitHub API and temporary git repositories."""

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path

ACTIONS = Path(__file__).resolve().parents[2] / '.github' / 'actions'
sys.path.insert(0, str(ACTIONS / 'shared'))
sys.dont_write_bytecode = True

import reuse  # noqa: E402

REPOSITORY = 42
RUN = 1001
HEAD = 'a' * 40
RESULTS = {
  'coverage.out': b'mode: atomic\n',
  'coverage-summary.txt': b'total: 81.0%\n',
  'lcov.info': b'SF:main.go\nDA:1,1\nend_of_record\n',
  'test-results.json': b'{"Action":"pass"}\n',
}
STORAGE = 'https://storage.invalid/blob'


class FakeResponse(io.BytesIO):
  """A urllib response."""


class FakeAPI:
  """Stands in for the urllib opener: serves the listing, the run, the commit and the zip."""

  def __init__(self, tree):
    self.artifact = {
      'id': 7,
      'name': None,
      'expired': False,
      'workflow_run': {
        'id': RUN, 'repository_id': REPOSITORY, 'head_repository_id': REPOSITORY, 'head_sha': HEAD,
      },
    }
    self.run = {'event': 'pull_request', 'head_sha': HEAD, 'head_repository': {'id': REPOSITORY}}
    self.commit = {'tree': {'sha': tree}}
    self.zip = b''
    self.failure = None
    self.listing = None
    self.requests = []

  def open(self, request, timeout=None):
    """Answers one request."""
    url = request.full_url
    self.requests.append(request)
    if self.failure:
      raise self.failure
    if url == STORAGE:
      return FakeResponse(self.zip)
    if url.endswith('/zip'):
      raise urllib.error.HTTPError(url, 302, 'Found', {'Location': STORAGE}, io.BytesIO())
    if '/actions/artifacts?name=' in url:
      name = url.split('name=')[1].split('&')[0]
      body = self.listing if self.listing is not None else {'artifacts': [{**self.artifact, 'name': name}]}
    elif '/actions/runs/' in url:
      body = self.run
    else:
      body = self.commit
    return FakeResponse(body if isinstance(body, bytes) else json.dumps(body).encode())


class ReuseFixture(unittest.TestCase):
  """Temporary git repositories and a fake API to drive 'pack' and 'lookup'; holds no tests."""

  def setUp(self):
    self.root = Path(tempfile.mkdtemp())
    self.addCleanup(shutil.rmtree, self.root)
    self.producer = self.checkout('producer')
    self.consumer = self.checkout('consumer')
    self.tree = reuse.checked_out_tree({'WORKING_DIRECTORY': str(self.producer)})
    self.action = self.root / 'action'
    self.action.mkdir()
    (self.action / 'action.yml').write_text('v1')
    self.api = FakeAPI(self.tree)

  def checkout(self, name):
    """Creates a repository with fixed content, so every checkout has the same tree."""
    path = self.root / name
    path.mkdir()
    (path / 'go.mod').write_text('module a\n')
    git = ['git', '-C', str(path), '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'commit.gpgsign=false']
    for command in (['init', '-q'], ['add', '.'], ['commit', '-qm', name]):
      subprocess.run(git + command, check=True, capture_output=True)
    return path

  def env(self, directory, **overrides):
    """The environment the composite action provides."""
    inputs = {'go-version': '1.27.4', 'run-tests': 'true', 'artifact-name': 'coverage-1', 'upload-artifact': 'true'}
    inputs.update(overrides.pop('inputs', {}))
    output = self.root / 'output'
    output.write_text('')
    return {
      'ACTION_NAME': 'check-go', 'ACTION_PATH': str(self.action), 'GH_TOKEN': 'secret',
      'INPUTS': json.dumps(inputs), 'MATRIX': 'null', 'WORKING_DIRECTORY': str(directory),
      'GITHUB_WORKSPACE': str(directory),
      'RESULT_FILES': '\n'.join(RESULTS), 'GITHUB_OUTPUT': str(output), 'RUNNER_TEMP': str(self.root),
      'GITHUB_REPOSITORY': 'o/r', 'GITHUB_REPOSITORY_ID': str(REPOSITORY), 'GITHUB_EVENT_NAME': 'pull_request',
      'GITHUB_SERVER_URL': 'https://github.com', 'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_JOB': 'lint-go',
      'GITHUB_WORKFLOW_REF': 'o/r/.github/workflows/checks.yaml@refs/pull/1/merge',
      'GITHUB_STEP_SUMMARY': str(self.root / 'summary'), 'RUNNER_OS': 'Linux', 'RUNNER_ARCH': 'X64',
      **overrides,
    }

  def outputs(self, env):
    """Parses the step outputs."""
    return dict(line.split('=', 1) for line in Path(env['GITHUB_OUTPUT']).read_text().splitlines())

  def run_command(self, env, command):
    """Runs a command and returns (outputs, log)."""
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
      if command == 'lookup':
        try:
          reuse.lookup(env, opener=self.api)
        except Exception as error:  # What main() does.
          print(f'skipped ({error})')
      else:
        reuse.main(['reuse.py', command], env)
    return self.outputs(env), log.getvalue()

  def store(self, **overrides):
    """Simulates a successful producer run and serves its marker from the fake API."""
    for name, content in RESULTS.items():
      (self.producer / name).write_bytes(content)
    env = self.env(self.producer, **overrides)
    env['IDENTITY'] = reuse.compute_identity(env, self.tree)
    outputs, _ = self.run_command(env, 'pack')
    self.serve(Path(outputs['path']))
    return env['IDENTITY']

  def serve(self, staging):
    """Zips a packed marker the way upload-artifact does and serves it from the fake API."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
      for path in staging.rglob('*'):
        if path.is_file():
          archive.write(path, path.relative_to(staging).as_posix())
    self.api.zip = buffer.getvalue()

  def assert_miss(self, outputs):
    """A miss runs the checks and writes nothing to the checkout."""
    self.assertEqual(outputs.get('hit'), 'false')
    self.assertFalse((self.consumer / 'lcov.info').exists())
