#!/usr/bin/env bash
# 教师工作台 · 校内中心安装脚本
#
# 做六件事：
#   1. 建安装目录与 venv；
#   2. 复制 services/center 与 services/embedding，并 pip install -e；
#   3. 从模板生成 <prefix>/.env（不覆盖已有文件），提示修改 EDU_ADMIN_PASSWORD；
#   4. 安装 systemd 单元（edu-center.service / edu-embedding.service）；
#   5. systemctl daemon-reload、enable --now；
#   6. 做一次健康检查并打印地址。
#
# 用法：
#   sudo bash center/deploy/install.sh
#   sudo bash center/deploy/install.sh --prefix /opt/edu-center --data-dir /var/lib/edu-center
#   bash center/deploy/install.sh --no-systemd --prefix "$HOME/edu-center" --data-dir "$HOME/edu-center-data"
#
# 离线安装：pip 会读取 PIP_NO_INDEX / PIP_FIND_LINKS，可先在联网机器上用
#   pip download -d vendor/wheels ... 准备 wheels，再：
#   sudo PIP_NO_INDEX=1 PIP_FIND_LINKS=/path/vendor/wheels bash center/deploy/install.sh
#
# 本脚本不修改既有 .env；重复执行是幂等的（程序文件会被新版本替换，数据目录保留）。

set -euo pipefail

PREFIX="/opt/edu-center"
DATA_DIR="/var/lib/edu-center"
USE_SYSTEMD=1
SERVICE_USER="edu"

usage() {
    cat <<'EOF'
用法：install.sh [选项]

  --prefix <目录>    安装目录（默认 /opt/edu-center）
  --data-dir <目录>  数据目录（默认 /var/lib/edu-center）
  --no-systemd       不安装 systemd 单元，只准备目录/venv/.env，打印手动启动命令
  -h, --help         显示本帮助

环境变量：
  PYTHON_BIN         指定 Python 解释器（默认 python3，要求 3.11+）
  EDU_ADMIN_PASSWORD 可选；在首次生成 .env 时写入管理员初始口令
  PIP_NO_INDEX / PIP_FIND_LINKS  透传给 pip，用于离线 wheels
EOF
}

log() { printf '==> %s\n' "$*"; }
warn() { printf '[警告] %s\n' "$*" >&2; }
die() { printf '[错误] %s\n' "$*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --prefix)
            [[ $# -ge 2 ]] || die "--prefix 需要一个目录参数"
            PREFIX="$2"
            shift 2
            ;;
        --data-dir)
            [[ $# -ge 2 ]] || die "--data-dir 需要一个目录参数"
            DATA_DIR="$2"
            shift 2
            ;;
        --no-systemd)
            USE_SYSTEMD=0
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            die "未知参数：$1（用 --help 查看用法）"
            ;;
    esac
done

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PKG_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd -P)"

[[ -f "$PKG_ROOT/services/center/app/asgi.py" ]] || die "找不到 services/center/app/asgi.py；请在解压后的交付包内运行本脚本。"
[[ -f "$PKG_ROOT/services/embedding/app/main.py" ]] || die "找不到 services/embedding/app/main.py；交付包不完整。"

# 防手滑：这两个路径会被 rm -rf / cp，不能是根目录。
[[ "$PREFIX" != "/" ]] || die "安装目录不能是 /"
[[ "$DATA_DIR" != "/" ]] || die "数据目录不能是 /"

if [[ "$USE_SYSTEMD" -eq 1 ]]; then
    [[ "${EUID}" -eq 0 ]] || die "安装 systemd 单元需要 root：请用 sudo，或加 --no-systemd 做用户级安装。"
    command -v systemctl >/dev/null 2>&1 || die "找不到 systemctl；请加 --no-systemd。"
fi

PYTHON_BIN="${PYTHON_BIN:-python3}"
command -v "$PYTHON_BIN" >/dev/null 2>&1 || die "找不到 $PYTHON_BIN；请安装 Python 3.11+ 或设置 PYTHON_BIN。"
"$PYTHON_BIN" - <<'PY' || die "Python 版本过低：需要 3.11 或更高版本。"
import sys
raise SystemExit(0 if sys.version_info >= (3, 11) else 1)
PY

mkdir -p -- "$PREFIX"
PREFIX="$(cd -- "$PREFIX" && pwd -P)"
mkdir -p -- "$DATA_DIR"
DATA_DIR="$(cd -- "$DATA_DIR" && pwd -P)"

log "安装目录：$PREFIX"
log "数据目录：$DATA_DIR"

if [[ "$USE_SYSTEMD" -eq 1 ]]; then
    if ! getent group "$SERVICE_USER" >/dev/null 2>&1; then
        log "创建系统组：$SERVICE_USER"
        groupadd --system "$SERVICE_USER"
    fi
    if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
        log "创建系统用户：$SERVICE_USER"
        useradd --system --gid "$SERVICE_USER" --home-dir "$PREFIX" --shell /usr/sbin/nologin "$SERVICE_USER"
    fi
    install -d -o "$SERVICE_USER" -g "$SERVICE_USER" -m 0750 "$DATA_DIR"
else
    chmod 0750 "$DATA_DIR" 2>/dev/null || true
fi

# ---- 程序文件 ----
log "复制服务代码"
if [[ "$PKG_ROOT" != "$PREFIX" ]]; then
    mkdir -p -- "$PREFIX/services" "$PREFIX/center"
    rm -rf -- "$PREFIX/services/center" "$PREFIX/services/embedding"
    mkdir -p -- "$PREFIX/services/center" "$PREFIX/services/embedding"
    cp -a -- "$PKG_ROOT/services/center/." "$PREFIX/services/center/"
    cp -a -- "$PKG_ROOT/services/embedding/." "$PREFIX/services/embedding/"
    rm -rf -- "$PREFIX/center/deploy"
    mkdir -p -- "$PREFIX/center/deploy"
    if [[ -d "$PKG_ROOT/center/deploy" ]]; then
        cp -a -- "$PKG_ROOT/center/deploy/." "$PREFIX/center/deploy/"
    fi
    if [[ -f "$PKG_ROOT/docs/operations.md" ]]; then
        mkdir -p -- "$PREFIX/docs"
        cp -p -- "$PKG_ROOT/docs/operations.md" "$PREFIX/docs/operations.md"
        chmod 0644 "$PREFIX/docs/operations.md" 2>/dev/null || true
    fi
    if [[ -f "$PKG_ROOT/VERSION" ]]; then
        cp -p -- "$PKG_ROOT/VERSION" "$PREFIX/VERSION"
        chmod 0644 "$PREFIX/VERSION" 2>/dev/null || true
    fi
else
    log "包目录就是安装目录，跳过代码复制"
fi

# 交付包里不应有开发环境的东西；从仓库直接运行时也清掉，避免把本地 .env/数据库带进安装目录。
rm -f -- "$PREFIX/services/center/.env"
rm -rf -- "$PREFIX/services/center/.venv" "$PREFIX/services/center/data" "$PREFIX/services/embedding/.venv" "$PREFIX/services/embedding/data"
find "$PREFIX/services" -type d \( -name __pycache__ -o -name .pytest_cache \) -prune -exec rm -rf -- {} + 2>/dev/null || true
find "$PREFIX/services" -type f -name '*.pyc' -delete 2>/dev/null || true
if compgen -G "$PREFIX/center/deploy/*.sh" >/dev/null; then
    chmod +x "$PREFIX/center/deploy/"*.sh
fi

# ---- venv 与依赖 ----
VENV="$PREFIX/.venv"
PY="$VENV/bin/python"
PIP="$VENV/bin/pip"
if [[ ! -x "$PY" ]]; then
    log "创建 venv：$VENV"
    "$PYTHON_BIN" -m venv "$VENV"
fi
[[ -x "$PIP" ]] || die "venv 缺少 pip：$PIP（请删除 $VENV 后重试）"

log "安装 services/center 与 services/embedding（pip install -e）"
"$PIP" install --disable-pip-version-check -e "$PREFIX/services/center" -e "$PREFIX/services/embedding"

# ---- 环境变量 ----
ENV_FILE="$PREFIX/.env"
ENV_TEMPLATE="$PREFIX/center/deploy/env.example"
if [[ ! -f "$ENV_FILE" ]]; then
    [[ -f "$ENV_TEMPLATE" ]] || die "缺少环境变量模板：$ENV_TEMPLATE"
    cp -- "$ENV_TEMPLATE" "$ENV_FILE"
    # 数据目录以本次参数为准；用 awk 而不是 sed，避免路径里的 & / | 被当成替换语法。
    awk -v dir="$DATA_DIR" '
        /^EDU_DATA_DIR=/ { print "EDU_DATA_DIR=" dir; next }
        { print }
    ' "$ENV_FILE" > "$ENV_FILE.tmp"
    mv -- "$ENV_FILE.tmp" "$ENV_FILE"

    # 可选：调用方在环境里给了初始口令，就写进 .env（不打印）。
    if [[ -n "${EDU_ADMIN_PASSWORD:-}" ]]; then
        EDU_ADMIN_PASSWORD="$EDU_ADMIN_PASSWORD" "$PYTHON_BIN" - "$ENV_FILE" <<'PY'
import os
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
password = os.environ["EDU_ADMIN_PASSWORD"]
lines = []
for line in path.read_text(encoding="utf-8").splitlines():
    if line.startswith("EDU_ADMIN_PASSWORD="):
        line = "EDU_ADMIN_PASSWORD=" + password
    lines.append(line)
path.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
        log "已把环境变量 EDU_ADMIN_PASSWORD 写入 .env"
    fi

    chmod 0640 "$ENV_FILE"
    if [[ "$USE_SYSTEMD" -eq 1 ]]; then
        chown "root:$SERVICE_USER" "$ENV_FILE"
    fi
    log "已生成 $ENV_FILE"
else
    log "保留已有 $ENV_FILE（不覆盖）"
fi

# ---- 权限 ----
if [[ "$USE_SYSTEMD" -eq 1 ]]; then
    chown -R "root:$SERVICE_USER" "$PREFIX/services" "$PREFIX/center" 2>/dev/null || true
    chmod -R g+rX,o-rwx "$PREFIX/services" "$PREFIX/center" 2>/dev/null || true
    chown -R "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR"
fi

# ---- systemd ----
if [[ "$USE_SYSTEMD" -eq 1 ]]; then
    UNIT_DIR="/etc/systemd/system"
    for unit in edu-center.service edu-embedding.service; do
        src="$PREFIX/center/deploy/$unit"
        [[ -f "$src" ]] || die "缺少 systemd 单元：$src"
        sed -e "s|@PREFIX@|$PREFIX|g" -e "s|@DATA_DIR@|$DATA_DIR|g" -- "$src" > "$UNIT_DIR/$unit"
        chmod 0644 "$UNIT_DIR/$unit"
    done
    systemctl daemon-reload
    systemctl enable --now edu-center.service edu-embedding.service

    health_ok() {
        "$PY" -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8800/api/health", timeout=2).read()' >/dev/null 2>&1
    }
    ready=0
    for _ in $(seq 1 20); do
        if health_ok; then
            ready=1
            break
        fi
        sleep 1
    done
    if [[ "$ready" -eq 1 ]]; then
        log "中心健康检查通过：http://127.0.0.1:8800/api/health"
    else
        warn "中心尚未通过健康检查；用 journalctl -u edu-center -n 50 查看日志。"
    fi
else
    log "已跳过 systemd（--no-systemd）。手动启动："
    cat <<EOF
  cd "$PREFIX/services/center"
  "$PY" -m uvicorn app.asgi:app --host 127.0.0.1 --port 8800
  cd "$PREFIX/services/embedding"
  "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8890
EOF
fi

cat <<EOF

安装完成。
  中心地址：http://127.0.0.1:8800（管理控制台 /admin）
  环境变量：$ENV_FILE
  数据目录：$DATA_DIR
  程序目录：$PREFIX

请立即检查 $ENV_FILE：
  - EDU_ADMIN_PASSWORD 至少 12 位（留空则首次启动随机生成到 $DATA_DIR/admin_password.txt）；
  - EDU_SCHOOL_NAME / EDU_SCHOOL_CODE 改成学校实际信息；
  - 配好 EDU_LLM_* 才能生成；配好 EDU_EMBEDDING_URL 并 POST /api/kb/reindex 才是语义检索。
修改后：systemctl restart edu-center edu-embedding
EOF
