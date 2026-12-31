#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C

pull=true
if [[ ${1-} == --local ]]; then
    pull=false
    shift
fi
if (( $# != 3 )); then
    echo 'Usage: test-image.sh [--local] IMAGE DIGEST SHA' >&2
    exit 2
fi
image=$1 digest=$2 sha=$3
component='[a-z0-9]+(([._]|__|-+)[a-z0-9]+)*'
if [[ ! $image =~ ^docker\.io/$component/$component$ || ${#image} -gt 255 ||
      ! $digest =~ ^sha256:[0-9a-f]{64}$ || ! $sha =~ ^[0-9a-f]{40}$ ]]; then
    echo 'Expected an untagged Docker Hub image, a sha256 digest and a full commit SHA.' >&2
    exit 2
fi

ref="$image@$digest"
if [[ $pull == true ]]; then
    docker pull --platform linux/amd64 "$ref"
fi
# Preserve any trailing newlines in the label across shell command substitution.
format='{{.Os}}/{{.Architecture}} {{ json (index .Config.Labels "org.opencontainers.image.revision") }}'
details=$(docker image inspect --format "$format" "$ref")
if [[ $details != "linux/amd64 \"$sha\"" ]]; then
    echo 'The pulled image platform or revision does not match the checked build.' >&2
    exit 1
fi
python3 scripts/smoke-hosted.py "$ref"
