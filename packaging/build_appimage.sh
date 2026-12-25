#!/usr/bin/env bash
# Pack dist/kartenbogen into an AppImage. Needs appimagetool as first argument.
set -euo pipefail
cd "$(dirname "$0")/.."
tool=$1
version=$(uv run python -c "import kartenbogen; print(kartenbogen.__version__)")
folder=build/AppDir
rm -rf "$folder"
mkdir -p "$folder/usr"
cp -r dist/kartenbogen "$folder/usr/bin"
cp packaging/kartenbogen.desktop build/icons/kartenbogen.png "$folder/"
printf '#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/usr/bin/kartenbogen" "$@"\n' > "$folder/AppRun"
chmod +x "$folder/AppRun"
ARCH=x86_64 "$tool" --appimage-extract-and-run "$folder" "dist/Kartenbogen-$version-Linux.AppImage"
