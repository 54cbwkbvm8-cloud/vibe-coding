#!/usr/bin/env bash
# 提交前检查：禁止 vendor/、发布包和 180 MB 素材进入 git。
set -euo pipefail

LIMIT_BYTES=$((20 * 1024 * 1024))
cd "$(git rev-parse --show-toplevel)"

fail=0

while IFS= read -r -d '' f; do
  case "$f" in
    vendor/*|*.zip|*.7z|*.7z.exe|pet-src/素材.nwp|pet-src/idle_gif.nwp|pet-src/drag.nwp|pet-src/dance.mp3)
      echo "已忽略但仍在暂存区: $f"
      fail=1
      ;;
  esac
done < <(git diff --cached --name-only -z --diff-filter=ACMR)

while IFS= read -r -d '' f; do
  size=$(stat -f%z "$f" 2>/dev/null || stat -c%s "$f")
  if [ "$size" -gt "$LIMIT_BYTES" ]; then
    echo "超过 20 MB: $f ($size 字节)"
    fail=1
  fi
done < <(git diff --cached --name-only -z --diff-filter=ACMR)

if [ "$fail" -ne 0 ]; then
  echo "检查失败：请把大文件移出 git 并加入 .gitignore。" >&2
  exit 1
fi
echo "OK：暂存区没有大文件或禁止路径。"