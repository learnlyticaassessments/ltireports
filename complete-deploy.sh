#!/bin/bash

# Complete Deployment Script
# Run this on your Ubuntu instance after uploading all files

echo "🚀 Complete LTI Reporter Deployment"
echo "=================================="

# Make scripts executable
chmod +x deploy.sh
chmod +x setup-nginx-ssl.sh
chmod +x setup-service.sh

echo "📋 Deployment Steps:"
echo "1. Running initial system setup..."
./deploy.sh

echo ""
echo "2. Please upload your application files to /home/ltireporter/ltireporter/"
echo "   Required files:"
echo "   - app2.py"
echo "   - requirements.txt (if you have one)"
echo "   - Any other Python files your app needs"
echo ""

read -p "Press Enter after uploading your application files..."

echo "3. Setting up Streamlit configuration..."
sudo -u ltireporter mkdir -p /home/ltireporter/ltireporter/.streamlit
sudo -u ltireporter cp streamlit-config.toml /home/ltireporter/ltireporter/.streamlit/config.toml

echo "4. Installing Python dependencies..."
sudo -u ltireporter bash << 'EOF'
cd /home/ltireporter/ltireporter
source venv/bin/activate
pip install streamlit pandas boto3 reportlab altair python-dateutil pytz
EOF

echo "5. Setting up Nginx and SSL..."
./setup-nginx-ssl.sh

echo ""
echo "6. Setting up Streamlit service..."
./setup-service.sh

echo ""
echo "🎉 Deployment Complete!"
echo "======================"
echo "Your LTI Reporter should now be available at:"
echo "🌐 https://ltireports.learnlytica.us"
echo ""
echo "🔧 Useful commands:"
echo "  Check service status: sudo systemctl status ltireporter.service"
echo "  View logs:           sudo journalctl -u ltireporter.service -f"
echo "  Restart app:         sudo systemctl restart ltireporter.service"
echo "  Update code:         Stop service, update files, restart service"