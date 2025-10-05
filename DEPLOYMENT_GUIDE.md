# LTI Reporter Deployment Guide

## 📋 Prerequisites

1. **Ubuntu Instance**: Make sure you have an Ubuntu 20.04+ instance running
2. **Domain Setup**: Ensure `ltireports.learnlytica.us` points to your server's IP address
3. **SSH Access**: You need root or sudo access to the server
4. **Ports Open**: Ensure ports 80 and 443 are open in your firewall/security groups

## 🚀 Deployment Steps

### Step 1: Files Already on Server

Since your files are already in `/home/ubuntu/ltireports`, we'll work directly from there:

```bash
# Files are located at:
/home/ubuntu/ltireports/
```

### Step 2: Connect to Server and Run Deployment

```bash
# SSH into your server
ssh ubuntu@your-server-ip

# Move to your project directory
cd /home/ubuntu/ltireports

# Make deployment script executable and run it
chmod +x deploy-from-source.sh
sudo ./deploy-from-source.sh
```

### Step 3: DNS Configuration

Ensure your DNS records are set up:
- **A Record**: `ltireports.learnlytica.us` → Your server's IP address
- **AAAA Record** (if IPv6): `ltireports.learnlytica.us` → Your server's IPv6 address

### Step 4: Verify Deployment

1. **Check Service Status**:
   ```bash
   sudo systemctl status ltireporter.service
   ```

2. **Check Nginx Status**:
   ```bash
   sudo systemctl status nginx
   ```

3. **View Application Logs**:
   ```bash
   sudo journalctl -u ltireporter.service -f
   ```

4. **Test the Application**:
   Open your browser and go to: `https://ltireports.learnlytica.us`

## 🔧 Post-Deployment Management

### Application Management

- **Restart App**: `sudo systemctl restart ltireporter.service`
- **Stop App**: `sudo systemctl stop ltireporter.service`
- **Start App**: `sudo systemctl start ltireporter.service`
- **View Logs**: `sudo journalctl -u ltireporter.service -f`

### Update Application Code

Use the provided update script for safe updates:

```bash
# From /home/ubuntu/ltireports directory
cd /home/ubuntu/ltireports

# Make any changes to app2.py or other files
# Then run the update script
sudo ./update-app.sh
```

### Complete Cleanup (if needed)

To completely remove the LTI Reporter installation:

```bash
# From /home/ubuntu/ltireports directory
cd /home/ubuntu/ltireports
sudo ./cleanup.sh
```

### SSL Certificate Renewal

SSL certificates will auto-renew, but you can manually renew:
```bash
sudo certbot renew --dry-run  # Test renewal
sudo certbot renew           # Actually renew
```

### Nginx Configuration

- **Test Config**: `sudo nginx -t`
- **Reload Nginx**: `sudo systemctl reload nginx`
- **Restart Nginx**: `sudo systemctl restart nginx`

## 🔍 Troubleshooting

### Common Issues

1. **Service Won't Start**:
   ```bash
   sudo journalctl -u ltireporter.service --no-pager -l
   ```

2. **SSL Certificate Issues**:
   ```bash
   sudo certbot certificates
   sudo certbot renew --force-renewal
   ```

3. **Permission Issues**:
   ```bash
   sudo chown -R ltireporter:ltireporter /home/ltireporter/ltireporter
   ```

4. **Port Already in Use**:
   ```bash
   sudo lsof -i :8501
   sudo kill -9 <PID>
   ```

### Log Locations

- **Application Logs**: `sudo journalctl -u ltireporter.service`
- **Nginx Logs**: `/var/log/nginx/error.log` and `/var/log/nginx/access.log`
- **SSL Logs**: `/var/log/letsencrypt/letsencrypt.log`

## 🔒 Security Notes

- The application runs as a non-privileged user (`ltireporter`)
- SSL/TLS encryption is enforced
- Security headers are configured in Nginx
- The application is only accessible through the reverse proxy

## 📊 Monitoring

You can set up monitoring by checking:
- Service status: `systemctl is-active ltireporter.service`
- HTTP response: `curl -I https://ltireports.learnlytica.us`
- Logs for errors: `journalctl -u ltireporter.service --since "1 hour ago"`

## 🎯 Performance Optimization

For better performance, consider:
1. **Enable Gzip** in Nginx for static assets
2. **Set up caching** for API responses
3. **Monitor resource usage** with `htop` or similar tools
4. **Scale horizontally** by adding more instances behind a load balancer

---

Your LTI Reporter is now deployed and ready to use at:
**🌐 https://ltireports.learnlytica.us**