#!/usr/bin/env bash
# install-kbl-tray.sh — Installiert kbl-tray als Autostart-Dienst
set -e

SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
AUTOSTART_DIR="$HOME/.config/autostart"

echo "=== kbl-tray Installation ==="

# 1) Skript nach /usr/local/bin
echo "[1/3] Kopiere kbl-tray.py nach /usr/local/bin/ ..."
sudo cp "$SRC_DIR/kbl-tray.py" /usr/local/bin/kbl-tray.py
sudo chmod +x /usr/local/bin/kbl-tray.py

# 2) Autostart-Entry
echo "[2/3] Erstelle Autostart-Entry in $AUTOSTART_DIR ..."
mkdir -p "$AUTOSTART_DIR"
cp "$SRC_DIR/kbl-night-monitor.desktop" "$AUTOSTART_DIR/kbl-night-monitor.desktop"

# 3) Sofort starten (für diese Sitzung)
echo "[3/3] Starte kbl-tray.py ..."
pkill -f kbl-tray.py 2>/dev/null || true
nohup /usr/local/bin/kbl-tray.py > /tmp/kbl-tray.log 2>&1 &
echo "    PID: $!"

echo ""
echo "✓ Fertig. kbl-tray läuft und startet ab sofort automatisch beim Login."
echo "  Log: /tmp/kbl-tray.log"
