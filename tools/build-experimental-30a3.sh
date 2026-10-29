#!/usr/bin/env bash
# Workspace-only build. Never installs, loads, unloads, or writes hardware.
set -euo pipefail
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="$(mktemp -d /tmp/awcc-30a3-build.XXXXXX)"
cleanup() {
  rm -rf -- "$BUILD_DIR"
}
trap cleanup EXIT
cp "$PROJECT_DIR/research/sources/upstream-v7.0/dell-smm-hwmon.c" "$BUILD_DIR/"
cp "$PROJECT_DIR/research/module-30a3/Makefile" "$BUILD_DIR/"
patch --batch --fuzz=0 -d "$BUILD_DIR" -p1 < "$PROJECT_DIR/research/patches/0002-EXPERIMENTAL-x17-r1-30a3.patch"
make -C "$BUILD_DIR" all
install -m 0644 "$BUILD_DIR/dell-smm-hwmon-x17r1-30a3.ko" "$PROJECT_DIR/research/module-30a3/"
install -m 0644 "$BUILD_DIR/Module.symvers" "$PROJECT_DIR/research/module-30a3/"
modinfo "$PROJECT_DIR/research/module-30a3/dell-smm-hwmon-x17r1-30a3.ko"
sha256sum "$PROJECT_DIR/research/module-30a3/dell-smm-hwmon-x17r1-30a3.ko"
