#!/usr/bin/env bash
# 教师工作台 · 校内中心部署包构建脚本
#
# 产物：dist/center-<version>.tar.gz
# 内容：services/center、services/embedding、center/deploy、docs/operations.md、VERSION
# 排除：.venv、__pycache__、.pytest_cache、data、.env、数据库/秘密文件、*.pyc
#
# 版本号取自 services/center/pyproject.toml 的 version。
# 脚本只做文件操作，不执行 pip、docker，也不联网；可在任意目录执行。
#
# 用法：
#   bash center/packaging/build-center.sh
#   OUT_DIR=/srv/release bash center/packaging/build-center.sh

set -euo pipefail
umask 022

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd -P)"
OUT_DIR="${OUT_DIR:-$ROOT/dist}"

CENTER_PYPROJECT="$ROOT/services/center/pyproject.toml"
[[ -f "$CENTER_PYPROJECT" ]] || { echo "[错误] 缺少 $CENTER_PYPROJECT" >&2; exit 1; }

VERSION="$(awk -F'"' '/^version[[:space:]]*=[[:space:]]*"/{print $2; exit}' "$CENTER_PYPROJECT")"
[[ -n "$VERSION" ]] || { echo "[错误] 无法从 $CENTER_PYPROJECT 读取 version" >&2; exit 1; }

PKG_NAME="center-$VERSION"
OUT_FILE="$OUT_DIR/$PKG_NAME.tar.gz"

# 先清掉上一次产物，避免构建中途失败时留下“旧包 + 新校验和”的误导组合。
rm -f -- "$OUT_FILE" "$OUT_FILE.sha256"

command -v tar >/dev/null 2>&1 || { echo "[错误] 找不到 tar" >&2; exit 1; }

STAGE="$(mktemp -d "${TMPDIR:-/tmp}/edu-center-build.XXXXXX")"
cleanup() {
    rm -rf -- "$STAGE"
}
trap cleanup EXIT

mkdir -p -- "$STAGE/$PKG_NAME" "$OUT_DIR"

echo "==> 收集文件（版本 $VERSION）"
# 用 tar 管道复制，保留权限与目录结构；--exclude 按路径分量匹配。
tar -C "$ROOT" -cf - \
    --exclude='.venv' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='.pytest_cache' \
    --exclude='data' \
    --exclude='.env' \
    --exclude='.env.*' \
    --exclude='*.db' \
    --exclude='*.db-wal' \
    --exclude='*.db-shm' \
    --exclude='secret_key' \
    --exclude='admin_password.txt' \
    services/center \
    services/embedding \
    center/deploy \
    docs/operations.md \
    | tar -C "$STAGE/$PKG_NAME" -xf -

# 保留 .env.example：上面的 .env.* 通配会误伤它，单独补回来。
if [[ -f "$ROOT/services/center/.env.example" ]]; then
    mkdir -p -- "$STAGE/$PKG_NAME/services/center"
    cp -p -- "$ROOT/services/center/.env.example" "$STAGE/$PKG_NAME/services/center/.env.example"
fi

# VERSION 记录产品版本、代码版本与构建时间，便于现场核对升级包。
{
    echo 'product=edu-harness-center'
    echo "version=$VERSION"
    if git -C "$ROOT" rev-parse --short HEAD >/dev/null 2>&1; then
        echo "commit=$(git -C "$ROOT" rev-parse --short HEAD)"
    else
        echo "commit=unknown"
    fi
    echo "built_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
} > "$STAGE/$PKG_NAME/VERSION"

# ---- 安全检查：交付包里不能有秘密/本地数据 ----
FORBIDDEN="$(tar -C "$STAGE" -czf - "$PKG_NAME" | tar -tzf - | grep -E '(^|/)(\.env|secret_key|admin_password\.txt|[^/]+\.db(-wal|-shm)?)$' || true)"
if [[ -n "$FORBIDDEN" ]]; then
    echo "[错误] 交付包里出现秘密或本地数据文件，已中止：" >&2
    echo "$FORBIDDEN" >&2
    exit 1
fi

echo "==> 生成压缩包"
tar -C "$STAGE" -czf "$OUT_FILE" "$PKG_NAME"

[[ -s "$OUT_FILE" ]] || { echo "[错误] 产物为空：$OUT_FILE" >&2; exit 1; }

if command -v sha256sum >/dev/null 2>&1; then
    (cd -- "$OUT_DIR" && sha256sum "$PKG_NAME.tar.gz" > "$PKG_NAME.tar.gz.sha256")
elif command -v shasum >/dev/null 2>&1; then
    (cd -- "$OUT_DIR" && shasum -a 256 "$PKG_NAME.tar.gz" > "$PKG_NAME.tar.gz.sha256")
else
    echo "[警告] 没有 sha256sum/shasum，跳过校验和" >&2
fi

SIZE="$(du -h "$OUT_FILE" | awk '{print $1}')"
FILES="$(tar -tzf "$OUT_FILE" | wc -l | tr -d ' ')"
CHECKSUM="$(if [[ -f "$OUT_FILE.sha256" ]]; then awk '{print $1}' "$OUT_FILE.sha256"; else echo '(未生成)'; fi)"

echo ''
echo '构建完成。'
echo "产物：$OUT_FILE"
echo "大小：$SIZE"
echo "条目：$FILES"
echo "SHA-256：$CHECKSUM"
echo "校验文件：$OUT_FILE.sha256"
echo '用法：tar -xzf <产物>，然后 sudo bash center-<版本>/center/deploy/install.sh'
