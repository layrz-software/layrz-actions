# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.11.0] - 2026-12-29

### Added

- **Upgrade impact:** `check-go` and `check-python` now reuse the result of identical code that already passed, restoring and republishing the coverage files; it needs `actions: read`, and on a reused result no toolchain is installed, so later steps in the job must set up their own. Set `reuse-results: 'false'` to turn it off.
- **Upgrade impact:** `check-dart` and `check-rust` now reuse the result of identical code that already passed; it needs `actions: read`, the resolved dependency versions are part of the comparison, and on a reused result analysis and tests are skipped (Rust also skips apt packages, `cargo-llvm-cov` and the cargo cache). Set `reuse-results: 'false'` to turn it off.
- Opt-in result reuse on `check-cpp`, `check-kotlin` and `check-swift` with `reuse-results: 'true'`; a reused result leaves no build outputs or generated files.
- `reuse-results` and `reuse-retention-days` inputs on all the check actions.
- `cache` input on `check-go`; set `cache: 'false'` to turn Go caching off.

### Changed

- `check-go` now restores the most recent compatible Go cache when `go.sum` changes, instead of starting from an empty one; the first run after upgrading is uncached, and workflows should also run on pushes to their base branches.

### Fixed

- Re-running a `check-dart`, `check-rust`, `check-cpp`, `check-kotlin` or `check-swift` job no longer fails when uploading an artifact that the previous attempt already created.
- On `push`, `check-go` and `check-python` no longer reuse a result while the toolchain cache of the branch is missing, so the next pull request does not start from an empty cache.
- Re-running a `check-go` or `check-python` job no longer fails when uploading a coverage artifact that the previous attempt already created.

## [1.10.0] - 2026-12-28

### Changed

- **Upgrade impact:** `dependabot-automerge` now uses `merge-method: merge` by default instead of `squash`; pass `merge-method: squash` to keep squashing.

### Fixed

- `dependabot-automerge` now fails with an error, instead of passing with a warning and never merging, when the repository does not allow the merge method.
- The `coverage-comment` documentation and the coverage examples now point Python and Go coverage to `lcov.info`.

## [1.9.0] - 2026-12-22

### Added

- `run-race` input on `check-go`; set `run-race: 'false'` to turn the race detector off.

### Changed

- **Upgrade impact:** `check-go` now runs tests with the race detector by default, so existing data races will now fail the job, and the runner needs cgo and a C compiler; set `run-race: 'false'` to keep the previous behaviour.

### Fixed

- When tests fail, `check-go` now prints the failing test output and race traces in the job log, and still publishes the test report and uploads the available artifact files, instead of failing silently.

## [1.8.1] - 2026-12-18

### Fixed

- The `dependabot-automerge` workflow now detects CI checks on Dependabot-triggered runs, so it merges instead of seeing zero checks, and it reports API errors, failing the job if checks can never be read.

## [1.8.0] - 2026-12-14

### Added

- `major-update-ecosystems` input on `dependabot-automerge`, listing the Dependabot ecosystems whose major updates are merged.

### Changed

- **Upgrade impact:** `dependabot-automerge` now also merges major updates of GitHub Actions by default; set the new `major-update-ecosystems` input to an empty string to keep majors unmerged.

## [1.7.1] - 2026-12-13

### Fixed

- `dependabot-automerge` now waits for a settle period before treating checks as complete, so checks registered late by other workflows are not missed.

## [1.7.0] - 2026-12-13

### Added

- `checks-timeout-minutes`, `poll-interval-seconds` and `require-checks` inputs on `dependabot-automerge`.

### Changed

- **Breaking:** callers of `dependabot-automerge` must now also grant `checks: read` and `statuses: read`.
- `dependabot-automerge` now waits for the pull request's checks and merges it directly instead of enabling GitHub native auto-merge.

### Removed

- The `dependabot-automerge` requirement for the repository's "Allow auto-merge" setting and for required status checks on the base branch.

## [1.6.0] - 2026-12-13

### Added

- Optional `app-client-id` and `app-private-key` secrets on `dependabot-automerge`, to merge with a GitHub App token instead of `GITHUB_TOKEN`.

### Changed

- `dependabot-automerge` now skips with a warning when the repository disallows auto-merge or the base branch has no required status checks.

## [1.5.0] - 2026-12-13

### Added

- Reusable `dependabot-automerge` workflow that enables auto-merge on minor and patch Dependabot pull requests, with `update-types`, `merge-method` and `excluded-branches` (default `main,next`) inputs.

## [1.4.1] - 2026-12-13

### Fixed

- `check-cpp` no longer aborts coverage capture on `lcov` "inconsistent" errors with newer `gcov` versions, such as on Ubuntu 26.04 runners.

## [1.4.0] - 2026-12-03

### Added

- `check-rust` action: `rustfmt`, `clippy` with warnings denied, tests with `cargo llvm-cov` coverage, and an optional release build.
- `enable-rust` and `rust-coverage-path` inputs on `coverage-comment` and `coverage-check`, plus `rust-threshold` on `coverage-check`.

## [1.3.32] - 2026-09-19

### Added

- `ignore-missing-metadata-files` input on `check-dart` and `dry-run-publish`, to ignore missing `README.md` and `CHANGELOG.md` issues in the publish dry run.

## [1.3.31] - 2026-09-16

### Added

- `pub-dry-run` and `ignore-publish-advisories` inputs on `check-dart`, to validate publishing with `flutter pub publish --dry-run`.

## [1.3.30] - 2026-09-11

### Added

- `dry-run-publish` action that runs `flutter pub publish --dry-run`, with an `ignore-publish-advisories` input.

## [1.3.29] - 2026-09-06

### Fixed

- `check-go` no longer doubles `working-directory` in the path to `.golangci-lint-version`.

## [1.3.28] - 2026-08-29

### Removed

- The `check-go` warning about a `go.mod` targeting a Go version newer than golangci-lint supports.

## [1.3.27] - 2026-08-29

### Changed

- `check-go` now takes the golangci-lint version only from `.golangci-lint-version` in the working directory, creating it with `v2.11` in the job checkout when missing.

### Removed

- **Breaking:** the `golangci-lint-version` input of `check-go`; pin the version in `.golangci-lint-version` instead.
- Reading the golangci-lint version from `.tool-versions` in `check-go`; use `.golangci-lint-version` instead.

## [1.3.26] - 2026-08-29

### Added

- `check-go` reads the golangci-lint version from the repository's `.golangci-lint-version` or `.tool-versions`.
- `check-go` warns when `go.mod` targets a Go version newer than golangci-lint supports.

### Changed

- The `golangci-lint-version` input of `check-go` now defaults to `auto` instead of `v2.11`, which remains the fallback.

## [1.3.25] - 2026-07-17

### Fixed

- `check-python` now uses `astral-sh/setup-uv` `8.3.2` instead of `v8`.

## [1.3.24] - 2026-07-17

### Added

- `check-swift` caches Swift Package Manager checkouts.

## [1.3.23] - 2026-07-17

No changes: this tag points to the same commit as 1.3.22.

## [1.3.22] - 2026-07-17

### Changed

- `check-go`, `check-python`, `check-kotlin` and `check-swift` use newer major versions of their underlying actions, including `setup-go` v7, `setup-java` v5, `setup-uv` v8 and `cache` v6.

### Fixed

- A failed coverage export in `check-swift` now logs a warning instead of failing a job whose tests passed.
- `check-swift` now searches the test bundle, frameworks and app binaries when exporting coverage.

## [1.3.21] - 2026-07-17

### Fixed

- `check-swift` tests can use the keychain, because simulator builds are now ad-hoc signed.

## [1.3.20] - 2026-07-17

### Added

- `check-kotlin` caches the local Maven repository used by Robolectric, and `check-swift` caches CocoaPods.

## [1.3.19] - 2026-07-17

### Changed

- The `destination` input of `check-swift` now defaults to `auto`, which picks the first available iPhone simulator.

## [1.3.18] - 2026-07-17

### Added

- `swiftlint-version` input on `check-swift` (default `0.57.0`).

### Changed

- `check-swift` downloads the pinned SwiftLint release instead of installing the latest one with Homebrew.

### Fixed

- `check-kotlin` can upload test results and coverage from paths containing `..`, as used by Flutter plugins.

## [1.3.17] - 2026-07-17

### Fixed

- `check-kotlin` generates the Gradle wrapper for Flutter projects when `flutter-version` is set, and explains the failure when `gradlew` is still missing.

## [1.3.16] - 2026-07-17

### Fixed

- `check-swift` no longer lints files excluded by the SwiftLint configuration.

## [1.3.15] - 2026-07-17

### Added

- Coverage output from `check-kotlin` (JaCoCo XML, enabled with `coverage-path`) and `check-swift` (lcov, with `run-coverage` and `coverage-include-pattern`).
- Kotlin and Swift coverage support in `coverage-comment` and `coverage-check`.

## [1.3.14] - 2026-07-17

### Added

- `check-kotlin` action that runs ktlint and Gradle unit tests.
- `check-swift` action that runs SwiftLint and XCTest on macOS runners.

## [1.3.13] - 2026-07-16

### Fixed

- `changelog`, `coverage-comment` and `coverage-check` API calls are retried on network and server errors.
- `changelog` and `coverage-comment` now warn instead of failing the job when the pull request comment cannot be posted.

## [1.3.12] - 2026-05-03

### Fixed

- Invalid YAML in the test step of `check-cpp`.

## [1.3.11] - 2026-05-03

### Fixed

- `check-cpp` writes its JUnit report where the test report step can find it.

## [1.3.10] - 2026-05-03

### Added

- `check-cpp` publishes CTest results as a test report.

## [1.3.9] - 2026-05-03

### Fixed

- `changelog` no longer prints debug lines in the job log.

## [1.3.8] - 2026-05-03

### Fixed

- `changelog` on a repository's first tag now compares against `origin/main~1` instead of listing no changes.

## [1.3.7] - 2026-05-03

Only the `coverage-comment` and `coverage-check` binaries were rebuilt; the history records no user-visible change.

## [1.3.6] - 2026-05-03

### Fixed

- `changelog` considers only `v*` tags when finding the previous release, so other tags no longer produce an empty changelog.

## [1.3.5] - 2026-05-03

### Fixed

- `changelog` fetches the pull request commits before reading the history, for checkouts where they are missing.

## [1.3.4] - 2026-05-03

### Fixed

- `changelog` falls back to `main` as the base when there is no previous tag.

## [1.3.3] - 2026-05-03

### Fixed

- `changelog` now lists the pull request's commits, instead of comparing head and base in the wrong order.
- `changelog` errors are now visible in the job log and fail the step.

## [1.3.2] - 2026-05-03

### Changed

- `check-dart`, `check-go` and `check-python` use `dorny/test-reporter` v3.

## [1.3.1] - 2026-05-02

### Fixed

- Test report publishing in `check-go` and `check-python` now uses reporters supported by `dorny/test-reporter` v2.

## [1.3.0] - 2026-05-02

### Added

- `coverage-check` action that fails the job when line coverage is below a threshold (default 80%), with per-language overrides.

## [1.2.10] - 2026-05-02

### Changed

- **Breaking:** the `check-dart` output `coverage-path` is renamed to `lcov-path`.

### Fixed

- The `check-dart` output now points to `coverage/lcov.info`, where Flutter writes it.

## [1.2.9] - 2026-05-02

### Added

- `lcov-path` and `test-results-path` outputs on `check-go` and `check-python`.
- `check-go` and `check-python` publish test results as a report, which needs the `checks: write` permission.

### Changed

- **Breaking:** `coverage-comment` now reads `lcov.info` for Python and Go, so `python-coverage-path` and `go-coverage-path` must point to lcov files.
- `check-go` writes test output to `test-results.json` instead of the job log.
- `changelog` and `coverage-comment` now run as bundled binaries for Linux and macOS (amd64 and arm64).
- `check-dart` uses `dorny/test-reporter` v2.

### Removed

- `changelog` no longer lists Conventional Commit lines from commit bodies or the text of `BREAKING CHANGE` footers.

## [1.2.8] - 2026-05-02

### Changed

- The check actions upload artifacts with `actions/upload-artifact` v7.

## [1.2.7] - 2026-05-02

### Added

- `exclude-packages` input on `check-go`.

### Changed

- `check-go` now excludes `/examples` packages from tests and coverage by default.

## [1.2.6] - 2026-05-02

### Changed

- `changelog` and `coverage-comment` use `actions/github-script` v9.

## [1.2.5] - 2026-05-02

### Fixed

- `coverage-comment` now counts Dart covered and total lines correctly.

## [1.2.4] - 2026-05-02

### Fixed

- `check-cpp` coverage works with `lcov` 2.0.

## [1.2.3] - 2026-05-02

### Fixed

- `coverage-comment` no longer fails when a coverage file has no matching data.

## [1.2.2] - 2026-05-02

### Changed

- The default `flutter-version` of `check-dart` is now `3.41.9`.

### Fixed

- `check-dart` shows test output in the job log.

## [1.2.1] - 2026-05-02

### Fixed

- `check-cpp` no longer fails on an empty tracefile after filtering coverage.

## [1.2.0] - 2026-05-02

No changes: this tag points to the same commit as 1.1.0.

## [1.1.0] - 2026-05-02

### Added

- `check-cpp` action that builds, tests and collects coverage for CMake projects.
- C++ coverage support in `coverage-comment`, with `enable-cpp` and `cpp-coverage-path` inputs.

## [1.0.0] - 2026-05-02

### Added

- First release, with the `changelog`, `check-dart`, `check-go`, `check-python`, `coverage-comment` and `docker-build` composite actions.

[unreleased]: https://github.com/layrz-software/layrz-actions/compare/v1.11.0...HEAD
[1.11.0]: https://github.com/layrz-software/layrz-actions/compare/v1.10.0...v1.11.0
[1.10.0]: https://github.com/layrz-software/layrz-actions/compare/v1.9.0...v1.10.0
[1.9.0]: https://github.com/layrz-software/layrz-actions/compare/v1.8.1...v1.9.0
[1.8.1]: https://github.com/layrz-software/layrz-actions/compare/v1.8.0...v1.8.1
[1.8.0]: https://github.com/layrz-software/layrz-actions/compare/v1.7.1...v1.8.0
[1.7.1]: https://github.com/layrz-software/layrz-actions/compare/v1.7.0...v1.7.1
[1.7.0]: https://github.com/layrz-software/layrz-actions/compare/v1.6.0...v1.7.0
[1.6.0]: https://github.com/layrz-software/layrz-actions/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/layrz-software/layrz-actions/compare/v1.4.1...v1.5.0
[1.4.1]: https://github.com/layrz-software/layrz-actions/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/layrz-software/layrz-actions/compare/v1.3.32...v1.4.0
[1.3.32]: https://github.com/layrz-software/layrz-actions/compare/v1.3.31...v1.3.32
[1.3.31]: https://github.com/layrz-software/layrz-actions/compare/v1.3.30...v1.3.31
[1.3.30]: https://github.com/layrz-software/layrz-actions/compare/v1.3.29...v1.3.30
[1.3.29]: https://github.com/layrz-software/layrz-actions/compare/v1.3.28...v1.3.29
[1.3.28]: https://github.com/layrz-software/layrz-actions/compare/v1.3.27...v1.3.28
[1.3.27]: https://github.com/layrz-software/layrz-actions/compare/v1.3.26...v1.3.27
[1.3.26]: https://github.com/layrz-software/layrz-actions/compare/v1.3.25...v1.3.26
[1.3.25]: https://github.com/layrz-software/layrz-actions/compare/v1.3.24...v1.3.25
[1.3.24]: https://github.com/layrz-software/layrz-actions/compare/v1.3.23...v1.3.24
[1.3.23]: https://github.com/layrz-software/layrz-actions/compare/v1.3.22...v1.3.23
[1.3.22]: https://github.com/layrz-software/layrz-actions/compare/v1.3.21...v1.3.22
[1.3.21]: https://github.com/layrz-software/layrz-actions/compare/v1.3.20...v1.3.21
[1.3.20]: https://github.com/layrz-software/layrz-actions/compare/v1.3.19...v1.3.20
[1.3.19]: https://github.com/layrz-software/layrz-actions/compare/v1.3.18...v1.3.19
[1.3.18]: https://github.com/layrz-software/layrz-actions/compare/v1.3.17...v1.3.18
[1.3.17]: https://github.com/layrz-software/layrz-actions/compare/v1.3.16...v1.3.17
[1.3.16]: https://github.com/layrz-software/layrz-actions/compare/v1.3.15...v1.3.16
[1.3.15]: https://github.com/layrz-software/layrz-actions/compare/v1.3.14...v1.3.15
[1.3.14]: https://github.com/layrz-software/layrz-actions/compare/v1.3.13...v1.3.14
[1.3.13]: https://github.com/layrz-software/layrz-actions/compare/v1.3.12...v1.3.13
[1.3.12]: https://github.com/layrz-software/layrz-actions/compare/v1.3.11...v1.3.12
[1.3.11]: https://github.com/layrz-software/layrz-actions/compare/v1.3.10...v1.3.11
[1.3.10]: https://github.com/layrz-software/layrz-actions/compare/v1.3.9...v1.3.10
[1.3.9]: https://github.com/layrz-software/layrz-actions/compare/v1.3.8...v1.3.9
[1.3.8]: https://github.com/layrz-software/layrz-actions/compare/v1.3.7...v1.3.8
[1.3.7]: https://github.com/layrz-software/layrz-actions/compare/v1.3.6...v1.3.7
[1.3.6]: https://github.com/layrz-software/layrz-actions/compare/v1.3.5...v1.3.6
[1.3.5]: https://github.com/layrz-software/layrz-actions/compare/v1.3.4...v1.3.5
[1.3.4]: https://github.com/layrz-software/layrz-actions/compare/v1.3.3...v1.3.4
[1.3.3]: https://github.com/layrz-software/layrz-actions/compare/v1.3.2...v1.3.3
[1.3.2]: https://github.com/layrz-software/layrz-actions/compare/v1.3.1...v1.3.2
[1.3.1]: https://github.com/layrz-software/layrz-actions/compare/v1.3.0...v1.3.1
[1.3.0]: https://github.com/layrz-software/layrz-actions/compare/v1.2.10...v1.3.0
[1.2.10]: https://github.com/layrz-software/layrz-actions/compare/v1.2.9...v1.2.10
[1.2.9]: https://github.com/layrz-software/layrz-actions/compare/v1.2.8...v1.2.9
[1.2.8]: https://github.com/layrz-software/layrz-actions/compare/v1.2.7...v1.2.8
[1.2.7]: https://github.com/layrz-software/layrz-actions/compare/v1.2.6...v1.2.7
[1.2.6]: https://github.com/layrz-software/layrz-actions/compare/v1.2.5...v1.2.6
[1.2.5]: https://github.com/layrz-software/layrz-actions/compare/v1.2.4...v1.2.5
[1.2.4]: https://github.com/layrz-software/layrz-actions/compare/v1.2.3...v1.2.4
[1.2.3]: https://github.com/layrz-software/layrz-actions/compare/v1.2.2...v1.2.3
[1.2.2]: https://github.com/layrz-software/layrz-actions/compare/v1.2.1...v1.2.2
[1.2.1]: https://github.com/layrz-software/layrz-actions/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/layrz-software/layrz-actions/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/layrz-software/layrz-actions/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/layrz-software/layrz-actions/releases/tag/v1.0.0
