#!/bin/sh
set -eu
out=build/site
rm -rf "$out"
mkdir -p "$out/programs"
blood build web --target wasm32-unknown-unknown --emit cdylib --opt z -o "$out/firefly.wasm"
[ -x build/firefly ] || blood build -o build/firefly
cp site/*.js site/*.css site/*.svg site/*.png site/*.webp site/*.woff2 site/sitemap.xml web/firefly.js "$out/"
cp examples/snake.ff examples/sail.path examples/note.txt "$out/programs/"
for name in plot life edit wink; do cp "examples/wick/$name.wick" "$out/programs/"; done
build/firefly debug examples/sort.ff record 'go 120' 'last write data' 'mem data 2' step 'mem data 2' > "$out/debug"
escape() { sed 's/&/\&amp;/g; s/</\&lt;/g' "$1"; }
escape examples/wick/plot.wick > "$out/plot"
escape "$out/debug" > "$out/session"
sed -e "/{{plot.wick}}/ { s/{{plot.wick}}//; r $out/plot" -e "}" -e "/{{debug}}/ { r $out/session" -e "d" -e "}" site/index.html > "$out/index.html"
rm "$out/debug" "$out/plot" "$out/session"
