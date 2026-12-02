#!/usr/bin/env bash
# 教师工作台 · 校内中心升级脚本
#
# 顺序（与 docs/operations.md 一致）：
#   备份 → git pull / 解包 → 停服务 → 替换代码 → pip install -e → 重启 → 健康检查
#
# 失败时只打印回滚步骤，**不自动回滚**：数据库迁移可能已经发生，自动回滚会掩盖问题。
# 回滚要连同升级前的数据备份一起做。
#
# 用法：
#   sudo bash center/deploy/upgrade.sh --archive /tmp/center-0.1.1.tar.gz
#   sudo bash center/deploy/upgrade.sh --git /srv/edu-harness-src
#
# 离线升级用 --archive；--git 需要能访问代码仓库，且工作区必须干净。
# 建议先在测试机演练，升级窗口内不要同时改 .env。

set -euo pipefail
umask 027

PREFIX="/opt/edu-center"
DATA_DIR=""
ARCHIVE=""
GIT_DIR=""
CENTER_PORT=8800
EMBEDDING_PORT=8890
BACKUP_DIR="/var/backups/edu-center"
SERVICE_USER="edu"

usage() {
    cat <<'EOF'
用法：upgrade.sh (--archive <tar.gz> | --git <仓库目录>) [选项]

  --archive <文件>   用构建好的 center-<版本>.tar.gz 升级
  --git <目录>       在干净的 git 工作区执行 git pull --ff-only 后升级
  --prefix <目录>    安装目录（默认 /opt/edu-center）
  --data-dir <目录>  数据目录（默认读 <prefix>/.env 的 EDU_DATA_DIR）
  --backup-dir <目录> 升级前备份输出目录（默认 /var/backups/edu-center）
  --center-port <端口>     健康检查用（默认 8800）
  --embedding-port <端口>  健康检查用（默认 8890）
  -h, --help         显示本帮助

脚本会先备份到 <backup-dir>/center-pre-upgrade-<时间>.zip，再改代码；
健康检查失败时退出码为 1，并打印手动回滚命令。
EOF
}

log() { printf '==> %s\n' "$*"; }
warn() { printf '[警告] %s\n' "$*" >&2; }
die() { printf '[错误] %s\n' "$*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --archive)
            [[ $# -ge 2 ]] || die "--archive 需要一个文件参数"
            ARCHIVE="$2"
            shift 2
            ;;
        --git)
            [[ $# -ge 2 ]] || die "--git 需要一个目录参数"
            GIT_DIR="$2"
            shift 2
            ;;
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
        --backup-dir)
            [[ $# -ge 2 ]] || die "--backup-dir 需要一个目录参数"
            BACKUP_DIR="$2"
            shift 2
            ;;
        --center-port)
            [[ $# -ge 2 ]] || die "--center-port 需要一个端口"
            CENTER_PORT="$2"
            shift 2
            ;;
        --embedding-port)
            [[ $# -ge 2 ]] || die "--embedding-port 需要一个端口"
            EMBEDDING_PORT="$2"
            shift 2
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

if [[ -n "$ARCHIVE" && -n "$GIT_DIR" ]]; then
    die "--archive 与 --git 只能选一个"
fi
if [[ -z "$ARCHIVE" && -z "$GIT_DIR" ]]; then
    die "必须指定 --archive 或 --git（用 --help 查看用法）"
fi

[[ "${EUID}" -eq 0 ]] || die "升级需要 root（要停止/启动 systemd 服务）：请用 sudo。"
command -v systemctl >/dev/null 2>&1 || die "找不到 systemctl。"
systemctl cat edu-center.service >/dev/null 2>&1 || die "未找到 edu-center.service；请先用 install.sh 安装（本脚本只支持 systemd 部署）。"

PREFIX="$(cd -- "$PREFIX" 2>/dev/null && pwd -P)" || die "安装目录不存在：$PREFIX"
PY="$PREFIX/.venv/bin/python"
PIP="$PREFIX/.venv/bin/pip"
CENTER_DIR="$PREFIX/services/center"
EMBEDDING_DIR="$PREFIX/services/embedding"
ENV_FILE="$PREFIX/.env"

[[ -x "$PY" ]] || die "找不到 venv Python：$PY；请先运行 install.sh。"
[[ -x "$PIP" ]] || die "找不到 venv pip：$PIP。"
[[ -d "$CENTER_DIR" ]] || die "找不到中心代码：$CENTER_DIR"

if [[ -z "$DATA_DIR" && -f "$ENV_FILE" ]]; then
    DATA_DIR="$(awk -F= '/^EDU_DATA_DIR=/{value=$2; for (i=3; i<=NF; i++) value=value "=" $i} END{print value}' "$ENV_FILE")"
fi
DATA_DIR="${DATA_DIR:-/var/lib/edu-center}"
[[ -d "$DATA_DIR" ]] || die "数据目录不存在：$DATA_DIR"
[[ "$PREFIX" != "/" ]] || die "安装目录不能是 /"
[[ "$DATA_DIR" != "/" ]] || die "数据目录不能是 /"

STAGE=""
cleanup() {
    if [[ -n "$STAGE" && -d "$STAGE" ]]; then
        rm -rf -- "$STAGE"
    fi
}
trap cleanup EXIT

# ---- 1. 备份（先于任何改动）----
mkdir -p -- "$BACKUP_DIR"
chmod 0700 "$BACKUP_DIR" 2>/dev/null || true
BACKUP_FILE="$BACKUP_DIR/center-pre-upgrade-$(date +%Y%m%d-%H%M%S).zip"
log "升级前备份：$BACKUP_FILE"
(
    cd -- "$CENTER_DIR"
    "$PY" -m app.ops.backup create --data-dir "$DATA_DIR" --out "$BACKUP_FILE"
)
[[ -s "$BACKUP_FILE" ]] || die "备份失败：$BACKUP_FILE 为空"
chmod 0600 "$BACKUP_FILE"

# ---- 2. 取得新代码 ----
if [[ -n "$ARCHIVE" ]]; then
    [[ -f "$ARCHIVE" ]] || die "归档不存在：$ARCHIVE"
    STAGE="$(mktemp -d "${TMPDIR:-/tmp}/edu-center-upgrade.XXXXXX")"
    log "解包：$ARCHIVE"
    tar -xzf "$ARCHIVE" -C "$STAGE"
    CANDIDATE="$(find "$STAGE" -maxdepth 5 -type f -path '*/services/center/pyproject.toml' -print -quit)"
    [[ -n "$CANDIDATE" ]] || die "归档里找不到 services/center/pyproject.toml；不是有效的中心部署包。"
    SRC_ROOT="$(cd -- "$(dirname -- "$CANDIDATE")/../.." && pwd -P)"
else
    GIT_DIR="$(cd -- "$GIT_DIR" 2>/dev/null && pwd -P)" || die "git 工作区不存在：$GIT_DIR"
    [[ -d "$GIT_DIR/.git" ]] || die "不是 git 工作区：$GIT_DIR"
    [[ "$GIT_DIR" != "$PREFIX" ]] || die "git 源目录不能就是安装目录 $PREFIX；请用独立的代码工作区升级。"
    if ! git -C "$GIT_DIR" diff --quiet || ! git -C "$GIT_DIR" diff --cached --quiet; then
        die "git 工作区有未提交改动：$GIT_DIR；请先提交或清理后再升级。"
    fi
    log "拉取代码：git -C $GIT_DIR pull --ff-only"
    git -C "$GIT_DIR" pull --ff-only
    SRC_ROOT="$GIT_DIR"
fi

[[ -f "$SRC_ROOT/services/center/app/asgi.py" ]] || die "新代码缺少 services/center/app/asgi.py。"
[[ -f "$SRC_ROOT/services/embedding/app/main.py" ]] || die "新代码缺少 services/embedding/app/main.py。"

if [[ -f "$SRC_ROOT/VERSION" ]]; then
    log "目标版本：$(tr '\n' ' ' < "$SRC_ROOT/VERSION")"
fi

# ---- 3. 记录可回滚的程序快照 ----
ROLLBACK_DIR="$PREFIX/.rollback/$(date +%Y%m%d-%H%M%S)"
mkdir -p -- "$ROLLBACK_DIR"
chmod 0700 "$ROLLBACK_DIR" 2>/dev/null || true
log "保存当前版本快照：$ROLLBACK_DIR"
cp -a -- "$CENTER_DIR" "$ROLLBACK_DIR/center"
cp -a -- "$EMBEDDING_DIR" "$ROLLBACK_DIR/embedding"
if [[ -d "$PREFIX/center/deploy" ]]; then
    cp -a -- "$PREFIX/center/deploy" "$ROLLBACK_DIR/deploy"
fi
if [[ -f "$ENV_FILE" ]]; then
    cp -a -- "$ENV_FILE" "$ROLLBACK_DIR/env"
fi

print_rollback() {
    cat <<EOF

升级未完成。脚本**没有**自动回滚。
手动回滚（先停服务，再恢复程序文件）：
  systemctl stop edu-center.service edu-embedding.service
  rm -rf "$CENTER_DIR" "$EMBEDDING_DIR"
  cp -a "$ROLLBACK_DIR/center" "$CENTER_DIR"
  cp -a "$ROLLBACK_DIR/embedding" "$EMBEDDING_DIR"
  if [ -d "$ROLLBACK_DIR/deploy" ]; then
    rm -rf "$PREFIX/center/deploy"
    cp -a "$ROLLBACK_DIR/deploy" "$PREFIX/center/deploy"
  fi
  "$PIP" install -e "$CENTER_DIR" -e "$EMBEDDING_DIR"
  systemctl daemon-reload
  systemctl start edu-center.service edu-embedding.service

如果新版本已经迁移过数据库，程序回滚后还需要恢复数据：
  systemctl stop edu-center.service
  "$PY" -m app.ops.backup restore --archive "$BACKUP_FILE" --data-dir "$DATA_DIR" --force
  systemctl start edu-center.service
EOF
}

# ---- 4. 停服务、替换代码 ----
log "停止服务"
systemctl stop edu-center.service edu-embedding.service

log "替换程序文件"
rm -rf -- "$CENTER_DIR" "$EMBEDDING_DIR"
install -d -m 0755 "$CENTER_DIR" "$EMBEDDING_DIR"
cp -a -- "$SRC_ROOT/services/center/." "$CENTER_DIR/"
cp -a -- "$SRC_ROOT/services/embedding/." "$EMBEDDING_DIR/"
rm -f -- "$CENTER_DIR/.env"
rm -rf -- "$CENTER_DIR/.venv" "$CENTER_DIR/data" "$EMBEDDING_DIR/.venv" "$EMBEDDING_DIR/data"
find "$PREFIX/services" -type d \( -name __pycache__ -o -name .pytest_cache \) -prune -exec rm -rf -- {} + 2>/dev/null || true
find "$PREFIX/services" -type f -name '*.pyc' -delete 2>/dev/null || true

if [[ -d "$SRC_ROOT/center/deploy" ]]; then
    rm -rf -- "$PREFIX/center/deploy"
    install -d -m 0755 "$PREFIX/center/deploy"
    cp -a -- "$SRC_ROOT/center/deploy/." "$PREFIX/center/deploy/"
    chmod +x "$PREFIX/center/deploy/"*.sh 2>/dev/null || true
fi
if [[ -f "$SRC_ROOT/docs/operations.md" ]]; then
    install -d -m 0755 "$PREFIX/docs"
    install -m 0644 "$SRC_ROOT/docs/operations.md" "$PREFIX/docs/operations.md"
fi
if [[ -f "$SRC_ROOT/VERSION" ]]; then
    install -m 0644 "$SRC_ROOT/VERSION" "$PREFIX/VERSION"
else
    # git 升级没有构建时生成的 VERSION，就按 pyproject 重新写一份，避免现场版本号停留在旧值。
    NEW_VERSION="$(awk -F'"' '/^version[[:space:]]*=[[:space:]]*"/{print $2; exit}' "$SRC_ROOT/services/center/pyproject.toml")"
    if [[ -n "$NEW_VERSION" ]]; then
        NEW_COMMIT="$(git -C "$SRC_ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
        {
            echo 'product=edu-harness-center'
            echo "version=$NEW_VERSION"
            echo "commit=$NEW_COMMIT"
            echo "built_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
        } > "$PREFIX/VERSION"
        chmod 0644 "$PREFIX/VERSION"
    fi
fi

chown -R "root:$SERVICE_USER" "$PREFIX/services" "$PREFIX/center" 2>/dev/null || true
chmod -R g+rX,o-rwx "$PREFIX/services" "$PREFIX/center" 2>/dev/null || true

# ---- 5. 依赖 ----
log "更新 Python 依赖（pip install -e）"
if ! "$PIP" install --disable-pip-version-check -e "$CENTER_DIR" -e "$EMBEDDING_DIR"; then
    print_rollback
    exit 1
fi

# ---- 6. 重启与健康检查 ----
log "重载 systemd 并启动"
for unit in edu-center.service edu-embedding.service; do
    if [[ -f "$PREFIX/center/deploy/$unit" ]]; then
        sed -e "s|@PREFIX@|$PREFIX|g" -e "s|@DATA_DIR@|$DATA_DIR|g" \
            -- "$PREFIX/center/deploy/$unit" > "/etc/systemd/system/$unit"
        chmod 0644 "/etc/systemd/system/$unit"
    fi
done
systemctl daemon-reload
if ! systemctl start edu-center.service edu-embedding.service; then
    warn "服务启动失败"
    print_rollback
    exit 1
fi

health_ok() {
    local port="$1"
    "$PY" -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:$port/api/health', timeout=2).read()" >/dev/null 2>&1
}

# embedding 是可选的：学校可以 systemctl disable --now edu-embedding 只用哈希检索。
# 只有它仍处于 enabled 时才把健康检查计入失败条件。
embedding_expected=1
if ! systemctl is-enabled --quiet edu-embedding.service 2>/dev/null; then
    embedding_expected=0
fi

ready=0
for _ in $(seq 1 30); do
    if health_ok "$CENTER_PORT"; then
        if [[ "$embedding_expected" -eq 0 ]] || health_ok "$EMBEDDING_PORT"; then
            ready=1
            break
        fi
    fi
    sleep 1
done

if [[ "$ready" -ne 1 ]]; then
    warn "健康检查失败：center=$CENTER_PORT，embedding=$EMBEDDING_PORT"
    warn "查看日志：journalctl -u edu-center -n 80 --no-pager；journalctl -u edu-embedding -n 80 --no-pager"
    print_rollback
    exit 1
fi

log "升级完成：center 与 embedding 健康检查通过"
log "升级前备份：$BACKUP_FILE"
log "程序快照：$ROLLBACK_DIR"
log "如需回滚，按上面的备份与快照手动操作；保留备份直到确认新版本稳定。"
