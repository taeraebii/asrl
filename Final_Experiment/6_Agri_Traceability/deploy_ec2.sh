#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# 6_Agri_Traceability - Standalone AWS EC2 Deploy Script (Port 8081 + MariaDB)
# ------------------------------------------------------------------------------
# - Completely isolated from any existing services / RDS on this EC2 instance.
# - Installs and configures local MariaDB server on EC2 (127.0.0.1:3306)
# - Uses its own Python venv inside 6_Agri_Traceability/.venv
# - Saves DB credentials to 6_Agri_Traceability/.env (chmod 600)
# - Registers a dedicated systemd service: agri-traceability.service
# - Seeds MariaDB if empty (or force reset with: RESET_DB=1 bash deploy_ec2.sh)
# - Regenerates 45/15 QR images pointing to http://<PUBLIC_IP>:8081
# ==============================================================================

PORT="${PORT:-8081}"
DB_HOST="${DB_HOST:-127.0.0.1}"
DB_PORT="${DB_PORT:-3306}"
DB_NAME="${DB_NAME:-agri_traceability}"
DB_USER="${DB_USER:-agri_user}"
DB_PASSWORD="${DB_PASSWORD:-agri_pass_2026!}"
RESET_DB="${RESET_DB:-0}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
VENV_DIR="$SCRIPT_DIR/.venv"
ENV_FILE="$SCRIPT_DIR/.env"
RUN_USER="$(whoami)"

# Load existing .env if present (preserves custom DB_PASSWORD on re-deploys)
if [ -f "$ENV_FILE" ]; then
  # shellcheck disable=SC1090
  set -a
  source "$ENV_FILE"
  set +a
fi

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
echo " Deploying 6_Agri_Traceability (Standalone + MariaDB)"
echo "  Project Dir : $SCRIPT_DIR"
echo "  Run User    : $RUN_USER"
echo "  Port        : $PORT"
echo "  Base URL    : $BASE_URL"
echo "  MariaDB     : ${DB_USER}@${DB_HOST}:${DB_PORT}/${DB_NAME}"
echo "============================================================"

# 1. Install python3-venv & mariadb-server (Ubuntu/Debian)
if command -v apt-get >/dev/null 2>&1; then
  NEED_APT_UPDATE=0
  if ! python3 -m venv --help >/dev/null 2>&1; then
    NEED_APT_UPDATE=1
  fi
  if ! command -v mariadbd >/dev/null 2>&1 && ! command -v mysqld >/dev/null 2>&1; then
    NEED_APT_UPDATE=1
  fi
  if [ "$NEED_APT_UPDATE" -eq 1 ]; then
    echo "[1/6] Installing python3-venv and mariadb-server..."
    sudo apt-get update -y
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y python3-venv mariadb-server
  else
    echo "[1/6] python3-venv and MariaDB server already installed."
  fi
fi

# 2. Start MariaDB and provision database & user
echo "[2/6] Configuring MariaDB database (${DB_NAME}) and user (${DB_USER})..."
sudo systemctl enable mariadb
sudo systemctl start mariadb

sudo mariadb <<SQL
CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASSWORD}';
CREATE USER IF NOT EXISTS '${DB_USER}'@'127.0.0.1' IDENTIFIED BY '${DB_PASSWORD}';
ALTER USER '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASSWORD}';
ALTER USER '${DB_USER}'@'127.0.0.1' IDENTIFIED BY '${DB_PASSWORD}';
GRANT ALL PRIVILEGES ON \`${DB_NAME}\`.* TO '${DB_USER}'@'localhost';
GRANT ALL PRIVILEGES ON \`${DB_NAME}\`.* TO '${DB_USER}'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL

# Write .env file (600 permissions)
cat > "$ENV_FILE" <<EOF
DB_HOST=${DB_HOST}
DB_PORT=${DB_PORT}
DB_USER=${DB_USER}
DB_PASSWORD=${DB_PASSWORD}
DB_NAME=${DB_NAME}
PORT=${PORT}
EOF
chmod 600 "$ENV_FILE"

# 3. Create isolated virtual environment & install requirements
echo "[3/6] Setting up Python virtual environment..."
if [ ! -d "$VENV_DIR" ]; then
  python3 -m venv "$VENV_DIR"
fi
"$VENV_DIR/bin/pip" install --upgrade pip >/dev/null
"$VENV_DIR/bin/pip" install -r "$SCRIPT_DIR/requirements.txt"

# 4. Seed MariaDB if empty (or when RESET_DB=1) & regenerate QR images
echo "[4/6] Checking MariaDB tables and regenerating QR images for $BASE_URL..."
cd "$BACKEND_DIR"

ROW_COUNT="$(sudo mariadb -N -B -e "SELECT COUNT(*) FROM \`${DB_NAME}\`.harvest_lots;" 2>/dev/null || echo "0")"
if [ "$RESET_DB" = "1" ] || [ "$ROW_COUNT" = "0" ]; then
  echo "  -> Seeding MariaDB (${DB_NAME}) with 7-table schema & 15-lot demo data..."
  "$VENV_DIR/bin/python" seed_mock_db.py
else
  echo "  -> Existing data detected (${ROW_COUNT} harvest_lots). Skipping seed (use RESET_DB=1 to re-seed)."
fi

"$VENV_DIR/bin/python" generate_qrs.py --base-url "$BASE_URL"

# 5. Install & start dedicated systemd service
echo "[5/6] Registering systemd service (agri-traceability.service)..."
SERVICE_FILE="/etc/systemd/system/agri-traceability.service"
sudo tee "$SERVICE_FILE" >/dev/null <<EOF
[Unit]
Description=ColdChain Agri Traceability Platform (Standalone Port ${PORT} + MariaDB)
After=network.target mariadb.service
Wants=mariadb.service

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${BACKEND_DIR}
EnvironmentFile=${ENV_FILE}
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

# 6. Health check
echo "[6/6] Checking service health..."
if curl -fsS "http://127.0.0.1:${PORT}/api/health"; then
  echo ""
  echo "============================================================"
  echo " [SUCCESS] Deployment complete (MariaDB)!"
  echo "  - Dashboard : ${BASE_URL}/"
  echo "  - Consumer  : ${BASE_URL}/consumer?id=00155630411260910-A"
  echo "  - 15-QR Sheet: ${BASE_URL}/qr_images/representative_15_sheet.html"
  echo "  - Health API: ${BASE_URL}/api/health"
  echo "============================================================"
else
  echo "[ERROR] Service did not respond on port ${PORT}. Recent logs:"
  sudo journalctl -u agri-traceability.service -n 30 --no-pager
  exit 1
fi
