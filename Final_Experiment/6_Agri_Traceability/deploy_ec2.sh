#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# 6_Agri_Traceability - Standalone AWS EC2 Deploy Script (Port 8081)
# ------------------------------------------------------------------------------
# - Completely isolated from any existing services on this EC2 instance.
# - Uses its own Python venv inside 6_Agri_Traceability/.venv
# - Registers a dedicated systemd service: agri-traceability.service
# - Regenerates 45/15 QR images pointing to http://<PUBLIC_IP>:8081
# ==============================================================================

PORT="${PORT:-8081}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
VENV_DIR="$SCRIPT_DIR/.venv"
RUN_USER="$(whoami)"

# Auto-detect public IPv4 (or allow override via BASE_URL env)
if [ -z "${BASE_URL:-}" ]; then
  PUB_IP="$(curl -s --max-time 3 https://checkip.amazonaws.com || true)"
  PUB_IP="$(echo "$PUB_IP" | tr -d '[:space:]')"
  if [ -n "$PUB_IP" ]; then
    BASE_URL="http://${PUB_IP}:${PORT}"
  else
    BASE_URL="http://16.179.28.173:${PORT}"
  fi
fi

echo "============================================================"
echo " Deploying 6_Agri_Traceability (Standalone)"
echo "  Project Dir : $SCRIPT_DIR"
echo "  Run User    : $RUN_USER"
echo "  Port        : $PORT"
echo "  Base URL    : $BASE_URL"
echo "============================================================"

# 1. Ensure python3-venv is available (Ubuntu/Debian)
if command -v apt-get >/dev/null 2>&1; then
  if ! python3 -m venv --help >/dev/null 2>&1; then
    echo "[1/5] Installing python3-venv..."
    sudo apt-get update -y
    sudo apt-get install -y python3-venv
  fi
fi

# 2. Create isolated virtual environment & install requirements
echo "[2/5] Setting up Python virtual environment..."
if [ ! -d "$VENV_DIR" ]; then
  python3 -m venv "$VENV_DIR"
fi
"$VENV_DIR/bin/pip" install --upgrade pip >/dev/null
"$VENV_DIR/bin/pip" install -r "$SCRIPT_DIR/requirements.txt"

# 3. Ensure SQLite DB exists & regenerate QR images for the live EC2 URL
echo "[3/5] Verifying DB and regenerating QR images for $BASE_URL..."
cd "$BACKEND_DIR"
if [ ! -f "$BACKEND_DIR/agri_traceability.db" ]; then
  "$VENV_DIR/bin/python" seed_mock_db.py
fi
"$VENV_DIR/bin/python" generate_qrs.py --base-url "$BASE_URL"

# 4. Install & start dedicated systemd service
echo "[4/5] Registering systemd service (agri-traceability.service)..."
SERVICE_FILE="/etc/systemd/system/agri-traceability.service"
sudo tee "$SERVICE_FILE" >/dev/null <<EOF
[Unit]
Description=ColdChain Agri Traceability Platform (Standalone Port ${PORT})
After=network.target

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${BACKEND_DIR}
ExecStart=${VENV_DIR}/bin/uvicorn app:app --host 0.0.0.0 --port ${PORT}
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable agri-traceability.service
sudo systemctl restart agri-traceability.service
sleep 2

# 5. Health check
echo "[5/5] Checking service health..."
if curl -fsS "http://127.0.0.1:${PORT}/api/health"; then
  echo ""
  echo "============================================================"
  echo " [SUCCESS] Deployment complete!"
  echo "  - Dashboard : ${BASE_URL}/"
  echo "  - Consumer  : ${BASE_URL}/consumer?id=00155630411260910-A"
  echo "  - 15-QR Sheet: ${BASE_URL}/qr_images/representative_15_sheet.html"
  echo "============================================================"
else
  echo "[ERROR] Service did not respond on port ${PORT}. Recent logs:"
  sudo journalctl -u agri-traceability.service -n 30 --no-pager
  exit 1
fi
