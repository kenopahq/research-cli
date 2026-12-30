#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C

if (( $# != 3 )); then
    echo 'Usage: test-image.sh IMAGE DIGEST SHA' >&2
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
docker pull --platform linux/amd64 "$ref"
# Preserve any trailing newlines in the label across shell command substitution.
revision=$(docker image inspect --format '{{ json (index .Config.Labels "org.opencontainers.image.revision") }}' "$ref")
if [[ $revision != "\"$sha\"" ]]; then
    echo 'The pulled image revision does not match the checked commit.' >&2
    exit 1
fi
python3 scripts/smoke-hosted.py "$ref"
