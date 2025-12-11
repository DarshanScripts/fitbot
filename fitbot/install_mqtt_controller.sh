#!/usr/bin/env bash
# Install and setup FITBOT MQTT Controller as a systemd service

set -e

SERVICE_NAME="fitbot-mqtt-controller"
SERVICE_FILE="fitbot-mqtt-controller.service"
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

echo "=========================================="
echo "FITBOT MQTT Controller Setup"
echo "=========================================="

# Install paho-mqtt if not already installed
echo "Installing paho-mqtt..."
/home/darshan/Desktop/hmi-lab-scenario/node-red-standalone/.venv/bin/pip install paho-mqtt

# Copy service file to systemd
echo "Installing systemd service..."
sudo cp "$SCRIPT_DIR/$SERVICE_FILE" /etc/systemd/system/

# Reload systemd
echo "Reloading systemd daemon..."
sudo systemctl daemon-reload

# Enable service to start on boot
echo "Enabling service..."
sudo systemctl enable $SERVICE_NAME

# Start service
echo "Starting service..."
sudo systemctl start $SERVICE_NAME

# Wait a moment for service to start
sleep 2

# Show status
echo ""
echo "Service status:"
sudo systemctl status $SERVICE_NAME --no-pager || true

echo ""
echo "=========================================="
echo "✓ Installation complete!"
echo "=========================================="
echo ""
echo "Useful commands:"
echo "  Start:   sudo systemctl start $SERVICE_NAME"
echo "  Stop:    sudo systemctl stop $SERVICE_NAME"
echo "  Restart: sudo systemctl restart $SERVICE_NAME"
echo "  Status:  sudo systemctl status $SERVICE_NAME"
echo "  Logs:    journalctl -u $SERVICE_NAME -f"
echo ""
