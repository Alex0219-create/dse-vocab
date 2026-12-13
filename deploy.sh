#!/usr/bin/env bash
# 本機一鍵部署：解壓 deploy.zip → 校驗 → bump sw.js → commit → push
# 用法：./deploy.sh /path/to/your/dse-vocab-repo
set -euo pipefail

REPO="${1:-}"
KIT="$(cd "$(dirname "$0")" && pwd)"
ZIP="$KIT/deploy.zip"
PY="$KIT/deploy_from_zip.py"

if [ -z "$REPO" ]; then
  echo "用法：./deploy.sh <你的 repo 資料夾>"
  echo "例子：./deploy.sh ~/dse-vocab"
  exit 1
fi
if [ ! -d "$REPO/.git" ]; then
  echo "ERROR: $REPO 唔係 git repo（搵唔到 .git）"
  exit 1
fi
cp "$ZIP" "$REPO/deploy.zip"
cd "$REPO"
python3 "$PY" --zip deploy.zip --repo . --commit
echo
echo "✅ 完成。想連 deploy.zip 本身都入庫就再 git add deploy.zip && git commit && git push"
