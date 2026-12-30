# C++ Checks

Build a CMake C++ project, run CTest and collect coverage with lcov.

## Usage

```yaml
- name: Run C++ checks
  uses: goldenm-software/layrz-actions/.github/actions/check-cpp@v1
  with:
    working-directory: './cpp'
    build-type: 'Debug'
    run-tests: 'true'
```

## Inputs

| Input | Description | Required | Default |
|-------|-------------|----------|---------|
| `working-directory` | Directory containing `CMakeLists.txt` | No | `.` |
| `cmake-version` | CMake version to install (empty = use the runner's) | No | `` |
| `build-type` | CMake build type (`Debug` / `Release` / `RelWithDebInfo`) | No | `Debug` |
| `run-tests` | Whether to run CTest and collect coverage | No | `true` |
| `upload-artifact` | Whether to upload the coverage artifact | No | `true` |
| `artifact-name` | Name for the coverage artifact | No | `cpp-coverage` |
| `reuse-results` | Whether to skip the checks when identical code already passed them (needs `actions: read`). Opt-in, see Result reuse | No | `false` |
| `reuse-retention-days` | Days a successful result can be reused | No | `14` |

## Outputs

| Output | Description |
|--------|-------------|
| `coverage-path` | Path to the `lcov.info` file |
| `test-results-path` | Path to the test-results.xml file |
| `artifact-id` | ID of the uploaded artifact |
| `artifact-url` | URL of the uploaded artifact |

## What It Does

1. Installs `lcov` and `ninja-build` with apt, and CMake when `cmake-version` is set.
2. Configures with coverage flags and builds with Ninja.
3. Runs CTest, publishes the test results and collects coverage into `lcov.info`.
4. Uploads `lcov.info` as an artifact (retention: 1 day).

## Result reuse

Off by default; set `reuse-results: 'true'` to turn it on. When identical content already passed this check with the same configuration, the action installs and builds nothing, republishes `lcov.info` and sets the same outputs. It needs `actions: read` on the job:

```yaml
permissions:
  actions: read
  contents: read
  checks: write  # the test report
```

It is opt-in because a reused run leaves no `build/` directory or generated files: later steps in the same job that
need them would fail. apt packages and the runner's CMake version are not part of the identity.

Without the permission, or on any problem, the checks run as usual. Read the
[design and trust model](../shared/README.md) before relying on it for branch protection.
