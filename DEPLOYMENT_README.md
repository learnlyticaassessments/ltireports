# LTI Reporter - Deployment Scripts Summary

## 📁 Available Scripts

### 🚀 `deploy-from-source.sh` - Complete Deployment
**Purpose**: Full deployment from `/home/ubuntu/ltireports` to production  
**Usage**: `sudo ./deploy-from-source.sh`

**What it does**:
- ✅ System updates and package installation
- ✅ Creates `ltireporter` user and directories  
- ✅ Sets up Python virtual environment
- ✅ Installs all dependencies
- ✅ Configures Streamlit settings
- ✅ Prompts for and configures AWS credentials
- ✅ Sets up Nginx reverse proxy
- ✅ Obtains SSL certificate via Let's Encrypt
- ✅ Creates and starts systemd service
- ✅ Configures firewall rules

### 🔄 `update-app.sh` - Application Updates
**Purpose**: Safe application code updates without full redeployment  
**Usage**: `sudo ./update-app.sh`

**What it does**:
- ✅ Stops the application safely
- ✅ Creates automatic backup of current version
- ✅ Copies new application files
- ✅ Updates Python dependencies
- ✅ Restarts the application
- ✅ Provides rollback instructions if needed

### 🧹 `cleanup.sh` - Complete Removal
**Purpose**: Completely removes LTI Reporter installation  
**Usage**: `sudo ./cleanup.sh`

**What it does**:
- ✅ Stops and removes systemd service
- ✅ Removes `ltireporter` user and home directory
- ✅ Removes Nginx configuration
- ✅ Removes SSL certificates
- ✅ Optional firewall rules reset
- ✅ Optional package removal
- ✅ Preserves source files in `/home/ubuntu/ltireports`

## 🏃‍♂️ Quick Start Guide

### First Time Deployment
```bash
# SSH to your Ubuntu server
ssh ubuntu@your-server-ip

# Navigate to your source directory
cd /home/ubuntu/ltireports

# Run the deployment script
sudo ./deploy-from-source.sh
```

### Updating Your Application
```bash
# Make changes to app2.py or other files
# Then update safely:
cd /home/ubuntu/ltireports
sudo ./update-app.sh
```

### If Something Goes Wrong
```bash
# View application logs
sudo journalctl -u ltireporter.service -f

# Restart the service
sudo systemctl restart ltireporter.service

# Complete cleanup (if needed)
sudo ./cleanup.sh
```

## 📋 AWS Credentials Configuration

The deployment script will prompt you for:
- **AWS Access Key ID**: Your AWS access key
- **AWS Secret Access Key**: Your AWS secret key  
- **AWS Region**: Default is `ap-south-1`

These are securely stored in `/home/ltireporter/.aws_env` with proper permissions.

## 🌐 Final Result

After successful deployment, your LTI Reporter will be available at:
**https://ltireports.learnlytica.us**

## 🔧 Prerequisites Checklist

Before running the deployment:
- [ ] Ubuntu 20.04+ server with sudo access
- [ ] Domain `ltireports.learnlytica.us` pointing to server IP
- [ ] Ports 80 and 443 open in firewall/security groups
- [ ] Your application files in `/home/ubuntu/ltireports`
- [ ] Valid AWS credentials with S3 access

## 📞 Support

If you encounter issues:
1. Check the logs: `sudo journalctl -u ltireporter.service -f`
2. Verify DNS resolution: `nslookup ltireports.learnlytica.us`
3. Test Nginx: `sudo nginx -t`
4. Check service status: `sudo systemctl status ltireporter.service`