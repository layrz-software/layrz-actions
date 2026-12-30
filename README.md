# Layrz Actions

Reusable GitHub Actions composite actions for standardized CI/CD workflows across Layrz projects.

## Quick Start

```yaml
jobs:
  lint-python:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: goldenm-software/layrz-actions/.github/actions/check-python@v1
        with:
          run-tests: true
          coverage-library: "myapp"
```

## Benefits

- **Flat check names** - Works seamlessly with branch protection rules
- **Maximum flexibility** - Add custom steps before or after any action
- **No copy-paste** - Update workflows once, all repos benefit
- **Consistency** - Same CI/CD process across all projects
- **Artifact outputs** - All check actions output artifact IDs, URLs, and paths
- **[Result reuse](/.github/actions/shared/README.md)** - Check actions skip content that already passed (`actions: read`; opt-in for C++, Kotlin and Swift)

## Available Actions

### Code Quality & Testing

| Action | Description | Documentation |
|--------|-------------|---------------|
| [check-python](/.github/actions/check-python) | Python linting (Ruff), type checking, tests with UV | [README](/.github/actions/check-python/README.md) |
| [check-dart](/.github/actions/check-dart) | Dart/Flutter analyze and tests with coverage | [README](/.github/actions/check-dart/README.md) |
| [check-go](/.github/actions/check-go) | Go linting (golangci-lint) and tests | [README](/.github/actions/check-go/README.md) |
| [check-kotlin](/.github/actions/check-kotlin) | Kotlin linting (ktlint) and Gradle unit tests | [README](/.github/actions/check-kotlin/README.md) |
| [check-swift](/.github/actions/check-swift) | Swift linting (SwiftLint) and XCTest tests | [README](/.github/actions/check-swift/README.md) |
| [check-rust](/.github/actions/check-rust) | Rust formatting (rustfmt), linting (clippy), tests and optional release build with cargo | [README](/.github/actions/check-rust/README.md) |
| [check-cpp](/.github/actions/check-cpp) | CMake build, CTest and lcov coverage for C++ | [README](/.github/actions/check-cpp/README.md) |

### Coverage & Changelog

| Action | Description | Documentation |
|--------|-------------|---------------|
| [coverage-comment](/.github/actions/coverage-comment) | Unified coverage reporting for Python, Go, Dart, C++, Kotlin, Rust, Swift | [README](/.github/actions/coverage-comment/README.md) |
| [changelog](/.github/actions/changelog) | Auto-generate changelog for PRs and releases | [README](/.github/actions/changelog/README.md) |

### Docker

| Action | Description | Documentation |
|--------|-------------|---------------|
| [docker-build](/.github/actions/docker-build) | Platform-specific Docker builds with custom build-args | [README](/.github/actions/docker-build/README.md) |

### Reusable Workflows

| Workflow | Description |
|----------|-------------|
| [dependabot-automerge](#dependabot-auto-merge) | Waits for CI and merges Dependabot minor/patch PRs |

> These are the only reusable workflows (`on: workflow_call`) in this repo; everything else is a composite action. A workflow is required here because the Dependabot gate is a job-level `if`.

## Usage Examples

### Python Project with Coverage

```yaml
name: Python Checks

on:
  pull_request:
    branches: [main]

permissions:
  contents: read
  pull-requests: write

jobs:
  lint-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6

      - name: Run Python checks
        id: python-checks
        uses: goldenm-software/layrz-actions/.github/actions/check-python@v1
        with:
          run-tests: true
          coverage-library: "myapp"
          upload-artifact: true

      - name: Post coverage comment
        uses: goldenm-software/layrz-actions/.github/actions/coverage-comment@v1
        with:
          enable-python: true
```

### Dart/Flutter Checks

```yaml
name: Dart Checks

on:
  pull_request:
    branches: [main]

jobs:
  lint-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6

      - uses: goldenm-software/layrz-actions/.github/actions/check-dart@v1
        with:
          flutter-version: "3.38.8"
          run-tests: true
```

### Go Checks

```yaml
name: Go Checks

on:
  pull_request:
    branches: [main]

jobs:
  lint-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6

      - uses: goldenm-software/layrz-actions/.github/actions/check-go@v1
        with:
          run-tests: true
```

### Rust Checks

```yaml
name: Rust Checks

on:
  pull_request:
    branches: [main]

jobs:
  lint-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: layrz-software/layrz-actions/.github/actions/check-rust@v1
        with:
          install-protoc: true # only for crates that compile .proto files
```

### Kotlin/Android Checks

**Basic usage (standalone Gradle project):**

```yaml
name: Kotlin Checks

on:
  pull_request:
    branches: [main]

jobs:
  lint-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6

      - uses: goldenm-software/layrz-actions/.github/actions/check-kotlin@v1
        with:
          gradle-task: testDebugUnitTest
          run-lint: true
          run-tests: true
```

**For Flutter plugin with example app (Android module built via example):**

```yaml
- uses: goldenm-software/layrz-actions/.github/actions/check-kotlin@v1
  with:
    working-directory: example/android
    gradle-task: testDebugUnitTest
    test-results-path: ../build/layrz_push/test-results
    run-lint: true
    run-tests: true
```

### Swift/iOS Checks

Note: This action requires `runs-on: macos-latest` or similar macOS runner.

**Recommended: Lint only hand-written sources (excludes Pods, generated code):**

```yaml
name: Swift Checks

on:
  pull_request:
    branches: [main]

jobs:
  lint-and-test:
    runs-on: macos-latest
    steps:
      - uses: actions/checkout@v6

      - uses: goldenm-software/layrz-actions/.github/actions/check-swift@v1
        with:
          working-directory: example/ios
          lint-directory: ../layrz_push/Sources
          run-lint: true
          run-tests: true
```

**Full directory lint (uses repo .swiftlint.yml if present, otherwise excludes *.g.swift, Pods):**

```yaml
- uses: goldenm-software/layrz-actions/.github/actions/check-swift@v1
  with:
    working-directory: example/ios
    lint-directory: .
    run-lint: true
    run-tests: true
```

### Docker Build (Multi-Architecture)

```yaml
name: Docker Build

on:
  push:
    branches: [main]

permissions:
  contents: read
  packages: write

jobs:
  build-amd64:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6

      - uses: goldenm-software/layrz-actions/.github/actions/docker-build@v1
        with:
          platform: linux/amd64
          registry: ghcr.io
          username: ${{ github.repository_owner }}
          password: ${{ secrets.GITHUB_TOKEN }}

  build-arm64:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6

      - uses: goldenm-software/layrz-actions/.github/actions/docker-build@v1
        with:
          platform: linux/arm64
          registry: ghcr.io
          username: ${{ github.repository_owner }}
          password: ${{ secrets.GITHUB_TOKEN }}
```

### Custom Steps Before/After

```yaml
jobs:
  lint-with-custom-steps:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6

      - name: Setup custom environment
        run: echo "Setting up environment..."

      - uses: goldenm-software/layrz-actions/.github/actions/check-python@v1
        with:
          run-tests: true

      - name: Additional validation
        run: echo "Running additional checks..."
```

### Dependabot Auto-Merge

Reusable workflow that waits for a Dependabot PR's CI checks and merges it directly when everything passed. Place this in the consumer repo as `.github/workflows/dependabot-automerge.yaml`.

It does **not** use GitHub native auto-merge (`gh pr merge --auto`), which only waits for *required* checks. The job polls the PR's checks itself, so it works whether or not the target branch requires checks, and it needs neither rulesets nor the repository's "Allow auto-merge" setting.

```yaml
name: Dependabot auto-merge
on: pull_request
permissions:
  contents: write
  pull-requests: write
  checks: read
  statuses: read
jobs:
  automerge:
    uses: layrz-software/layrz-actions/.github/workflows/dependabot-automerge.yaml@v1
    secrets:
      app-client-id: ${{ secrets.BOT_APP_ID }}
      app-private-key: ${{ secrets.BOT_PRIVATE_KEY }}
```

The `secrets:` block is optional (see below); without it `GITHUB_TOKEN` is used for the merge.

Inputs (all optional):

| Input | Default | Description |
|-------|---------|-------------|
| `update-types` | `version-update:semver-minor,version-update:semver-patch` | Comma-separated `dependabot/fetch-metadata` update types allowed to auto-merge |
| `major-update-ecosystems` | `github_actions` | Comma-separated Dependabot package ecosystems (as reported by `dependabot/fetch-metadata`, e.g. `github_actions`, `docker`, `go_modules`) whose **major** updates are auto-merged in addition to `update-types`. Matching is exact and case-sensitive on trimmed items; `-` and `_` are interchangeable (`github-actions` matches `github_actions`). Set to `''` to restore the old behavior (majors never merge unless listed in `update-types`) |
| `merge-method` | `merge` | `merge`, `squash` or `rebase` (validated). The repository must allow the method, otherwise the job fails |
| `excluded-branches` | `main,next` | Comma-separated target (base) branches that are never auto-merged |
| `checks-timeout-minutes` | `60` | Job time budget in minutes (minimum 10). GitHub expressions cannot do arithmetic, so the job `timeout-minutes` equals this value and checks are awaited for this value minus a 5 minute reserve, so the timeout is reported as a warning instead of a failure |
| `poll-interval-seconds` | `30` | Seconds between check polls |
| `require-checks` | `true` | If no checks other than this workflow's own appear within a ~2 minute grace period, skip with a warning instead of merging untested code. Set to `false` to merge anyway |

Secrets (both optional; used only when both are provided):

| Secret | Description |
|--------|-------------|
| `app-client-id` | GitHub App **Client ID** (org convention: `BOT_APP_ID`) |
| `app-private-key` | GitHub App private key (org convention: `BOT_PRIVATE_KEY`) |

Behavior:

1. The job only runs when the PR author is `dependabot[bot]` (`github.event.pull_request.user.login`, not `github.actor`, so re-runs triggered by a human still work). Other PRs skip the job.
2. PRs targeting an excluded branch (`main` and `next` by default) are skipped with a log line. So are updates whose type is outside `update-types` (minor and patch by default), with one exception: **major updates of GitHub Actions dependencies are auto-merged** (`major-update-ecosystems` defaults to `github_actions`). Majors of every other ecosystem (Go modules, pip, Docker, ...) stay manual.
   - Opt out with `major-update-ecosystems: ''`; extend with e.g. `major-update-ecosystems: github_actions,docker`.
   - Why: action majors are usually runner/Node runtime bumps with unchanged inputs, and leaving them open blocks the batches behind them.
   - Caveat: a major bump of an action is merged after the pull request's own checks only. If the repository's checks do not exercise the workflow that uses that action (for example a release workflow), the first real run happens after the merge.
   - Grouped PRs: `fetch-metadata` reports the highest update type in the group, so a group containing a major counts as major. An empty or unexpected ecosystem never allows a major (fail safe, logged).
3. The job polls `gh pr checks` every `poll-interval-seconds`, logging periodic `Waiting: N pending of M checks (names)` lines.
   - `pass` and `skipping` are OK, `pending` keeps waiting, `fail` or `cancel` stops immediately with a `::warning::` listing the failing checks.
   - "All checks finished" is only accepted after a 120 second settle period since the wait started, so checks from other workflows that register late are not missed. Failures still stop immediately.
   - The workflow's own check is excluded, otherwise it would wait on itself: entries whose workflow name equals the caller workflow (`github.workflow`) or whose name ends in `automerge` (the reusable job shows up as `<caller job> / automerge`) are ignored.
4. Before merging, the PR head SHA is re-read. If it moved (for example a Dependabot rebase) the run skips; a newer run handles the new commit. A `concurrency` group per PR also cancels the older waiting run.
5. The merge is `gh pr merge --<merge-method> --match-head-commit <sha>`. If it fails (conflict, policy) a `::warning::` with the error is logged. The exception is a merge method the repository does not allow: the job fails with an `::error::` naming the method and the setting to change. This is detected from the repository's allowed merge methods, or from GitHub's rejection message when they cannot be read.

Every non-merge outcome (excluded branch, update type, failing checks, timeout, no checks, moved head, not mergeable) ends with a log line or warning and a **successful** job; the job never fails for those. Invalid inputs do fail it, as do checks that can never be read and a merge method the repository does not allow.

Tokens:

- Checks are read with `GITHUB_TOKEN`, so the GitHub App needs no Checks or Statuses permissions.
- When both secrets are set, a token is minted with `actions/create-github-app-token@v3` (scoped to the current repository, minted after the wait because installation tokens expire after 1 hour) and used **only for the merge**. Otherwise `GITHUB_TOKEN` merges. The log states which token type is used (never the token). Why use an app token:
  - It can merge PRs that modify `.github/workflows/` (the app needs **Workflows: write**); `GITHUB_TOKEN` cannot.
  - Merges done with an app token trigger downstream workflows (merges done with `GITHUB_TOKEN` do not).

Requirements:

- The caller must grant `contents: write`, `pull-requests: write`, `checks: read` and `statuses: read` (a called workflow cannot exceed its caller's permissions).
- Using the app token: the secrets must exist as **Dependabot secrets** (org or repo), not only Actions secrets, because the caller runs on Dependabot-triggered events. The GitHub App needs **Contents: write**, **Pull requests: write** and **Workflows: write**, and must be installed on the repository.
- Without the app token, `GITHUB_TOKEN` cannot merge PRs that modify `.github/workflows/`; those stay manual.
- Runner minutes: one job waits per Dependabot PR, bounded by `checks-timeout-minutes`.

## Versioning

All examples use `@v1` which automatically gets the latest stable v1.x.x release:

```yaml
# Recommended: automatic updates within v1.x.x
- uses: goldenm-software/layrz-actions/.github/actions/check-python@v1

# Pin to exact version (no updates)
- uses: goldenm-software/layrz-actions/.github/actions/check-python@v1.0.1

# Not recommended for production
- uses: goldenm-software/layrz-actions/.github/actions/check-python@main
```

- `@v1` is a movable tag pointing to the latest v1.x.x release
- Patch releases automatically update the `v1` tag
- Major releases (v2.0.0) may include breaking changes

## Maintainer Guide

### Creating New Releases

```bash
# Show current version
make current-version

# Patch release (v1.0.1 → v1.0.2)
make push

# Minor release (v1.0.2 → v1.1.0)
make push-minor

# Major release (v1.x.x → v2.0.0)
make push-major
```

See [scripts/README.md](/scripts/README.md) for details.

## Requirements

- GitHub Actions enabled in your repository
- Appropriate permissions (`contents: read`, `pull-requests: write`, `packages: write`)
- Docker BuildKit enabled for docker-build (default in GitHub Actions)

## Contributing

See [CLAUDE.md](/CLAUDE.md) for development guidelines and conventions.

## License

Maintained by [Golden M Software](https://github.com/goldenm-software) for use in Layrz projects.
