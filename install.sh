#!/bin/sh
# Builds the Flatpak and installs it for you alone (no root needed). --uninstall removes it; progress is kept.
# To install into /usr/local instead, use: sudo ./setup --install
set -e
cd "$(dirname "$0")"
id=io.github.fastrizwaan.TypingTutor

case "${1:-}" in
    "") ;;
    --uninstall) exec flatpak uninstall --user "$id" ;;
    *) echo "Usage: $0 [--uninstall]" >&2; exit 2 ;;
esac

command -v flatpak >/dev/null || { echo "Please install flatpak first." >&2; exit 1; }
hub() {
    flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
    flatpak install --user -y flathub "$@"
}
version=$(sed -n "s/^runtime-version: *'\(.*\)'/\1/p" "flatpak/$id.yaml")
for part in Platform Sdk; do
    flatpak info "org.gnome.$part//$version" >/dev/null 2>&1 || hub "org.gnome.$part//$version"
done
command -v flatpak-builder >/dev/null || flatpak info org.flatpak.Builder >/dev/null 2>&1 || hub org.flatpak.Builder

./flatpak/build.sh
flatpak install --user -y --or-update ./TypingTutor.flatpak
echo "Installed. Open Typing Tutor from your applications, or run: flatpak run $id"
