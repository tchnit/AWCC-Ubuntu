#!/usr/bin/env bash
# Offline artifact only. Does not load a module or change the installed app.
set -euo pipefail
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="$(mktemp -d /tmp/awcc-enable31-log-build.XXXXXX)"
cleanup() {
  rm -rf -- "$BUILD_DIR"
}
trap cleanup EXIT
cp "$PROJECT_DIR/research/sources/upstream-v7.0/dell-smm-hwmon.c" "$BUILD_DIR/"
cp "$PROJECT_DIR/research/module-enable31-log/Makefile" "$BUILD_DIR/"
patch --batch --fuzz=0 -d "$BUILD_DIR" -p1 < "$PROJECT_DIR/research/patches/0002-EXPERIMENTAL-x17-r1-30a3.patch"
patch --batch --fuzz=0 -d "$BUILD_DIR" -p1 < "$PROJECT_DIR/research/patches/0003-enable31-diagnostic-logging.patch"
make -C "$BUILD_DIR" all
install -m 0644 "$BUILD_DIR/dell-smm-hwmon-x17r1-enable31-log.ko" "$PROJECT_DIR/research/module-enable31-log/"
install -m 0644 "$BUILD_DIR/Module.symvers" "$PROJECT_DIR/research/module-enable31-log/"
modinfo "$PROJECT_DIR/research/module-enable31-log/dell-smm-hwmon-x17r1-enable31-log.ko"
sha256sum "$PROJECT_DIR/research/module-enable31-log/dell-smm-hwmon-x17r1-enable31-log.ko"
