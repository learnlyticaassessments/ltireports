#!/bin/bash

# Nginx and SSL Configuration Script
# Run this after uploading your application code

echo "🔧 Configuring Nginx and SSL..."

# Copy nginx configuration
sudo cp nginx-ltireports.conf /etc/nginx/sites-available/ltireports.learnlytica.us

# Enable the site
sudo ln -sf /etc/nginx/sites-available/ltireports.learnlytica.us /etc/nginx/sites-enabled/

# Remove default nginx site
sudo rm -f /etc/nginx/sites-enabled/default

# Test nginx configuration
sudo nginx -t

if [ $? -eq 0 ]; then
    echo "✅ Nginx configuration is valid"
    
    # Reload nginx
    sudo systemctl reload nginx
    sudo systemctl enable nginx
    
    echo "🔒 Setting up SSL certificate..."
    
    # Get SSL certificate from Let's Encrypt
    sudo certbot --nginx -d ltireports.learnlytica.us --non-interactive --agree-tos --email admin@learnlytica.us
    
    if [ $? -eq 0 ]; then
        echo "✅ SSL certificate installed successfully!"
        
        # Set up auto-renewal
        sudo systemctl enable certbot.timer
        
        echo "🔄 Setting up automatic SSL renewal..."
        
    else
        echo "❌ SSL certificate installation failed. Please check DNS settings."
    fi
    
else
    echo "❌ Nginx configuration test failed. Please check the configuration."
fi

echo "📋 Setup complete! Next step: Set up the Streamlit service."