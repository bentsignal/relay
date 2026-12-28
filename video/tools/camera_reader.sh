#!/bin/sh
# Builds camera_reader.exe from the camera's SharedFrames.cpp and this folder's pch.h.
# Usage: camera_reader.sh OUT_DIR   (run from the repository root)
set -e
out=$1
src=native/windows/virtual-camera/src
mkdir -p "$out/camera_reader"
cp "$src/SharedFrames.cpp" "$src/SharedFrames.h" "$src/RelayCamera.h" video/tools/camera_reader/pch.h "$out/camera_reader/"
clang --driver-mode=g++ -std=c++17 -O1 -I"$out/camera_reader" video/tools/camera_reader.cpp "$out/camera_reader/SharedFrames.cpp" \
    -fuse-ld=lld -ladvapi32 -o "$out/camera_reader.exe"
