#!/bin/sh
# Builds MathLeet.app and puts it in a folder: launcher/install.sh ~/Applications     (make app)
set -e
cd "$(dirname "$0")/.."
root=$(pwd -P) to="$1/MathLeet.app" id=local.mathleet.app
[ -n "$1" ] || { echo "Say which folder it goes in."; exit 1; }
command -v python3 >/dev/null || { echo "Python 3 isn't installed."; exit 1; }
if [ -e "$to" ] && [ "$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$to/Contents/Info.plist" 2>/dev/null)" != "$id" ]; then
  echo "$to is another program, so I left it alone."; exit 1
fi
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
new="$work/MathLeet.app"
mkdir -p "$new/Contents/MacOS" "$new/Contents/Resources" "$work/MathLeet.iconset" "$1"
echo "Building MathLeet.app..."
swiftc -O launcher/main.swift facet/window/Window.swift -o "$new/Contents/MacOS/MathLeet" &
swift launcher/icon.swift "$work/icon.png"
for s in 16 32 128 256 512; do
  sips -z $s $s "$work/icon.png" --out "$work/MathLeet.iconset/icon_${s}x$s.png" >/dev/null
  sips -z $((s * 2)) $((s * 2)) "$work/icon.png" --out "$work/MathLeet.iconset/icon_${s}x$s@2x.png" >/dev/null
done
iconutil -c icns "$work/MathLeet.iconset" -o "$new/Contents/Resources/MathLeet.icns"
wait $!
cp launcher/Info.plist "$new/Contents/Info.plist"
# plutil takes each value as it is, whatever characters are in it
plutil -insert MathLeetRoot -string "$root" "$new/Contents/Info.plist"
plutil -insert MathLeetPython -string "$(python3 -c 'import sys; print(sys.executable)')" "$new/Contents/Info.plist"
# without folders that only this terminal session has
path=$(printf %s "$PATH" | tr ':' '\n' | grep -v -e '/\.claude/' -e '^/private/tmp/' -e '^/var/folders/' -e '^$' | awk '!seen[$0]++' | paste -sd: -)
plutil -insert MathLeetPath -string "$path" "$new/Contents/Info.plist"
codesign --force --sign - "$new" 2>/dev/null
rm -rf "$to"
mv "$new" "$to"
echo "MathLeet is in $1. It opens $root."
