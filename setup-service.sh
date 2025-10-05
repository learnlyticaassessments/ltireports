#!/bin/bash

# Streamlit Service Setup Script
# Run this after setting up Nginx and SSL

echo "🚀 Setting up Streamlit as a system service..."

# Copy service file
sudo cp ltireporter.service /etc/systemd/system/

# Reload systemd
sudo systemctl daemon-reload

# Enable and start the service
sudo systemctl enable ltireporter.service
sudo systemctl start ltireporter.service

# Check service status
if sudo systemctl is-active --quiet ltireporter.service; then
    echo "✅ LTI Reporter service is running successfully!"
    echo "🌐 Your application should now be available at: https://ltireports.learnlytica.us"
    
    # Show service status
    sudo systemctl status ltireporter.service --no-pager -l
    
    echo ""
    echo "📊 Service management commands:"
    echo "  Start service:   sudo systemctl start ltireporter.service"
    echo "  Stop service:    sudo systemctl stop ltireporter.service"
    echo "  Restart service: sudo systemctl restart ltireporter.service"
    echo "  View logs:       sudo journalctl -u ltireporter.service -f"
    
else
    echo "❌ Service failed to start. Checking logs..."
    sudo journalctl -u ltireporter.service --no-pager -l
fi