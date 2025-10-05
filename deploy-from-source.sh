#!/bin/bash

# Complete Deployment Script for LTI Reporter
# Run this from /home/ubuntu/ltireports directory
# Usage: sudo ./deploy-from-source.sh

echo "🚀 LTI Reporter Deployment from Source"
echo "======================================"
echo "Working from: $(pwd)"

# Check if we're in the right directory
if [[ ! -f "app2.py" ]]; then
    echo "❌ Error: app2.py not found in current directory"
    echo "Please run this script from /home/ubuntu/ltireports"
    exit 1
fi

# Make other scripts executable
chmod +x deploy.sh 2>/dev/null || echo "deploy.sh not found, will create inline"
chmod +x setup-nginx-ssl.sh 2>/dev/null || echo "setup-nginx-ssl.sh not found, will create inline"
chmod +x setup-service.sh 2>/dev/null || echo "setup-service.sh not found, will create inline"
chmod +x setup-aws-env.sh 2>/dev/null || echo "setup-aws-env.sh not found, will create inline"

echo ""
echo "📋 Step 1: System Setup and User Creation"
echo "=========================================="

# Update system
apt update && apt upgrade -y

# Install required packages
apt install -y python3 python3-pip python3-venv nginx software-properties-common

# Install Certbot
add-apt-repository universe -y
add-apt-repository ppa:certbot/certbot -y
apt update
apt install -y certbot python3-certbot-nginx

# Create ltireporter user if it doesn't exist
if ! id "ltireporter" &>/dev/null; then
    useradd -m -s /bin/bash ltireporter
    echo "✅ Created ltireporter user"
else
    echo "✅ ltireporter user already exists"
fi

# Create application directory
mkdir -p /home/ltireporter/ltireporter
chown ltireporter:ltireporter /home/ltireporter/ltireporter

echo ""
echo "📋 Step 2: Copy Application Files"
echo "================================="

# Copy application files
cp app2.py /home/ltireporter/ltireporter/
cp requirements.txt /home/ltireporter/ltireporter/ 2>/dev/null || echo "requirements.txt not found, will install packages manually"

# Set ownership
chown -R ltireporter:ltireporter /home/ltireporter/ltireporter

echo ""
echo "📋 Step 3: Python Environment Setup"
echo "==================================="

# Setup Python environment as ltireporter user
sudo -u ltireporter bash << 'EOF'
cd /home/ltireporter/ltireporter
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install streamlit pandas boto3 reportlab altair python-dateutil pytz
EOF

echo ""
echo "📋 Step 4: Streamlit Configuration"
echo "=================================="

# Create Streamlit config
sudo -u ltireporter mkdir -p /home/ltireporter/ltireporter/.streamlit
sudo -u ltireporter tee /home/ltireporter/ltireporter/.streamlit/config.toml > /dev/null << 'EOF'
[server]
port = 8555
address = "127.0.0.1"
headless = true
enableCORS = false
enableXsrfProtection = false

[browser]
gatherUsageStats = false

[theme]
primaryColor = "#6C2BD9"
backgroundColor = "#FFFFFF"
secondaryBackgroundColor = "#F0F2F6"
textColor = "#262730"
EOF

echo ""
echo "📋 Step 5: AWS Credentials Setup"
echo "================================"

echo "🔑 Please enter your AWS credentials:"
read -p "AWS Access Key ID: " AWS_ACCESS_KEY_ID
read -s -p "AWS Secret Access Key: " AWS_SECRET_ACCESS_KEY
echo ""
read -p "AWS Region [ap-south-1]: " AWS_REGION
AWS_REGION=${AWS_REGION:-ap-south-1}

# Create AWS environment file
tee /home/ltireporter/.aws_env > /dev/null << EOF
AWS_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY
AWS_DEFAULT_REGION=$AWS_REGION
EOF

chown ltireporter:ltireporter /home/ltireporter/.aws_env
chmod 600 /home/ltireporter/.aws_env

echo "✅ AWS credentials configured"

echo ""
echo "📋 Step 6: Nginx Configuration"
echo "=============================="

# Create Nginx config
tee /etc/nginx/sites-available/ltireports > /dev/null << 'EOF'
server {
    listen 80;
    server_name ltireports.learnlytica.us;

    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Referrer-Policy "strict-origin-when-cross-origin";

    location / {
        proxy_pass http://127.0.0.1:8555;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
        proxy_read_timeout 86400;
    }
}
EOF

# Enable the site
ln -sf /etc/nginx/sites-available/ltireports /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Test nginx config
nginx -t
if [ $? -eq 0 ]; then
    systemctl reload nginx
    echo "✅ Nginx configured successfully"
else
    echo "❌ Nginx configuration error"
    exit 1
fi

echo ""
echo "📋 Step 7: SSL Certificate"
echo "=========================="

echo "Setting up SSL certificate for ltireports.learnlytica.us..."
certbot --nginx -d ltireports.learnlytica.us --non-interactive --agree-tos --email admin@learnlytica.us

echo ""
echo "📋 Step 8: Systemd Service"
echo "=========================="

# Create systemd service
tee /etc/systemd/system/ltireporter.service > /dev/null << 'EOF'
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

# Enable and start the service
systemctl daemon-reload
systemctl enable ltireporter.service
systemctl start ltireporter.service

echo ""
echo "📋 Step 9: Firewall Configuration"
echo "================================="

# Configure UFW firewall
ufw --force enable
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp

echo ""
echo "🎉 Deployment Complete!"
echo "======================"
echo ""
echo "📊 Service Status:"
systemctl is-active ltireporter.service && echo "✅ LTI Reporter: Running" || echo "❌ LTI Reporter: Not Running"
systemctl is-active nginx && echo "✅ Nginx: Running" || echo "❌ Nginx: Not Running"

echo ""
echo "🌐 Your LTI Reporter is now available at:"
echo "   https://ltireports.learnlytica.us"
echo ""
echo "📋 Management Commands:"
echo "   View logs: sudo journalctl -u ltireporter.service -f"
echo "   Restart:   sudo systemctl restart ltireporter.service"
echo "   Status:    sudo systemctl status ltireporter.service"
echo ""
echo "🔧 If there are any issues, check the logs and ensure:"
echo "   1. DNS is pointing to this server"
echo "   2. Ports 80 and 443 are open"
echo "   3. AWS credentials are correct"