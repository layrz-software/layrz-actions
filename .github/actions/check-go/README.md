# Go Checks

Run Go linting and tests with coverage reporting.

## Usage

```yaml
- name: Run Go checks
  uses: goldenm-software/layrz-actions/.github/actions/check-go@v1
  with:
    working-directory: '.'
    go-version: '1.26.2'
    run-tests: 'true'
```

## Inputs

| Input | Description | Required | Default |
|-------|-------------|----------|---------|
| `working-directory` | Directory to run Go commands in | No | `.` |
| `go-version` | Go version to use | No | `1.26.2` |
| `go-cache-dependency-path` | Files or globs hashed into the cache key, one per line, relative to `working-directory` (lines after the first may also be relative to the repository root) | No | `go.sum` |
| `cache` | Whether to cache the Go build and module caches | No | `true` |
| `run-tests` | Whether to run tests | No | `true` |
| `run-race` | Whether to run tests with the race detector | No | `true` |
| `exclude-packages` | Comma separated list of package path substrings to exclude from coverage (e.g. `/cmd/,/examples`) | No | `/examples` |
| `upload-artifact` | Whether to upload coverage artifact | No | `true` |
| `artifact-name` | Name for the coverage artifact | No | `go-coverage` |
| `reuse-results` | Skip the checks when identical code already passed them (see [Result reuse](../shared/README.md)) | No | `true` |
| `reuse-retention-days` | Days a successful result can be reused | No | `14` |

### Race detection

Tests run with `-race` by default. The race detector needs cgo, so the action sets `CGO_ENABLED=1`
for `go test` only, and the runner needs a C compiler. Standard GitHub Ubuntu runners have one;
slim self-hosted runners may not. Race detection makes tests slower and more memory hungry. Disable
it with `run-race: 'false'`.

## Caching

The action stores `go env GOCACHE` and `go env GOMODCACHE` with `actions/cache`. The key is:

```
check-go-<os>-<image os>-<arch>-<go version>-<race|norace|notest>-<dependency hash>
```

When the dependency files change, the newest cache that matches everything but the hash is restored,
so only what changed is downloaded and compiled. A new Go version, runner OS image (for example
`ubuntu24` to `ubuntu26`), architecture or race setting starts from an empty cache. `notest` is used when `run-tests` is `'false'`. A module
without `go.sum` uses `nosum` as its hash. A cache is saved only when the job succeeds and the exact
key did not exist yet.

The runner image version is not part of the key. Go puts the C compiler's identity in its cgo build
IDs, so a new compiler rebuilds what it must, but **changes to system C libraries or headers are not
detected**. If a cgo build looks stale, set `cache: 'false'` to bypass the cache, and bump the Go
version or delete the repository's caches to start a fresh one.

`golangci-lint-action` caches its own analysis cache separately; `cache: 'false'` does not affect it.

### Run the workflow on the base branches too

GitHub scopes caches by branch. A run can read caches created on its own ref, on the base branch of
its pull request and on the default branch. A cache saved by a pull request run belongs to
`refs/pull/<number>/merge`, so **other pull requests cannot read it**. If the workflow only runs on
`pull_request`, the first run of every pull request starts from an empty cache.

Run it on pushes to the base branches as well, and guard the jobs that only make sense on a pull
request:

```yaml
on:
  pull_request:
    branches: [ main, development ]
  push:
    branches: [ main, development ]

permissions:
  contents: read
  pull-requests: write

jobs:
  checks-go:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: goldenm-software/layrz-actions/.github/actions/check-go@v1
        with:
          upload-artifact: ${{ github.event_name == 'pull_request' }}

  coverage:
    if: ${{ github.event_name == 'pull_request' }}
    needs: checks-go
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: actions/download-artifact@v8
        with:
          name: go-coverage

      - uses: goldenm-software/layrz-actions/.github/actions/coverage-comment@v1
        with:
          enable-go: 'true'
          go-coverage-path: lcov.info
```

### Size and growth

Go removes build cache entries that have not been used for about 5 days. It never prunes the module
cache, so module versions that are no longer required are carried over from one restored cache to the
next, so it grows with dependency updates until the Go version or the runner OS image changes, or the
caches are deleted (`gh cache delete`). A cache in regular use never expires by itself: GitHub only
removes caches not accessed for 7 days, and evicts the least recently used ones when a repository
exceeds its cache size limit (10 GB by default).

## Result reuse

On `push` with `cache: 'true'`, a result is reused only once the Go cache for the current key is
saved; until then the checks run in full, so base branches keep their caches.

When identical content already passed this check with the same configuration, the action skips it,
republishes the coverage artifact and sets the same outputs. It needs `actions: read` on the job and
installs nothing on a hit, so later steps must set up their own toolchain. Read the
[design and trust model](../shared/README.md) before relying on it for branch protection.

## Failure behaviour

When `go test` fails, the job log shows build errors, the output of failed or unfinished tests,
package-level failures (panics, `TestMain` exits) and data race traces, and the step keeps the
`go test` exit code. If `jq` is not installed, the raw `test-results.json` is printed instead.
Non-JSON lines are printed and then removed from `test-results.json`.

The test report, the outputs and the artifact are still produced after a test failure, with
coverage reports on a best-effort basis (some files may be missing, for example after a build
failure). They are not produced when the job is cancelled or when the tests never ran.

## Outputs

| Output | Description |
|--------|-------------|
| `coverage-out-path` | Path to the coverage.out file |
| `coverage-summary-path` | Path to the coverage-summary.txt file |
| `lcov-path` | Path to the lcov.info file |
| `test-results-path` | Path to the test-results.json file |
| `artifact-id` | ID of the uploaded artifact |
| `artifact-url` | URL of the uploaded artifact |

## What It Does

1. **Setup Go**: Installs Go and restores the build and module caches (see [Caching](#caching))
2. **Ensure golangci-lint version file**: Guarantees `<working-directory>/.golangci-lint-version`
   exists before linting
3. **Run linter**: Executes golangci-lint for code quality checks
4. **Run tests**: Runs `go test -v -json -coverprofile=coverage.out` (plus `-race` unless
   `run-race` is `'false'`) on `./...`, minus the packages matching `exclude-packages`, and writes
   the output to `test-results.json`
5. **Generate reports**: Uses `go tool cover` to create a human-readable coverage summary and
   `gcov2lcov` to produce `lcov.info`
6. **Publish test results**: Publishes `test-results.json` with `dorny/test-reporter`
7. **Upload coverage artifact**: Uploads `coverage.out`, `coverage-summary.txt`, `lcov.info` and
   `test-results.json` (retention: 1 day)

### golangci-lint version

The linter step always runs via `version-file: <working-directory>/.golangci-lint-version`. The
"Ensure golangci-lint version file" step guarantees that file exists beforehand:

- If the consuming repo already has `<working-directory>/.golangci-lint-version`, it is used
  untouched.
- Otherwise, the action creates it in the runner's checkout containing a hardcoded fallback
  version (currently `v2.11`). This file is ephemeral — it lives only in the CI checkout for the
  duration of the job and is never committed back to the repo.

**Note:** `version-file` only works with `golangci-lint-action`'s default `install-mode: binary`
(cached), which this action uses.

## Full Examples

See the [main repository documentation](https://github.com/goldenm-software/layrz-actions) for complete workflow examples.
