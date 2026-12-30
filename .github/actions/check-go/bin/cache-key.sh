#!/usr/bin/env bash
# Computes the cache directories and keys used by the check-go composite action.
#
# Environment:
#   WORKING_DIRECTORY  Directory of the Go module, relative to the current directory.
#   DEPENDENCY_PATHS   Newline separated files or globs. The first one is relative to
#                      WORKING_DIRECTORY; later ones too, or to the current directory
#                      when nothing matches there. Lines starting with '!' exclude matches.
#   RUN_RACE           'true' when tests run with the race detector.
#   RUN_TESTS          'true' when tests run.
#   RUNNER_OS, RUNNER_ARCH, ImageOS, GITHUB_OUTPUT  Set by the runner.
#
# Outputs: gocache, gomodcache, key, restore-key.
set -e

# Missing on bash 3.2 (macOS), where '**' then behaves like '*'.
shopt -s globstar 2> /dev/null || true
shopt -s nullglob dotglob

FILES=()
EXCLUDED=()

# Prints the files matching a glob ($2) below a directory ($1), one per line.
expand() {
  local match IFS=''
  # Unquoted on purpose: with IFS empty the pattern is globbed but never split.
  for match in "$1"/$2; do
    if [ -f "$match" ]; then
      printf '%s\n' "$match"
    fi
  done
}

# Prints the files matching a pattern, preferring the working directory. The current
# directory is only tried when FALLBACK is set, so a module without go.sum never picks
# up another module's file through the first (default) pattern.
resolve() {
  local matches
  matches=$(expand "${WORKING_DIRECTORY:-.}" "$1")
  if [ -z "$matches" ] && [ -n "$FALLBACK" ]; then
    matches=$(expand . "$1")
  fi
  if [ -n "$matches" ]; then
    printf '%s\n' "$matches"
  fi
}

FALLBACK=''
while IFS= read -r pattern; do
  # Trim surrounding whitespace, including the '\r' of CRLF input.
  pattern="${pattern#"${pattern%%[![:space:]]*}"}"
  pattern="${pattern%"${pattern##*[![:space:]]}"}"
  case "$pattern" in
    '') ;;
    '!'*)
      while IFS= read -r file; do
        EXCLUDED+=("$file")
      done < <(resolve "${pattern#!}")
      ;;
    *)
      while IFS= read -r file; do
        FILES+=("$file")
      done < <(resolve "$pattern")
      ;;
  esac
  if [ -n "$pattern" ]; then
    FALLBACK=1
  fi
done <<< "$DEPENDENCY_PATHS"

SELECTED=()
for file in "${FILES[@]}"; do
  for excluded in "${EXCLUDED[@]}"; do
    if [ "$file" = "$excluded" ]; then
      continue 2
    fi
  done
  SELECTED+=("$file")
done

# A module without dependencies has no go.sum, but its build cache is still useful.
HASH='nosum'
if [ "${#SELECTED[@]}" -gt 0 ]; then
  HASH=$(printf '%s\n' "${SELECTED[@]}" | LC_ALL=C sort -u |
    git hash-object --no-filters --stdin-paths | git hash-object --stdin)
fi

# Lint-only jobs get their own key, so they never occupy the key of a test job.
MODE='notest'
if [ "$RUN_TESTS" = 'true' ]; then
  MODE='norace'
  if [ "$RUN_RACE" = 'true' ]; then
    MODE='race'
  fi
fi

cd "${WORKING_DIRECTORY:-.}"
# Cache keys cannot contain commas; experimental toolchains report spaces and commas.
GO_VERSION=$(go env GOVERSION | tr ' ,' '__')
# ImageOS is unset on self-hosted runners. The image version is left out on purpose: new
# images are frequent and mixed across runners, so it would keep starting from empty caches.
PREFIX="check-go-${RUNNER_OS}-${ImageOS:-selfhosted}-${RUNNER_ARCH}-${GO_VERSION}-${MODE}-"

{
  echo "gocache=$(go env GOCACHE)"
  echo "gomodcache=$(go env GOMODCACHE)"
  echo "key=${PREFIX}${HASH}"
  echo "restore-key=${PREFIX}"
} >> "$GITHUB_OUTPUT"
