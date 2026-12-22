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
| `go-cache-dependency-path` | Dependency path for Go cache | No | `go.sum` |
| `run-tests` | Whether to run tests | No | `true` |
| `run-race` | Whether to run tests with the race detector | No | `true` |
| `exclude-packages` | Comma separated list of package path substrings to exclude from coverage (e.g. `/cmd/,/examples`) | No | `/examples` |
| `upload-artifact` | Whether to upload coverage artifact | No | `true` |
| `artifact-name` | Name for the coverage artifact | No | `go-coverage` |

### Race detection

Tests run with `-race` by default. The race detector needs cgo, so the action sets `CGO_ENABLED=1`
for `go test` only, and the runner needs a C compiler. Standard GitHub Ubuntu runners have one;
slim self-hosted runners may not. Race detection makes tests slower and more memory hungry. Disable
it with `run-race: 'false'`.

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

1. **Setup Go**: Configures Go environment with version-specific caching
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
