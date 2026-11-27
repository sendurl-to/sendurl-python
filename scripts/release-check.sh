#!/usr/bin/env bash
# Decides what the Release workflow does for pyproject.toml's version, and
# writes name, version, prerelease, publish, release and target to
# $GITHUB_OUTPUT (or stdout outside Actions). Never prints a token.
#
# - Runs for main only: any other GITHUB_REF fails.
# - The version must be a canonical PEP 440 public version (no local part:
#   PyPI refuses those). a/b/rc/dev versions are GitHub prereleases (pip
#   skips them unless asked, so they never become the default install).
# - "Already published" means PyPI answers 200 for exactly this version.
#   404 means publish. Any other answer (an error, a redirect, no answer)
#   fails the run rather than guessing.
# - The release targets this run's commit when this run publishes. PyPI
#   records no commit for a release, so for a version already on PyPI the
#   release is created only from a manual run that names the commit
#   (TARGET_SHA, the workflow_dispatch input target_sha): 40 hex characters,
#   a commit of this repository, and an ancestor of main. Otherwise no release.
#
# Environment: GITHUB_REF, GITHUB_SHA, GITHUB_EVENT_NAME, GITHUB_OUTPUT,
# TARGET_SHA, GH_TOKEN (to see whether the Release exists), and for tests
# PYPI_URL (default https://pypi.org).
set -euo pipefail

out="${GITHUB_OUTPUT:-/dev/stdout}"
pypi="${PYPI_URL:-https://pypi.org}"

ref="${GITHUB_REF:-}"
if [ -n "$ref" ] && [ "$ref" != "refs/heads/main" ]; then
  echo "::error::Releases run from main only (this run is on ${ref})."
  exit 1
fi

meta="$(python3 - <<'PY'
import tomllib

with open("pyproject.toml", "rb") as f:
    project = tomllib.load(f)["project"]
print(project["name"])
print(project["version"])
PY
)"
name="$(printf '%s\n' "$meta" | sed -n 1p)"
version="$(printf '%s\n' "$meta" | sed -n 2p)"

# PEP 440, canonical public form: [N!]N(.N)*[{a|b|rc}N][.postN][.devN].
pep440='^([1-9][0-9]*!)?(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*))*((a|b|rc)(0|[1-9][0-9]*))?(\.post(0|[1-9][0-9]*))?(\.dev(0|[1-9][0-9]*))?$'
if ! [[ "$version" =~ $pep440 ]]; then
  echo "::error::pyproject.toml version is not a canonical PEP 440 version: ${version}"
  exit 1
fi
# PyPI project names: ASCII letters, digits, '.', '_' and '-', starting and ending alphanumeric.
if ! [[ "$name" =~ ^([A-Za-z0-9]|[A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9])$ ]]; then
  echo "::error::Unexpected package name: ${name}"
  exit 1
fi

if [[ "$version" =~ (a|b|rc|\.dev)(0|[1-9][0-9]*) ]]; then
  prerelease=true
else
  prerelease=false
fi

# No -L: a redirect is an unexpected answer, not something to follow.
status="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' \
  --max-time 30 --retry 3 --retry-delay 5 \
  "${pypi}/pypi/${name}/${version}/json" || true)"

release=true
case "$status" in
  200)
    publish=false
    echo "::notice::${name} ${version} is already on PyPI; nothing to publish."
    target="${TARGET_SHA:-}"
    if [ -z "$target" ]; then
      echo "::warning::${name} ${version} is on PyPI, which records no commit. To create its tag and release, run this workflow by hand with target_sha set to the commit it was published from."
      release=false
    elif ! [[ "$target" =~ ^[0-9a-f]{40}$ ]] \
      || ! git cat-file -e "${target}^{commit}" 2>/dev/null \
      || ! git merge-base --is-ancestor "$target" HEAD 2>/dev/null; then
      echo "::warning::target_sha '${target}' is not a full commit SHA on main of this repository; no tag or release is created."
      target=""
      release=false
    fi
    ;;
  404)
    publish=true
    echo "::notice::${name} ${version} is not on PyPI yet; it will be published."
    if [ -n "${TARGET_SHA:-}" ]; then
      echo "::notice::target_sha is ignored: this run publishes, so the release is this run's commit."
    fi
    target="${GITHUB_SHA:-$(git rev-parse HEAD)}"
    ;;
  *)
    echo "::error::PyPI answered '${status}' for ${name} ${version} (expected 200 or 404)."
    exit 1
    ;;
esac

# Nothing to do when the GitHub Release (and its tag) already exists.
if [ "$release" = true ] && [ -n "${GH_TOKEN:-}" ] && gh release view "v${version}" >/dev/null 2>&1; then
  echo "::notice::Release v${version} already exists."
  release=false
fi

{
  echo "name=${name}"
  echo "version=${version}"
  echo "prerelease=${prerelease}"
  echo "publish=${publish}"
  echo "release=${release}"
  echo "target=${target}"
} >>"$out"
