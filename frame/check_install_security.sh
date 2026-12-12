#!/bin/sh
set -eu

frame_dir=$(CDPATH='' cd -P -- "$(dirname -- "$0")" && pwd -P)
image_name=${AVIAN_INSTALL_SECURITY_IMAGE:-avian-frame-install-security:local}

docker build \
  --file "$frame_dir/Dockerfile.install-security" \
  --tag "$image_name" \
  "$frame_dir"
docker run --rm \
  --volume "$frame_dir/..:/source:ro" \
  "$image_name" \
  shellcheck \
    /source/frame/install.sh \
    /source/frame/check_install_security.sh
docker run --rm \
  --volume "$frame_dir/..:/source:ro" \
  --workdir /source/frame \
  "$image_name" \
  python3 -m unittest -v test_install_security
