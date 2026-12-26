#!/bin/sh
# Builds TypingTutor.flatpak in the project folder.
set -e
cd "$(dirname "$0")/.."
id=io.github.fastrizwaan.TypingTutor
work="${XDG_CACHE_HOME:-$HOME/.cache}/typingtutor-build"
mkdir -p "$work"
if command -v flatpak-builder >/dev/null; then build=flatpak-builder
else build="flatpak run org.flatpak.Builder"; fi
$build --force-clean --state-dir="$work/state" --repo="$work/repo" "$work/app" "flatpak/$id.yaml"
flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo \
    "$work/repo" TypingTutor.flatpak "$id"
echo "Install with: flatpak install --user $PWD/TypingTutor.flatpak"
