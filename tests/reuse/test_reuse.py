"""Tests of the result reuse script against a mocked GitHub API.

Run with: python3 -m unittest discover -s tests/reuse
"""

import contextlib
import http.server
import io
import json
import shutil
import subprocess
import sys
import tempfile
import threading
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


class RedirectHandler(http.server.BaseHTTPRequestHandler):
  """Redirects the artifact endpoint to '/blob' and records the credentials each request carried."""

  seen = []

  def do_GET(self):
    """Serves one request."""
    RedirectHandler.seen.append((self.path, self.headers.get('Authorization')))
    if self.path.endswith('/zip'):
      self.send_response(302)
      self.send_header('Location', f'http://127.0.0.1:{self.server.server_port}/blob')
      self.end_headers()
    else:
      self.send_response(200)
      self.send_header('Content-Length', '4')
      self.end_headers()
      self.wfile.write(b'data')

  def log_message(self, *args):
    """Keeps the test output clean."""


class DownloadTest(unittest.TestCase):
  """Exercises the real urllib opener against a local server."""

  def test_redirect_is_followed_without_the_token(self):
    server = http.server.HTTPServer(('127.0.0.1', 0), RedirectHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    self.addCleanup(server.server_close)
    self.addCleanup(server.shutdown)
    RedirectHandler.seen = []
    api = reuse.GitHub({'GITHUB_API_URL': f'http://127.0.0.1:{server.server_port}', 'GITHUB_REPOSITORY': 'o/r',
                        'GH_TOKEN': 'secret'})
    self.assertEqual(api.download(7), b'data')
    self.assertEqual(RedirectHandler.seen, [
      ('/repos/o/r/actions/artifacts/7/zip', 'Bearer secret'), ('/blob', None),
    ])


class ReuseTest(unittest.TestCase):
  """Drives the 'pack' and 'lookup' commands end to end over a temporary git repository."""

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
    staging = Path(outputs['path'])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
      for path in staging.rglob('*'):
        if path.is_file():
          archive.write(path, path.relative_to(staging).as_posix())
    self.api.zip = buffer.getvalue()
    return env['IDENTITY']

  def assert_miss(self, outputs):
    """A miss runs the checks and writes nothing to the checkout."""
    self.assertEqual(outputs.get('hit'), 'false')
    self.assertFalse((self.consumer / 'lcov.info').exists())

  def test_hit_restores_every_file(self):
    self.store()
    env = self.env(self.consumer, inputs={'artifact-name': 'coverage-2', 'upload-artifact': 'false'})
    outputs, log = self.run_command(env, 'lookup')
    self.assertEqual((outputs['hit'], outputs['store']), ('true', 'false'))
    self.assertEqual(outputs['run-url'], f'https://github.com/o/r/actions/runs/{RUN}')
    for name, content in RESULTS.items():
      self.assertEqual((self.consumer / name).read_bytes(), content)
    self.assertIn('already passed', log)
    self.assertIn('already passed', (self.root / 'summary').read_text())
    storage = [r for r in self.api.requests if r.full_url == STORAGE]
    self.assertIsNone(storage[0].get_header('Authorization'))

  def test_push_and_merge_group_producers_are_trusted(self):
    self.store()
    for event in ('push', 'merge_group'):
      self.api.run['event'] = event
      self.assertEqual(self.run_command(self.env(self.consumer), 'lookup')[0]['hit'], 'true')

  def test_miss_without_artifacts(self):
    self.api.listing = {'artifacts': []}
    outputs, _ = self.run_command(self.env(self.consumer), 'lookup')
    self.assert_miss(outputs)
    self.assertEqual(outputs['store'], 'true')

  def test_untrusted_markers_are_ignored(self):
    changes = {
      'expired': lambda a: a.artifact.update(expired=True),
      'fork artifact': lambda a: a.artifact['workflow_run'].update(head_repository_id=99),
      'other repository': lambda a: a.artifact['workflow_run'].update(repository_id=99),
      'fork run': lambda a: a.run['head_repository'].update(id=99),
      'untrusted event': lambda a: a.run.update(event='pull_request_target'),
      'dispatch': lambda a: a.run.update(event='workflow_dispatch'),
      'other head': lambda a: a.run.update(head_sha='b' * 40),
      'other head tree': lambda a: a.commit['tree'].update(sha='c' * 40),
    }
    for label, change in changes.items():
      with self.subTest(label):
        self.api = FakeAPI(self.tree)
        self.store()
        change(self.api)
        self.assert_miss(self.run_command(self.env(self.consumer), 'lookup')[0])

  def test_other_configuration_has_another_identity(self):
    base = reuse.compute_identity(self.env(self.consumer), self.tree)
    same = self.env(self.consumer, inputs={'artifact-name': 'x', 'upload-artifact': 'false', 'reuse-results': 'true'})
    self.assertEqual(reuse.compute_identity(same, self.tree), base)
    different = [
      {'inputs': {'go-version': '1.28.0'}}, {'inputs': {'run-tests': 'false'}}, {'MATRIX': '{"db": "16"}'},
      {'GITHUB_JOB': 'other'}, {'RUNNER_ARCH': 'ARM64'}, {'ImageOS': 'ubuntu26'}, {'ACTION_NAME': 'check-python'},
    ]
    for overrides in different:
      with self.subTest(overrides):
        self.assertNotEqual(reuse.compute_identity(self.env(self.consumer, **overrides), self.tree), base)
    self.assertNotEqual(reuse.compute_identity(self.env(self.consumer), 'd' * 40), base)

  def test_other_action_version_misses(self):
    self.store()
    (self.action / 'action.yml').write_text('v2')
    self.assert_miss(self.run_command(self.env(self.consumer), 'lookup')[0])

  def test_missing_permission_names_it_once(self):
    for code in (403, 404):
      self.api.failure = urllib.error.HTTPError('u', code, 'no', {}, io.BytesIO())
      outputs, log = self.run_command(self.env(self.consumer), 'lookup')
      self.assert_miss(outputs)
      self.assertEqual(log.count("actions: read"), 1)

  def test_api_errors_and_timeouts_miss(self):
    for failure in (TimeoutError('timed out'), urllib.error.URLError('down'),
                    urllib.error.HTTPError('u', 500, 'err', {}, io.BytesIO())):
      with self.subTest(failure):
        self.api.failure = failure
        self.assert_miss(self.run_command(self.env(self.consumer), 'lookup')[0])

  def test_malformed_responses_miss(self):
    for listing in (b'<html>', {'unexpected': 1}, {'artifacts': [{'name': 'x'}]}, []):
      with self.subTest(listing):
        self.api.listing = listing
        self.assert_miss(self.run_command(self.env(self.consumer), 'lookup')[0])

  def test_corrupt_or_unusable_contents_miss(self):
    self.store()
    good = self.api.zip
    for label, name, content in (('tampered', 'files/coverage.out', b'x'), ('garbage', None, b'not a zip')):
      with self.subTest(label):
        if name:
          buffer = io.BytesIO()
          with zipfile.ZipFile(io.BytesIO(good)) as source, zipfile.ZipFile(buffer, 'w') as target:
            for entry in source.namelist():
              target.writestr(entry, content if entry == name else source.read(entry))
          self.api.zip = buffer.getvalue()
        else:
          self.api.zip = content
        self.assert_miss(self.run_command(self.env(self.consumer), 'lookup')[0])

  def test_unusable_lcov_is_not_stored(self):
    for name, content in RESULTS.items():
      (self.producer / name).write_bytes(content)
    (self.producer / 'lcov.info').write_bytes(b'')
    env = self.env(self.producer)
    env['IDENTITY'] = 'x'
    self.assertNotIn('path', self.run_command(env, 'pack')[0])

  def test_without_tests_the_marker_has_no_files(self):
    env = self.env(self.producer, inputs={'run-tests': 'false'})
    env['IDENTITY'] = 'x'
    staging = Path(self.run_command(env, 'pack')[0]['path'])
    self.assertEqual(json.loads((staging / 'marker.json').read_text())['files'], {})

  def test_missing_toolchain_cache_runs_in_full_and_still_stores(self):
    self.store()
    env = self.env(self.consumer, GITHUB_EVENT_NAME='push', CACHE_MISSING='true')
    outputs, log = self.run_command(env, 'lookup')
    self.assert_miss(outputs)
    self.assertEqual(outputs['store'], 'true')
    self.assertIn('cache', log)
    self.assertEqual(self.api.requests, [])
    env = self.env(self.consumer, GITHUB_EVENT_NAME='push', CACHE_MISSING='false')
    self.assertEqual(self.run_command(env, 'lookup')[0]['hit'], 'true')

  def test_reruns_and_explicit_events_run_the_checks(self):
    self.store()
    outputs, _ = self.run_command(self.env(self.consumer, GITHUB_RUN_ATTEMPT='2'), 'lookup')
    self.assert_miss(outputs)
    for event in ('schedule', 'workflow_dispatch'):
      self.assertEqual(self.run_command(self.env(self.consumer, GITHUB_EVENT_NAME=event), 'lookup')[0], {})

  def test_main_never_fails(self):
    with contextlib.redirect_stdout(io.StringIO()):
      self.assertEqual(reuse.main(['reuse.py', 'lookup'], {}), 0)
      self.assertEqual(reuse.main(['reuse.py'], {}), 0)


if __name__ == '__main__':
  unittest.main()
