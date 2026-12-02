#!/usr/bin/env bash
# 教师工作台 · 校内中心备份脚本
#
# 备份对象是 center.db（账号、知识库、审计、事件）。使用产品自带的
#   python -m app.ops.backup create
# 它用 SQLite VACUUM INTO 生成一致快照，而不是直接复制处于 WAL 状态的库文件。
#
# 用法：
#   sudo bash center/deploy/backup.sh
#   sudo bash center/deploy/backup.sh --prefix /opt/edu-center --data-dir /var/lib/edu-center
#   sudo bash center/deploy/backup.sh --out-dir /srv/backup/edu-center --keep-days 30
#
# 建议用 root 的 cron/systemd timer 每天跑一次，保留 30 天，每学期演练一次恢复。
# 备份里有账号与审计，权限设为 0600，不要放到教师可读的共享目录。

set -euo pipefail
umask 027

PREFIX="/opt/edu-center"
DATA_DIR=""
OUT_DIR="/var/backups/edu-center"
KEEP_DAYS=30

usage() {
    cat <<'EOF'
用法：backup.sh [选项]

  --prefix <目录>    安装目录（默认 /opt/edu-center）
  --data-dir <目录>  数据目录（默认读 <prefix>/.env 的 EDU_DATA_DIR，再退回 /var/lib/edu-center）
  --out-dir <目录>   备份输出目录（默认 /var/backups/edu-center）
  --keep-days <天数> 只保留最近 N 天（默认 30；0 表示不清理）
  -h, --help         显示本帮助
EOF
}

log() { printf '==> %s\n' "$*"; }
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
        --out-dir)
            [[ $# -ge 2 ]] || die "--out-dir 需要一个目录参数"
            OUT_DIR="$2"
            shift 2
            ;;
        --keep-days)
            [[ $# -ge 2 ]] || die "--keep-days 需要一个数字"
            KEEP_DAYS="$2"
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

[[ "$KEEP_DAYS" =~ ^[0-9]+$ ]] || die "--keep-days 必须是非负整数：$KEEP_DAYS"

PREFIX="$(cd -- "$PREFIX" 2>/dev/null && pwd -P)" || die "安装目录不存在：$PREFIX"
PY="$PREFIX/.venv/bin/python"
CENTER_DIR="$PREFIX/services/center"
ENV_FILE="$PREFIX/.env"

[[ -x "$PY" ]] || die "找不到 venv Python：$PY；请先运行 install.sh。"
[[ -d "$CENTER_DIR" ]] || die "找不到中心代码：$CENTER_DIR"

if [[ -z "$DATA_DIR" && -f "$ENV_FILE" ]]; then
    DATA_DIR="$(awk -F= '/^EDU_DATA_DIR=/{value=$2; for (i=3; i<=NF; i++) value=value "=" $i} END{print value}' "$ENV_FILE")"
fi
DATA_DIR="${DATA_DIR:-/var/lib/edu-center}"
[[ "$PREFIX" != "/" ]] || die "安装目录不能是 /"
[[ "$DATA_DIR" != "/" ]] || die "数据目录不能是 /"

[[ -d "$DATA_DIR" ]] || die "数据目录不存在：$DATA_DIR"
[[ -f "$DATA_DIR/center.db" ]] || die "数据库不存在：$DATA_DIR/center.db"

mkdir -p -- "$OUT_DIR"
chmod 0700 "$OUT_DIR" 2>/dev/null || true
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="$OUT_DIR/center-$STAMP.zip"

log "数据目录：$DATA_DIR"
log "输出：$OUT"

cd -- "$CENTER_DIR"
"$PY" -m app.ops.backup create --data-dir "$DATA_DIR" --out "$OUT"

[[ -s "$OUT" ]] || die "备份文件为空：$OUT"
chmod 0600 "$OUT"
if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$OUT" > "$OUT.sha256"
    chmod 0600 "$OUT.sha256"
fi

if [[ "$KEEP_DAYS" -gt 0 ]]; then
    log "清理 $KEEP_DAYS 天前的备份（$OUT_DIR）"
    find "$OUT_DIR" -maxdepth 1 -type f \( -name 'center-*.zip' -o -name 'center-*.zip.sha256' \) \
        -mtime +"$KEEP_DAYS" -print -delete
fi

SIZE="$(du -h "$OUT" | awk '{print $1}')"
log "备份完成：$OUT（$SIZE）"
log "校验：$OUT.sha256"
log "恢复（目标目录必须为空，或显式 --force）："
printf '  %s -m app.ops.backup restore --archive %s --data-dir <空目录>\n' "$PY" "$OUT"
