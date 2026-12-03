#!/usr/bin/env bash
# Собирает ZIP навыка для загрузки в ChatGPT (Plugins → Skills → Upload) и Claude
# (Settings → Capabilities → Skills). В ZIP папка навыка лежит в корне — этого требуют оба.
#
#   ./scripts/pack_skill.sh            # в dist/
#   ./scripts/pack_skill.sh /tmp/out   # в указанный каталог
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skill_dir="$(dirname "$here")"
name="$(basename "$skill_dir")"
out_dir="${1:-$(cd "$skill_dir/../.." && pwd)/dist}"

mkdir -p "$out_dir"
target="$out_dir/$name.zip"
rm -f "$target"

cd "$(dirname "$skill_dir")"
zip -qr "$target" "$name" \
  -x "*/__pycache__/*" "*.pyc" "*.zip" "*/.DS_Store"

echo "готово: $target ($(du -h "$target" | cut -f1))"
echo "ChatGPT: Plugins → Skills → Add → Upload from computer (Business/Enterprise/Healthcare/Edu)"
echo "Claude:  Settings → Capabilities → Skills → Upload skill (ZIP, папка в корне)"
