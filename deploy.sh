#!/bin/bash

# LTI Reporter Deployment Script for Ubuntu
# Run this script on your Ubuntu instance

echo "🚀 Starting LTI Reporter deployment..."

# Update system
sudo apt update && sudo apt upgrade -y

# Install Python 3.11+ and pip
sudo apt install python3 python3-pip python3-venv -y

# Install Nginx (web server/reverse proxy)
sudo apt install nginx -y

# Install Certbot for SSL certificates
sudo apt install certbot python3-certbot-nginx -y

# Install Git
sudo apt install git -y

# Create application user
sudo useradd -m -s /bin/bash ltireporter
sudo usermod -aG sudo ltireporter

echo "✅ System packages installed successfully!"

# Switch to application user directory
sudo -u ltireporter bash << 'EOF'
cd /home/ltireporter

# Clone your application (you'll need to upload your code first)
echo "📦 Setting up application directory..."
mkdir -p ltireporter
cd ltireporter

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
pip install --upgrade pip
pip install streamlit pandas boto3 reportlab altair

echo "✅ Python environment setup complete!"
EOF

echo "🎉 Basic setup complete! Next steps:"
echo "1. Upload your application code to /home/ltireporter/ltireporter/"
echo "2. Run the nginx configuration script"
echo "3. Set up SSL certificates"