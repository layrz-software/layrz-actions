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
| [dependabot-automerge](#dependabot-auto-merge) | Enables GitHub auto-merge on Dependabot minor/patch PRs |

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

Reusable workflow that enables GitHub auto-merge on Dependabot PRs. Place this in the consumer repo as `.github/workflows/dependabot-automerge.yaml`.

Without a GitHub App (uses `GITHUB_TOKEN`):

```yaml
name: Dependabot auto-merge
on: pull_request
permissions:
  contents: write
  pull-requests: write
jobs:
  automerge:
    uses: layrz-software/layrz-actions/.github/workflows/dependabot-automerge.yaml@v1
```

With a GitHub App token:

```yaml
name: Dependabot auto-merge
on: pull_request
permissions:
  contents: write
  pull-requests: write
jobs:
  automerge:
    uses: layrz-software/layrz-actions/.github/workflows/dependabot-automerge.yaml@v1
    secrets:
      app-client-id: ${{ secrets.BOT_APP_ID }}
      app-private-key: ${{ secrets.BOT_PRIVATE_KEY }}
```

Inputs (all optional):

| Input | Default | Description |
|-------|---------|-------------|
| `update-types` | `version-update:semver-minor,version-update:semver-patch` | Comma-separated `dependabot/fetch-metadata` update types allowed to auto-merge |
| `merge-method` | `squash` | `squash`, `merge` or `rebase` (validated) |
| `excluded-branches` | `main,next` | Comma-separated target (base) branches that are never auto-merged |

Secrets (both optional; used only when both are provided):

| Secret | Description |
|--------|-------------|
| `app-client-id` | GitHub App **Client ID** (org convention: `BOT_APP_ID`) |
| `app-private-key` | GitHub App private key (org convention: `BOT_PRIVATE_KEY`) |

When both are set, a token is minted with `actions/create-github-app-token@v3`, scoped to the current repository, and used for the API calls and `gh pr merge --auto`. Otherwise `GITHUB_TOKEN` is used. The log states which token type is used (never the token). Why use an app token:

- It can merge PRs that modify `.github/workflows/` (the app needs **Workflows: write**); `GITHUB_TOKEN` cannot.
- Merges done with an app token trigger downstream workflows (merges done with `GITHUB_TOKEN` do not).

Behavior:

- The job only runs when the PR author is `dependabot[bot]` (`github.event.pull_request.user.login`, not `github.actor`, so re-runs triggered by a human still work). Other PRs skip the job.
- Auto-merge is intended for `development`-style branches. PRs targeting `main` or `next` (the default `excluded-branches`) are skipped with a log line and never merged by this workflow.
- Major updates are never auto-merged by default; they are skipped with a log line.

Safety guards (run before enabling auto-merge; on failure the job emits a `::warning::` and exits successfully, it never fails):

1. **Allow auto-merge** must be enabled on the repository (`allow_auto_merge`), otherwise: `Allow auto-merge is disabled for this repository; skipping`.
2. The base branch must have at least one `required_status_checks` rule (ruleset via `repos/{repo}/rules/branches/{branch}`) or classic branch protection with required checks (404/403 are tolerated), otherwise: `Base branch has no required status checks; auto-merge would merge without waiting for CI; skipping`.

Because of guard 2 it is safe to install the caller workflow before rulesets are ready: nothing is merged until required checks exist.

Prerequisites:

- The repo setting **Allow auto-merge** must be enabled.
- The target branch must have required status checks (ruleset or branch protection), see the guards above.
- The caller must grant `contents: write` and `pull-requests: write` (a called workflow cannot exceed its caller's permissions).
- Using the app token: the secrets must exist as **Dependabot secrets** (org or repo), not only Actions secrets, because the caller runs on Dependabot-triggered events. The GitHub App needs **Pull requests: write**, **Contents: write** and **Workflows: write**, and must be installed on the repository.
- Without the app token, `GITHUB_TOKEN` cannot merge PRs that modify `.github/workflows/`; those stay manual.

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
