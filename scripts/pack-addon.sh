#!/usr/bin/env bash
# 把项目打成可以直接丢进 HA /addons 的干净目录。
# 用法：bash scripts/pack-addon.sh（Git Bash / WSL / macOS 都行）
# 注意：现在拷的是前端源码，dist 由 HA 构建镜像时用 Node 阶段现打（见 Dockerfile），
# 本机不需要先 npm run build。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/.build/addon"

rm -rf "$OUT"
mkdir -p "$OUT"
cp "$ROOT/config.yaml" "$ROOT/Dockerfile" "$ROOT/.dockerignore" "$OUT/"

cp -r "$ROOT/backend" "$OUT/backend"
# .venv / data 是开发机上的东西，打进镜像会让体积翻倍，还会把本地库带上去
rm -rf "$OUT/backend/.venv" "$OUT/backend/data" "$OUT/backend/__pycache__"

mkdir -p "$OUT/frontend"
# 前端要源码和 lock，不要本机的 node_modules / dist / 环境文件
(cd "$ROOT/frontend" && tar cf - \
  --exclude=node_modules --exclude=dist --exclude=.vscode --exclude=.env --exclude='.env.*' .) \
  | (cd "$OUT/frontend" && tar xf -)

echo "打包完成：$OUT"
echo "下一步：把 $OUT 里的所有内容拷到 HA 的 /addons/cook_recipes/（不是拷这个文件夹本身）"
