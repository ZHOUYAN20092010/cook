#!/usr/bin/env bash
# 把项目打成可以直接丢进 HA /addons 的干净目录。
# 用法：bash scripts/pack-addon.sh（Git Bash / WSL / macOS 都行）
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/.build/addon"

if [ ! -d "$ROOT/frontend/dist" ]; then
  echo "缺少 frontend/dist，请先在 frontend 下执行 npm run build" >&2
  exit 1
fi

rm -rf "$OUT"
mkdir -p "$OUT"
cp "$ROOT/config.yaml" "$ROOT/Dockerfile" "$ROOT/.dockerignore" "$OUT/"

cp -r "$ROOT/backend" "$OUT/backend"
# .venv / data 是开发机上的东西，打进镜像会让体积翻倍，还会把本地库带上去
rm -rf "$OUT/backend/.venv" "$OUT/backend/data" "$OUT/backend/__pycache__"

mkdir -p "$OUT/frontend"
cp -r "$ROOT/frontend/dist" "$OUT/frontend/dist"

echo "打包完成：$OUT"
echo "下一步：把 $OUT 里的所有内容拷到 HA 的 /addons/cook_recipes/（不是拷这个文件夹本身）"
