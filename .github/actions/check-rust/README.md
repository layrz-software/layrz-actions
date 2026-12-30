# Rust Checks

Run Rust formatting (rustfmt), linting (clippy), tests and an optional release build with cargo.

Run it **after** `actions/checkout`. The action never checks out code itself, so the caller keeps
control of submodules and tokens (for example a GitHub App token to read a private submodule).

## Usage

Plain Rust repository:

```yaml
jobs:
  lint-rust:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: layrz-software/layrz-actions/.github/actions/check-rust@v1
```

With defaults it runs `cargo fmt --all --check`, `cargo clippy --locked --all-targets -- -D warnings`
and `cargo test --locked`.

### Protobuf / tonic repository with a submodule and an amd64 + arm64 build matrix

```yaml
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      # The .proto files live in a private submodule: the default GITHUB_TOKEN cannot read
      # other repositories, so mint a GitHub App token and give it to checkout.
      - uses: actions/create-github-app-token@v3
        id: app-token
        with:
          client-id: ${{ secrets.BOT_APP_ID }}
          private-key: ${{ secrets.BOT_PRIVATE_KEY }}
          owner: ${{ github.repository_owner }}

      - uses: actions/checkout@v7
        with:
          submodules: true
          token: ${{ steps.app-token.outputs.token }}

      - uses: layrz-software/layrz-actions/.github/actions/check-rust@v1
        with:
          install-protoc: true

  build:
    strategy:
      fail-fast: false
      matrix:
        include:
          - platform: amd64
            runner: ubuntu-latest
          - platform: arm64
            runner: ubuntu-24.04-arm
    runs-on: ${{ matrix.runner }}
    steps:
      - uses: actions/create-github-app-token@v3
        id: app-token
        with:
          client-id: ${{ secrets.BOT_APP_ID }}
          private-key: ${{ secrets.BOT_PRIVATE_KEY }}
          owner: ${{ github.repository_owner }}

      - uses: actions/checkout@v7
        with:
          submodules: true
          token: ${{ steps.app-token.outputs.token }}

      # Only the release build runs here: format, clippy and tests already ran in `checks`.
      - uses: layrz-software/layrz-actions/.github/actions/check-rust@v1
        with:
          install-protoc: true
          run-fmt: false
          run-clippy: false
          run-tests: false
          run-build: true
```

Each architecture gets its own cache automatically (the cache key includes the runner OS and
architecture).

## Inputs

| Input | Description | Required | Default |
|-------|-------------|----------|---------|
| `working-directory` | Directory containing `Cargo.toml` (cargo commands run here) | No | `.` |
| `toolchain` | Toolchain to install (`stable`, `1.90.0`, `nightly`, ...). Empty = use the repo's `rust-toolchain.toml` / `rust-toolchain`, or `stable` when there is none | No | `` |
| `run-fmt` | Check formatting with `cargo fmt --all --check` | No | `true` |
| `run-clippy` | Lint with `cargo clippy` | No | `true` |
| `run-tests` | Run `cargo test` | No | `true` |
| `run-build` | Run `cargo build --release` (off by default: usually done per architecture in a matrix) | No | `false` |
| `locked` | Pass `--locked` to clippy, test and build | No | `true` |
| `workspace` | Pass `--workspace` to clippy, test and build | No | `false` |
| `all-features` | Pass `--all-features` to clippy, test and build | No | `false` |
| `features` | Comma-separated features (`--features`), e.g. `tls,metrics` | No | `` |
| `clippy-args` | Extra arguments for `cargo clippy` (before the `--` separator) | No | `--all-targets` |
| `deny-warnings` | Treat every clippy warning as an error (`-D warnings`) | No | `true` |
| `test-args` | Extra arguments for `cargo test`, e.g. `--lib` or `-- --nocapture` | No | `` |
| `build-args` | Extra arguments for `cargo build --release`, e.g. `--bin my-service` | No | `` |
| `install-protoc` | Install `protoc` and the well-known protos for `build.rs` scripts that compile `.proto` files (tonic/prost). On apt runners installs `protobuf-compiler` (the binary) and `libprotobuf-dev` (the `google/protobuf/*.proto` includes such as `struct.proto`); each is skipped when already present (`protoc` on `PATH`, `/usr/include/google/protobuf/struct.proto` on disk) | No | `false` |
| `apt-packages` | Space-separated extra apt packages (e.g. `libssl-dev pkg-config`). Already-installed ones are skipped | No | `` |
| `coverage` | Collect coverage while running tests (`cargo llvm-cov`). Only applies when `run-tests` is `true`; tests then run once, under coverage | No | `true` |
| `coverage-ignore-regex` | Regex of file paths to exclude from the report (`--ignore-filename-regex`), e.g. `(src/bin/\|generated)` | No | `` |
| `upload-artifact` | Whether to upload the coverage artifact | No | `true` |
| `artifact-name` | Name for the coverage artifact | No | `rust-coverage` |
| `cache` | Cache `~/.cargo` and `target/` with `Swatinem/rust-cache@v2` | No | `true` |
| `cache-key` | Extra suffix for the cache key, to separate caches of different jobs | No | `` |
| `reuse-results` | Whether to skip the checks when identical code already passed them (needs `actions: read`). Ignored with `run-build: true` | No | `true` |
| `reuse-retention-days` | Days a successful result can be reused | No | `14` |

## Outputs

| Output | Description |
|--------|-------------|
| `rustc-version` | Version string of the `rustc` compiler that ran the checks |
| `cache-hit` | Whether the cargo cache was restored (empty when `cache` is `false`; `false` on a reused result) |
| `coverage-path` | Path to the `lcov.info` file |
| `lcov-path` | Path to the `lcov.info` file |
| `artifact-id` | ID of the uploaded artifact |
| `artifact-url` | URL of the uploaded artifact |

The coverage outputs are only set when `run-tests` and `coverage` are both `true`.

## What It Does

Every check is its own step, so the failing one is obvious in the Actions UI.

1. **Install system packages** (only with `install-protoc` or `apt-packages`): installs what is
   missing via `apt-get` (using `sudo` only when not root; `brew` for `protoc` on macOS) and does
   nothing when everything is already present.
2. **Setup Rust toolchain**: installs the compiler through `rustup`. Order of precedence:
   the `toolchain` input; else the repo's `rust-toolchain.toml` (see below); else `stable`.
   `rustfmt` and `clippy` are added when a check needs them.
3. **Cache cargo**: restores/saves dependencies with `Swatinem/rust-cache@v2`.
4. **Resolve cargo flags**: builds the shared flags (`--locked`, `--workspace`, ...) once.
5. **Show tool versions**: prints `rustc`, `cargo`, `rustfmt`, `clippy` and `protoc` versions in a log group.
6. **Check formatting (rustfmt)**, **Lint (clippy)**, **Run tests** / **Run tests with coverage**,
   **Build (release)**: each runs only when enabled.
7. **Upload coverage artifact**: uploads `lcov.info` (retention: 1 day), like `check-python` and `check-go`.

Works on x86_64 and arm64 GitHub-hosted Ubuntu runners. On self-hosted Linux runners it needs
`rustup` already installed; it skips `apt-get`/`sudo` when `protoc` and the requested packages are
already present.

## Result reuse

When identical content already passed this check with the same configuration and compiler (`rustc -vV`), the action skips formatting, clippy and tests, republishes `lcov.info` and sets the same outputs. It needs `actions: read` on the job:

```yaml
permissions:
  actions: read
  contents: read
```

The toolchain is still installed, but apt packages, `cargo-llvm-cov` and the cargo cache are not, so later steps must
not rely on them or on `target/`. With `run-build: 'true'` the action always runs in full. On `push` with
`cache: 'true'` a result is reused only once the cargo cache is saved.

Without the permission, or on any problem, the checks run as usual. Read the
[design and trust model](../shared/README.md) before relying on it for branch protection.

## Rust Concepts Used Here

- **`rust-toolchain.toml`**: a file in the repo root that pins the compiler version and components
  (rustfmt, clippy) for everyone. When it exists and `toolchain` is empty, the action installs
  exactly what it declares, so CI uses the same compiler as local builds.
- **`--locked`**: makes cargo fail if `Cargo.lock` is missing or out of date instead of rewriting
  it, so CI builds exactly the dependency versions that were committed (like `uv sync --frozen`).
- **`-D warnings`** (`deny-warnings`): clippy only prints warnings and exits 0 by default. Denying
  them turns every warning into an error so lint regressions fail the check.
- **Cache**: `~/.cargo` (downloaded crates) and `target/` (compiled dependencies), keyed by
  `Cargo.lock`, the compiler version and the runner OS/arch. The crate under test is not cached.

## Notes

- Put your own `--` in `clippy-args` only if you set `deny-warnings: false`; the action appends
  `-- -D warnings` itself.
- Argument inputs (`clippy-args`, `test-args`, `build-args`) are split on whitespace; quoting inside
  them is not interpreted.
- Set `CARGO_TERM_COLOR` yourself in the workflow `env:` to change the log colors (the action sets
  `always` only when it is unset).

## Coverage

When `run-tests` is `true` (default) and `coverage` is `true` (default), tests run **once**, through
`cargo llvm-cov --lcov --output-path lcov.info`, instead of plain `cargo test`. It honours `locked`,
`workspace`, `all-features`, `features` and `test-args`, fails on a failing test like `cargo test`, and
prints a summary table in the log. Set `coverage: false` to skip the instrumentation and run plain
`cargo test`.

- The action installs the `llvm-tools-preview` rustup component and the prebuilt `cargo-llvm-cov`
  binary (`taiki-e/install-action@v2`, no compilation), on x86_64 and arm64 Linux.
- `coverage-ignore-regex` drops paths from the report only (generated code, lab binaries); the code is
  still compiled and tested.
- The artifact (`rust-coverage` by default, retention 1 day) contains `lcov.info`, the same layout
  `coverage-comment` and `coverage-check` read with `enable-rust: true`.

Full workflow for a protobuf/tonic repository:

```yaml
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          submodules: true
      - uses: layrz-software/layrz-actions/.github/actions/check-rust@v1
        with:
          install-protoc: true
          coverage-ignore-regex: '(src/bin/|generated)'

  coverage:
    runs-on: ubuntu-latest
    needs: checks
    permissions:
      contents: read
      pull-requests: write
    steps:
      - uses: actions/download-artifact@v8
        with:
          name: rust-coverage
          path: rust-coverage

      - uses: layrz-software/layrz-actions/.github/actions/coverage-comment@v1
        with:
          enable-rust: true

      - uses: layrz-software/layrz-actions/.github/actions/coverage-check@v1
        with:
          enable-rust: true
          threshold: 90
```
