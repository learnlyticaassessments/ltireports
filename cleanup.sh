#!/bin/bash

# Cleanup Script for LTI Reporter
# This script removes all components of the LTI Reporter installation
# Usage: sudo ./cleanup.sh

echo "🧹 LTI Reporter Cleanup Script"
echo "=============================="
echo ""
echo "⚠️  WARNING: This will completely remove the LTI Reporter installation!"
echo "This includes:"
echo "   - Stopping and removing the systemd service"
echo "   - Removing the ltireporter user and home directory"
echo "   - Removing Nginx configuration"
echo "   - Removing SSL certificates"
echo "   - Removing firewall rules"
echo ""

read -p "Are you sure you want to proceed? (yes/no): " CONFIRM

if [[ $CONFIRM != "yes" ]]; then
    echo "❌ Cleanup cancelled"
    exit 0
fi

echo ""
echo "🛑 Step 1: Stopping Services"
echo "============================"

# Stop and disable the service
systemctl stop ltireporter.service 2>/dev/null || echo "Service already stopped"
systemctl disable ltireporter.service 2>/dev/null || echo "Service not enabled"

# Remove systemd service file
rm -f /etc/systemd/system/ltireporter.service
systemctl daemon-reload

echo "✅ LTI Reporter service stopped and removed"

echo ""
echo "🗑️  Step 2: Removing User and Files"
echo "=================================="

# Remove ltireporter user and home directory
if id "ltireporter" &>/dev/null; then
    userdel -r ltireporter 2>/dev/null || echo "Could not remove user home directory"
    echo "✅ ltireporter user removed"
else
    echo "✅ ltireporter user already removed"
fi

echo ""
echo "🌐 Step 3: Removing Nginx Configuration"
echo "======================================"

# Remove Nginx site configuration
rm -f /etc/nginx/sites-available/ltireports
rm -f /etc/nginx/sites-enabled/ltireports

# Restore default Nginx site if it exists
if [[ -f /etc/nginx/sites-available/default ]]; then
    ln -sf /etc/nginx/sites-available/default /etc/nginx/sites-enabled/default
fi

# Test and reload Nginx
nginx -t && systemctl reload nginx
echo "✅ Nginx configuration removed"

echo ""
echo "🔒 Step 4: Removing SSL Certificates"
echo "==================================="

# Remove SSL certificates
certbot delete --cert-name ltireports.learnlytica.us --non-interactive 2>/dev/null || echo "No SSL certificate found"
echo "✅ SSL certificates removed"

echo ""
echo "🔥 Step 5: Firewall Rules"
echo "========================"

echo "Current UFW status:"
ufw status numbered

echo ""
read -p "Do you want to reset UFW firewall rules? (yes/no): " RESET_UFW

if [[ $RESET_UFW == "yes" ]]; then
    ufw --force reset
    echo "✅ Firewall rules reset"
else
    echo "ℹ️  Firewall rules left unchanged"
    echo "   You may want to manually remove rules for ports 80 and 443"
fi

echo ""
echo "🧹 Step 6: Optional Package Cleanup"
echo "==================================="

echo "The following packages were installed for LTI Reporter:"
echo "   - nginx"
echo "   - certbot"
echo "   - python3-certbot-nginx"
echo "   - software-properties-common"

read -p "Do you want to remove these packages? (yes/no): " REMOVE_PACKAGES

if [[ $REMOVE_PACKAGES == "yes" ]]; then
    apt remove --purge -y nginx certbot python3-certbot-nginx
    apt autoremove -y
    echo "✅ Packages removed"
else
    echo "ℹ️  Packages left installed"
fi

echo ""
echo "🎉 Cleanup Complete!"
echo "==================="
echo ""
echo "✅ LTI Reporter has been completely removed from this system."
echo ""
echo "📋 What was removed:"
echo "   - systemd service (ltireporter.service)"
echo "   - User account (ltireporter)"
echo "   - Application files (/home/ltireporter/)"
echo "   - Nginx configuration"
echo "   - SSL certificates"
if [[ $RESET_UFW == "yes" ]]; then
    echo "   - Firewall rules"
fi
if [[ $REMOVE_PACKAGES == "yes" ]]; then
    echo "   - Related packages (nginx, certbot, etc.)"
fi
echo ""
echo "ℹ️  Your source files in /home/ubuntu/ltireports remain untouched."