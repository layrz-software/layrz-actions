# Result reuse

With `development -> next -> main`, every hop creates a new commit with identical content and runs
the same checks again. The seven check actions can instead reuse the result of an earlier successful
run of the same content. Workflows, job names, required checks and coverage jobs stay as
they are; the only change a consumer needs is one permission:

```yaml
permissions:
  actions: read
```

Without it the checks run as before, and the log says that `actions: read` is missing. A
`permissions` block removes every permission it does not list, so keep `contents: read` and whatever
else the job needs (the test reporter needs `checks: write`).

| Action | `reuse-results` default | Reused files |
|---|---|---|
| `check-go` | `'true'` | `coverage.out`, `coverage-summary.txt`, `lcov.info`, `test-results.json` |
| `check-python` | `'true'` | `coverage.json`, `lcov.info`, `test-results.xml` |
| `check-dart` | `'true'` | `coverage/lcov.info`, `test-results.json` |
| `check-rust` | `'true'` | `lcov.info` (when `coverage` is `'true'`) |
| `check-cpp` | `'false'` | `lcov.info`, `build/test-results.xml` |
| `check-kotlin` | `'false'` | the `test-results-path` directory and the `coverage-path` file |
| `check-swift` | `'false'` | `build/reports/junit/junit.xml`, `build/reports/lcov.info` (when `run-coverage` is `'true'`) |

C++, Kotlin and Swift are opt-in because a reused run leaves no `build/`, `Pods/` or generated files,
so later steps of the same job that need them would fail. `check-rust` with `run-build: 'true'`
always runs in full.

## What makes two runs the same check

The identity is a hash of:

- the git tree of the checked out commit (`HEAD^{tree}`; on `pull_request` that is the merge ref)
- the action's name and the content of its files, including `shared/reuse.py` and `shared/results.py`
- every input except `artifact-name`, `coverage-artifact-name`, `upload-artifact`, `reuse-results` and
  `reuse-retention-days`
- the job's `matrix` values, the workflow file path and the job id
- the runner OS, architecture and OS image
- extra data some actions read at run time: `check-rust` adds the output of `rustc -vV`, and
  `check-dart` the lock files `flutter pub get` resolved (from the workspace root in a pub workspace).
  Both run in full, storing nothing, when it cannot be read

**Not** part of the identity: the Xcode version, apt packages, the runner's CMake, the Java patch
version and other floating versions. A change there can go unnoticed until the stored result expires.

## How it works

1. Before running the checks, the action looks for an artifact named `reuse-<action>-<identity>` in
   the same repository.
2. **Hit:** the result files are restored, uploaded again under your `artifact-name` with the same
   layout, all outputs are set, the test report is published from the stored results, and the job
   summary links the run that did the work.
3. **Miss:** the checks run as usual. After full success the action stores the artifact above, even
   when `upload-artifact` is `'false'`.

Any problem (missing permission, API error or timeout, expired or corrupt artifact, a coverage file
without records) is a miss. The feature never fails a job. A failed check is never stored.

Result files and directories must stay inside the checkout and outside `.git`; a path such as
`../build` is fine when it does. A result directory is stored with every regular file in it and is
replaced as a whole on restore. Nothing is stored when it is missing or empty, holds symbolic links
or tracked files, or contains the working directory. Glob patterns are not expanded, so a
`coverage-path` with wildcards is never stored.

Checks always run, without looking for a result, on events other than `pull_request`, `push` and
`merge_group` (for example `schedule` or `workflow_dispatch`) and on re-runs (run attempt above 1).

## Pushes and toolchain caches

Pull requests read the caches of their base branch, and a skipped run saves none. So on `push` a
result is only reused when the caches are already saved where that branch can read them (the branch
itself or the default branch). Otherwise the checks run in full once, which saves them. Any doubt is
a full run.

| Action | What happens on `push` before the lookup |
|---|---|
| `check-go` | Sets up Go and probes its cache key without downloading it (not with `cache: 'false'`) |
| `check-python` | Sets up uv and requires an exact cache hit |
| `check-dart` | Nothing extra: Flutter setup and `flutter pub get` run on every run, which saves their caches |
| `check-rust` | Probes the `Swatinem/rust-cache` key with `lookup-only` (not with `cache: 'false'`) |
| `check-cpp` | Nothing: it has no cache |
| `check-kotlin` | Sets up Flutter (when used) and Java with its Gradle cache, and probes `~/.m2` when tests run |
| `check-swift` | Sets up Flutter (when used) and probes the CocoaPods and Swift package caches |

## Which pull requests reuse results

The producing run's **head commit** must hold exactly the content being checked.

- A pull request that was up to date with its base when it passed produces a reusable result.
- A pull request behind its base checked a merge that differs from its head, so its result is never
  reused. The next hop runs in full and produces a reusable one.
- After the retention period, or after a new release of the action or new inputs, checks run again.

## Trust model

An artifact is used only when all of these hold: it is not expired; it and its run belong to this
repository, with a head in this repository (never a fork); the run's event is `pull_request`, `push`
or `merge_group`; and the run's head commit tree equals the tree being checked.

**This is not proof against someone with write access to the repository.** On `pull_request` the
workflow that runs comes from the merge of head and base, and GitHub's API does not expose that merge
commit afterwards. Someone who can push branches can open a pull request from the content they want
to skip into a base branch of their own whose workflow uploads a forged artifact. A later pull
request with that content then passes without running the checks, and its diff shows no workflow
change. Code that runs inside a check (tests, build scripts) can also upload one.

What this means for branch protection:

- A green required check can mean "identical content passed elsewhere". The job summary links that
  run; it is the evidence to review.
- The same people can already turn a required check green by editing the workflow in their pull
  request. Branch protection therefore still depends on reviewing changes, above all under
  `.github/`.
- Where that is not acceptable, set `reuse-results: 'false'`.

## When not to use it

Set `reuse-results: 'false'` when the result depends on more than the committed code and the inputs:

- steps before the check that generate or modify files (the identity describes only the commit)
- secrets scans, vulnerability scans, live databases or other external services
- repository variables or secrets that change what the check does
- jobs that differ only in `env` or service containers (`matrix` values are already distinguished)

Floating versions (for example a `golangci-lint` minor version) may move while a result is still
reusable.

## Later steps in the same job

On a hit do not rely on anything a normal run leaves behind. Only the reused files listed above are
created.

| | Absent on a reused result | Still present |
|---|---|---|
| `check-go` | Filled module and build caches, `gcov2lcov`, `.golangci-lint-version` if the repository has none; on `pull_request` and `merge_group` also Go of `go-version` (the runner may have another) | On `push` with `cache: 'true'`, Go of `go-version` with `GOTOOLCHAIN=local` |
| `check-python` | The synced `.venv`; on `pull_request` and `merge_group` also `uv` and the Python interpreter | On `push`, `uv`, the interpreter and the restored uv cache |
| `check-dart` | Build and test outputs | Flutter and the installed dependencies |
| `check-rust` | apt packages and `protoc`, `cargo-llvm-cov`, the restored cargo cache, `target/` (`cache-hit` is `false`) | The Rust toolchain and `rustc-version` |
| `check-cpp` | `lcov`, `ninja`, the requested CMake, `build/` other than the test report | Nothing else |
| `check-kotlin` | ktlint, Gradle outputs, generated files; on `pull_request` and `merge_group` also Flutter and Java | On `push`, Flutter, Java and the Gradle cache |
| `check-swift` | `Pods/`, SwiftLint, `xcpretty`, Xcode build outputs; on `pull_request` and `merge_group` also Flutter | On `push`, Flutter and what `flutter build ios --config-only` generates |

A reused result saves no new dependency cache.

## Storage

One artifact per successful full run of each check, holding the compressed result files. It expires
after `reuse-retention-days` (default 14, capped by the repository's artifact retention), so storage
is bounded by the number of full runs in that window. It counts against the account's artifact
storage.

## Tests

```bash
python3 -m unittest discover -s tests/reuse
```
