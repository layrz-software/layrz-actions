# Result reuse

With `development -> next -> main`, every hop creates a new commit with identical content and runs
the same checks again. `check-go` and `check-python` can instead reuse the result of an earlier
successful run of the same content. Workflows, job names, required checks and coverage jobs stay as
they are; the only change a consumer needs is one permission:

```yaml
permissions:
  actions: read
```

Without it the checks run as before, and the log says that `actions: read` is missing.

## What makes two runs the same check

The identity is a hash of:

- the git tree of the checked out commit (`HEAD^{tree}`; on `pull_request` that is the merge ref)
- the action's name and the content of its files, including `shared/reuse.py`
- every input except `artifact-name`, `upload-artifact`, `reuse-results` and `reuse-retention-days`
- the job's `matrix` values, the workflow file path and the job id
- the runner OS, architecture and OS image

## How it works

1. Before installing any toolchain, the action looks for an artifact named
   `reuse-<action>-<identity>` in the same repository.
2. **Hit:** the result files are restored, uploaded again under your `artifact-name` with the same
   layout, all outputs are set, the test report is published from the stored results, and the job
   summary links the run that did the work.
3. **Miss:** the checks run as usual. After full success the action stores the artifact above, even
   when `upload-artifact` is `'false'`.

Any problem (missing permission, API error or timeout, expired or corrupt artifact, a coverage file
without records) is a miss. The feature never fails a job.

Checks always run, without looking for a result, on events other than `pull_request`, `push` and
`merge_group` (for example `schedule` or `workflow_dispatch`) and on re-runs (run attempt above 1).

## Pushes and toolchain caches

Pull requests read the Go and uv caches of their base branch, and a skipped run saves none. So on
`push` a result is only reused when the cache is already saved where that branch can read it (the
branch itself or the default branch): `check-go` sets up Go and probes its cache key without
downloading it, `check-python` sets up uv and requires an exact cache hit. Otherwise the checks run
in full once, which saves it. Any doubt is a full run. This does not apply to `check-go` with
`cache: 'false'`, nor to pull requests.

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

On a hit do not rely on anything a normal run leaves behind (on `push` the toolchain itself is
installed, for the cache check above, but nothing is built or synced):

| | Normal run | Reused result |
|---|---|---|
| `check-go` | Go of `go-version` on `PATH`, `GOTOOLCHAIN=local`, filled module and build caches, `gcov2lcov`, `.golangci-lint-version` if the repository has none | None of these. The runner may have another Go. Only the four result files exist |
| `check-python` | `uv`, the Python interpreter and the synced `.venv` | None of these. Only the three result files exist |

A reused result saves no Go or uv cache.

## Storage

One artifact per successful full run of each check, holding the compressed result files. It expires
after `reuse-retention-days` (default 14, capped by the repository's artifact retention), so storage
is bounded by the number of full runs in that window. It counts against the account's artifact
storage.

## Tests

```bash
python3 -m unittest discover -s tests/reuse
```
