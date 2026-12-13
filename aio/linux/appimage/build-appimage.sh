#!/usr/bin/env bash
# Builds KartPad-NX-Builder-x86_64.AppImage: the GUI, the builder and its own Python 3.14 (with Tk
# and the built-in zstd the builder needs) in one file, so nothing has to be installed to run it.
#
#   aio/linux/appimage/build-appimage.sh [REPO_ROOT] [OUT_DIR]
#
# REPO_ROOT is a KartPadNX checkout (default: the one this script is in). Needs bash, curl,
# sha256sum and a network connection; the two downloads are cached in ~/.cache/kartpadnx-appimage
# and checked against the SHA-256 values below (KPNX_APPIMAGE_SKIP_VERIFY=1 skips the check, for
# example after you deliberately move to a newer version).
set -euo pipefail

PY_URL="https://github.com/niess/python-appimage/releases/download/python3.14/python3.14.9-cp314-cp314-manylinux2014_x86_64.AppImage"
PY_SHA="4b41368bce1f49c08817ef96fe480e99e38bd34fe5c98fbaaa72b09680453f01"
TOOL_URL="https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage"
TOOL_SHA="ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"
NAME="KartPad-NX-Builder-x86_64.AppImage"

here="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
repo="$(cd "${1:-$here/../../..}" && pwd)"
out="${2:-$here/out}"
cache="${KPNX_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/kartpadnx-appimage}"

die() { echo "build-appimage: $*" >&2; exit 1; }
for tool in curl sha256sum; do command -v "$tool" >/dev/null || die "$tool is required"; done
[ -f "$repo/aio/pipeline/kpnx_aio.py" ] || die "$repo is not a KartPadNX checkout (no aio/pipeline/kpnx_aio.py)"
[ -f "$repo/aio/linux/kartpadnx-gui" ] || die "$repo has no aio/linux/kartpadnx-gui"
ls "$repo"/builder/*.sh >/dev/null 2>&1 || die "$repo/builder/*.sh not found: the game's CMake links through builder/link-switch.sh"

fetch() {   # url sha256 dest
  local url="$1" sha="$2" dest="$3"
  if [ -f "$dest" ] && { [ -n "${KPNX_APPIMAGE_SKIP_VERIFY:-}" ] || echo "$sha  $dest" | sha256sum -c --status; }; then return; fi
  echo "downloading $(basename "$dest")"
  mkdir -p "$(dirname "$dest")"
  curl -fL --retry 3 -o "$dest.part" "$url"
  if [ -z "${KPNX_APPIMAGE_SKIP_VERIFY:-}" ] && ! echo "$sha  $dest.part" | sha256sum -c --status; then
    rm -f "$dest.part"; die "$(basename "$dest") does not match its pinned SHA-256"
  fi
  mv "$dest.part" "$dest"
}
fetch "$PY_URL" "$PY_SHA" "$cache/python.AppImage"
fetch "$TOOL_URL" "$TOOL_SHA" "$cache/appimagetool.AppImage"
chmod +x "$cache/python.AppImage" "$cache/appimagetool.AppImage"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cd "$work"

echo "unpacking Python"
"$cache/python.AppImage" --appimage-extract >/dev/null
app="$work/squashfs-root"
pybin="$(ls "$app"/opt/python3.[0-9]*/bin/python3.[0-9]* | head -1)"
[ -x "$pybin" ] || die "no Python inside the Python AppImage"

"$pybin" -c "import sys, tkinter; from compression import zstd; print('  Python', sys.version.split()[0], '| Tk', tkinter.TkVersion, '| zstd ok')" \
  || die "the bundled Python lacks Tk or zstd"

echo "adding the KartPad-NX builder"
kp="$app/opt/kartpadnx"
mkdir -p "$kp/aio/linux" "$kp/builder"
cp -r "$repo/aio/pipeline" "$repo/aio/manifest" "$kp/aio/"
rm -rf "$kp/aio/manifest/__pycache__"
install -m755 "$repo/aio/linux/kartpadnx-gui" "$kp/aio/linux/kartpadnx-gui"
# the pipeline copies any helper script the downloaded toolkit lacks from here
find "$repo/builder" -maxdepth 1 \( -name '*.sh' -o -name '*.py' \) -exec cp {} "$kp/builder/" \;
for f in LICENSE LICENSE.md COPYING; do [ -f "$repo/$f" ] && cp "$repo/$f" "$kp/" || true; done
find "$app" -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true

rm -f "$app"/python*.desktop "$app"/python*.png "$app/AppRun"
install -m755 "$here/AppRun" "$app/AppRun"
install -m644 "$here/kartpadnx-builder.desktop" "$app/kartpadnx-builder.desktop"
install -m644 "$here/kartpadnx-builder.png" "$app/kartpadnx-builder.png"
ln -sf kartpadnx-builder.png "$app/.DirIcon"

mkdir -p "$out"
echo "building $NAME"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$cache/appimagetool.AppImage" "$app" "$out/$NAME" >"$work/appimagetool.log" 2>&1 \
  || { cat "$work/appimagetool.log" >&2; die "appimagetool failed"; }
chmod +x "$out/$NAME"
echo
echo "Done: $out/$NAME ($(du -h "$out/$NAME" | cut -f1))"
echo "Try:  $out/$NAME --selftest"
