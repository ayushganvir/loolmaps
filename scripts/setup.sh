#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-$(command -v python3)}"
WORKER_COUNT="${WORKER_COUNT:-3}"
SCRAPER_DIR="${SCRAPER_DIR:-$ROOT_DIR/.deps/google-maps-scraper}"
SCRAPER_BIN="${SCRAPER_BIN:-$SCRAPER_DIR/google-maps-scraper}"
SCRAPER_REPO="${SCRAPER_REPO:-https://github.com/gosom/google-maps-scraper.git}"
WEB_DATA="${WEB_DATA:-../google-maps-scraper/gmapsdata}"

cd "$ROOT_DIR"

usage() {
  cat <<'EOF'
LOL Maps setup helper

Usage:
  ./scripts/setup.sh install       Clone/build google-maps-scraper if needed
  ./scripts/setup.sh seed          Import completed Web UI CSVs, if available
  ./scripts/setup.sh start         Start 3 macOS LaunchAgent workers
  ./scripts/setup.sh stop          Stop LaunchAgent workers
  ./scripts/setup.sh status        Show scrape/export status and worker processes
  ./scripts/setup.sh logs          Tail worker logs
  ./scripts/setup.sh export        Rebuild master CSV/XLSX from completed city CSVs
  ./scripts/setup.sh all           install + seed + start

Environment overrides:
  WORKER_COUNT=3
  PYTHON_BIN=/path/to/python3
  SCRAPER_DIR=/path/to/google-maps-scraper-source
  SCRAPER_BIN=/path/to/google-maps-scraper-binary
  WEB_DATA=/path/to/old/gmapsdata
EOF
}

require_macos_launchctl() {
  if ! command -v launchctl >/dev/null 2>&1; then
    echo "launchctl is required for start/stop on macOS" >&2
    exit 1
  fi
}

install_scraper() {
  mkdir -p "$ROOT_DIR/.deps" "$ROOT_DIR/logs" "$ROOT_DIR/tmp" "$ROOT_DIR/data/raw" "$ROOT_DIR/data/clean" "$ROOT_DIR/exports"
  chmod +x "$ROOT_DIR/scripts/loolmaps.py"

  if [ -x "$SCRAPER_BIN" ]; then
    echo "Using scraper binary: $SCRAPER_BIN"
    return
  fi

  if ! command -v git >/dev/null 2>&1; then
    echo "git is required to clone google-maps-scraper" >&2
    exit 1
  fi
  if ! command -v go >/dev/null 2>&1; then
    echo "go is required to build google-maps-scraper" >&2
    exit 1
  fi

  if [ ! -d "$SCRAPER_DIR/.git" ]; then
    git clone "$SCRAPER_REPO" "$SCRAPER_DIR"
  fi

  (
    cd "$SCRAPER_DIR"
    go mod download
    go build -o google-maps-scraper .
  )
  echo "Built scraper binary: $SCRAPER_BIN"
}

seed_web_data() {
  "$PYTHON_BIN" "$ROOT_DIR/scripts/loolmaps.py" seed-from-web --web-data "$WEB_DATA"
}

worker_plist() {
  local index="$1"
  local plist="$ROOT_DIR/launch/generated/com.loolmaps.worker${index}.plist"
  mkdir -p "$ROOT_DIR/launch/generated" "$ROOT_DIR/logs"
  cat > "$plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.loolmaps.worker${index}</string>
  <key>WorkingDirectory</key>
  <string>$ROOT_DIR</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PYTHON_BIN</string>
    <string>scripts/loolmaps.py</string>
    <string>run-worker</string>
    <string>--index</string>
    <string>$index</string>
    <string>--count</string>
    <string>$WORKER_COUNT</string>
    <string>--scraper-bin</string>
    <string>$SCRAPER_BIN</string>
  </array>
  <key>StandardOutPath</key>
  <string>$ROOT_DIR/logs/launch-worker-${index}.log</string>
  <key>StandardErrorPath</key>
  <string>$ROOT_DIR/logs/launch-worker-${index}.err</string>
  <key>RunAtLoad</key>
  <true/>
</dict>
</plist>
EOF
  echo "$plist"
}

start_workers() {
  require_macos_launchctl
  if [ ! -x "$SCRAPER_BIN" ]; then
    echo "Scraper binary not found at $SCRAPER_BIN. Run ./scripts/setup.sh install first." >&2
    exit 1
  fi
  local uid
  uid="$(id -u)"
  for ((i=0; i<WORKER_COUNT; i++)); do
    local plist
    plist="$(worker_plist "$i")"
    launchctl bootout "gui/$uid" "$plist" >/dev/null 2>&1 || true
    launchctl bootstrap "gui/$uid" "$plist"
    echo "Started com.loolmaps.worker${i}"
  done
}

stop_workers() {
  require_macos_launchctl
  local uid
  uid="$(id -u)"
  for ((i=0; i<WORKER_COUNT; i++)); do
    local plist="$ROOT_DIR/launch/generated/com.loolmaps.worker${i}.plist"
    if [ -f "$plist" ]; then
      launchctl bootout "gui/$uid" "$plist" >/dev/null 2>&1 || true
    else
      launchctl bootout "gui/$uid/com.loolmaps.worker${i}" >/dev/null 2>&1 || true
    fi
    echo "Stopped com.loolmaps.worker${i}"
  done
}

show_status() {
  "$PYTHON_BIN" "$ROOT_DIR/scripts/loolmaps.py" status
  echo
  ps -ef | grep -E 'loolmaps.py|google-maps-scraper' | grep -v grep || true
}

tail_logs() {
  for file in "$ROOT_DIR"/logs/launch-worker-*.log "$ROOT_DIR"/logs/launch-worker-*.err; do
    [ -f "$file" ] || continue
    echo "--- $file"
    tail -40 "$file"
  done
}

case "${1:-}" in
  install)
    install_scraper
    ;;
  seed)
    seed_web_data
    ;;
  start)
    start_workers
    ;;
  stop)
    stop_workers
    ;;
  status)
    show_status
    ;;
  logs)
    tail_logs
    ;;
  export)
    "$PYTHON_BIN" "$ROOT_DIR/scripts/loolmaps.py" export
    ;;
  all)
    install_scraper
    seed_web_data
    start_workers
    ;;
  *)
    usage
    exit 1
    ;;
esac
