#!/usr/bin/env bash
set -euo pipefail

BACKEND_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$BACKEND_DIR/.." && pwd)"
OUTPUT_DIR="$PROJECT_DIR/infrastructure/build"
PACKAGE_DIR="$(mktemp -d)"
trap 'rm -rf "$PACKAGE_DIR"' EXIT

python3 -m pip install --only-binary=:all: -r "$BACKEND_DIR/requirements.txt" -t "$PACKAGE_DIR"
cp -R "$BACKEND_DIR/app" "$PACKAGE_DIR/app"
cd "$PACKAGE_DIR"
mkdir -p "$OUTPUT_DIR"
python3 - "$PACKAGE_DIR" "$OUTPUT_DIR/madad-backend.zip" <<'PY'
import os
import sys
import zipfile

root, destination = sys.argv[1:]
with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for current, directories, filenames in os.walk(root):
        directories[:] = sorted(directory for directory in directories if directory != "__pycache__")
        for filename in sorted(filenames):
            if filename.endswith(".pyc"):
                continue
            path = os.path.join(current, filename)
            relative_path = os.path.relpath(path, root).replace(os.sep, "/")
            entry = zipfile.ZipInfo(relative_path, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = (os.stat(path).st_mode & 0xFFFF) << 16
            with open(path, "rb") as source:
                archive.writestr(entry, source.read(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
PY
printf 'Created %s\n' "$OUTPUT_DIR/madad-backend.zip"
