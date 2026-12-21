#!/usr/bin/env bash
# Sequential runner: each config -> wait -> next. Fail-fast.

set -e
set -o pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

CONFIGS_DIR="$SCRIPT_DIR/configs"
LOG_DIR="$SCRIPT_DIR/logs"

mkdir -p "$LOG_DIR"

# sort by filename for deterministic order
shopt -s nullglob
configs=( $(ls "$CONFIGS_DIR"/*.yaml 2>/dev/null | sort) )
shopt -u nullglob

if [ ${#configs[@]} -eq 0 ]; then
    echo "[ERR] no .yaml in $CONFIGS_DIR"
    exit 1
fi

total=${#configs[@]}
echo "===== batch start: $total configs ====="

for i in "${!configs[@]}"; do
    cfg="${configs[$i]}"
    name=$(basename "$cfg" .yaml)
    log="$LOG_DIR/${name}.log"
    idx=$((i + 1))

    echo ""
    echo "===== [$idx/$total] $name ====="
    echo "config: $cfg"
    echo "log:    $log"
    echo "time:   $(date '+%Y-%m-%d %H:%M:%S')"

    # tee: live stdout + full file
    python main.py --config "$cfg" 2>&1 | tee "$log"
    status=${PIPESTATUS[0]}

    if [ $status -ne 0 ]; then
        echo "[FAIL] $name exit=$status -> stop batch"
        exit $status
    fi
    echo "[OK] $name done"
done

echo ""
echo "===== batch complete: $total configs all passed ====="
