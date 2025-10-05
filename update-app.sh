#!/bin/bash

# Quick Update Script for LTI Reporter
# Use this to update application code without full redeployment
# Usage: sudo ./update-app.sh

echo "🔄 LTI Reporter Update Script"
echo "============================="

# Check if we're in the right directory
if [[ ! -f "app2.py" ]]; then
    echo "❌ Error: app2.py not found in current directory"
    echo "Please run this script from /home/ubuntu/ltireports"
    exit 1
fi

echo "📂 Working from: $(pwd)"
echo ""

echo "🛑 Step 1: Stopping Application"
echo "==============================="
systemctl stop ltireporter.service
echo "✅ Application stopped"

echo ""
echo "📋 Step 2: Backing Up Current Version"
echo "===================================="
BACKUP_DIR="/home/ltireporter/backup_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"
cp -r /home/ltireporter/ltireporter/* "$BACKUP_DIR/" 2>/dev/null || echo "No existing files to backup"
echo "✅ Backup created at: $BACKUP_DIR"

echo ""
echo "📥 Step 3: Copying New Files"
echo "==========================="
cp app2.py /home/ltireporter/ltireporter/

# Copy other files if they exist
for file in requirements.txt config.py *.py; do
    if [[ -f "$file" && "$file" != "app2.py" ]]; then
        cp "$file" /home/ltireporter/ltireporter/
        echo "📄 Copied: $file"
    fi
done

# Set ownership
chown -R ltireporter:ltireporter /home/ltireporter/ltireporter
echo "✅ Files copied and ownership set"

echo ""
echo "📦 Step 4: Updating Dependencies"
echo "==============================="
sudo -u ltireporter bash << 'EOF'
cd /home/ltireporter/ltireporter
source venv/bin/activate
pip install --upgrade pip
pip install streamlit pandas boto3 reportlab altair python-dateutil pytz
EOF
echo "✅ Dependencies updated"

echo ""
echo "🚀 Step 5: Starting Application"
echo "==============================="
systemctl start ltireporter.service
sleep 3

echo ""
echo "📊 Step 6: Checking Status"
echo "========================="
if systemctl is-active --quiet ltireporter.service; then
    echo "✅ Application is running successfully"
    echo ""
    echo "🌐 Your updated LTI Reporter is available at:"
    echo "   https://ltireports.learnlytica.us"
else
    echo "❌ Application failed to start"
    echo ""
    echo "🔍 Check logs with:"
    echo "   sudo journalctl -u ltireporter.service -f"
    echo ""
    echo "🔄 To restore from backup:"
    echo "   sudo systemctl stop ltireporter.service"
    echo "   sudo cp -r $BACKUP_DIR/* /home/ltireporter/ltireporter/"
    echo "   sudo chown -R ltireporter:ltireporter /home/ltireporter/ltireporter"
    echo "   sudo systemctl start ltireporter.service"
fi

echo ""
echo "📋 Management Commands:"
echo "   View logs: sudo journalctl -u ltireporter.service -f"
echo "   Restart:   sudo systemctl restart ltireporter.service"
echo "   Status:    sudo systemctl status ltireporter.service"