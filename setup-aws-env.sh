#!/bin/bash

# AWS Environment Variables Setup Script
# Run this on your Ubuntu server to configure AWS credentials

echo "🔑 Setting up AWS credentials for LTI Reporter"
echo "=============================================="

# Prompt for AWS credentials
read -p "Enter your AWS Access Key ID: " AWS_ACCESS_KEY_ID
read -s -p "Enter your AWS Secret Access Key: " AWS_SECRET_ACCESS_KEY
echo ""
read -p "Enter your AWS Region [ap-south-1]: " AWS_REGION
AWS_REGION=${AWS_REGION:-ap-south-1}

# Create environment file for the ltireporter user
sudo tee /home/ltireporter/.aws_env > /dev/null << EOF
AWS_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY
AWS_DEFAULT_REGION=$AWS_REGION
EOF

# Set proper ownership
sudo chown ltireporter:ltireporter /home/ltireporter/.aws_env
sudo chmod 600 /home/ltireporter/.aws_env

echo "✅ AWS credentials configured!"
echo "📝 Updating systemd service to use environment file..."

# Update the systemd service file to include the environment file
sudo tee /etc/systemd/system/ltireporter.service > /dev/null << 'EOF'
[Unit]
Description=LTI Reporter Streamlit Application
After=network.target

[Service]
Type=simple
User=ltireporter
Group=ltireporter
WorkingDirectory=/home/ltireporter/ltireporter
Environment=PATH=/home/ltireporter/ltireporter/venv/bin
EnvironmentFile=/home/ltireporter/.aws_env
ExecStart=/home/ltireporter/ltireporter/venv/bin/streamlit run app2.py --server.port=8555 --server.address=127.0.0.1 --server.headless=true --browser.gatherUsageStats=false
Restart=always
RestartSec=3

# Security settings
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/home/ltireporter/ltireporter

[Install]
WantedBy=multi-user.target
EOF

# Reload systemd and restart service
sudo systemctl daemon-reload
sudo systemctl restart ltireporter.service

echo "🎉 AWS credentials setup complete!"
echo "Your LTI Reporter service has been restarted with the new AWS credentials."
echo ""
echo "To verify the setup:"
echo "sudo systemctl status ltireporter.service"