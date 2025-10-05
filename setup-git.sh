#!/bin/bash

# Git Setup and GitHub Push Script for LTI Reporter
# This script will configure Git and push your project to GitHub

echo "🔧 Setting up Git configuration for LTI Reporter project..."

# Prompt for Git user information
read -p "Enter your Git username: " git_username
read -p "Enter your Git email: " git_email

# Configure Git globally
git config --global user.name "$git_username"
git config --global user.email "$git_email"

echo "✅ Git configured with:"
echo "  Name: $git_username"
echo "  Email: $git_email"

# Initialize Git repository if not already initialized
if [ ! -d ".git" ]; then
    echo "📦 Initializing Git repository..."
    git init
    echo "✅ Git repository initialized"
else
    echo "📦 Git repository already exists"
fi

# Create .gitignore file
echo "📝 Creating .gitignore file..."
cat > .gitignore << 'EOF'
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
share/python-wheels/
*.egg-info/
.installed.cfg
*.egg
MANIFEST

# Virtual Environment
venv/
env/
ENV/
env.bak/
venv.bak/

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# OS
.DS_Store
.DS_Store?
._*
.Spotlight-V100
.Trashes
ehthumbs.db
Thumbs.db

# Logs
*.log
logs/

# Environment variables
.env
.env.local
.env.development.local
.env.test.local
.env.production.local

# Temporary files
*.tmp
*.temp

# AWS credentials (important for security)
aws-credentials/
.aws/
credentials.json

# SSL certificates
*.pem
*.key
*.crt

# Database files
*.db
*.sqlite
*.sqlite3
EOF

echo "✅ .gitignore created"

# Add all files to git
echo "📦 Adding files to Git..."
git add .

# Create initial commit
echo "💾 Creating initial commit..."
git commit -m "Initial commit: LTI Reporter application with deployment scripts

Features:
- Student performance analytics dashboard
- AWS S3 integration for test reports
- Interactive insights and trends visualization
- Solution code analysis
- Production deployment configuration
- Nginx reverse proxy setup
- SSL/HTTPS configuration
- Systemd service configuration"

echo "✅ Initial commit created"

# Prompt for GitHub repository URL
echo ""
echo "📋 Next steps:"
echo "1. Create a new repository on GitHub (https://github.com/new)"
echo "2. Copy the repository URL (e.g., https://github.com/username/ltireporter.git)"
echo ""

read -p "Enter your GitHub repository URL: " github_url

# Add remote origin
echo "🔗 Adding GitHub remote..."
git remote add origin "$github_url"

echo "🚀 Pushing to GitHub..."
git branch -M main
git push -u origin main

if [ $? -eq 0 ]; then
    echo ""
    echo "🎉 Successfully pushed to GitHub!"
    echo "📍 Your repository: $github_url"
    echo ""
    echo "📋 Repository structure:"
    echo "├── app2.py                 # Main Streamlit application"
    echo "├── requirements.txt        # Python dependencies"
    echo "├── deploy.sh              # System setup script"
    echo "├── complete-deploy.sh     # Complete deployment script"
    echo "├── setup-nginx-ssl.sh     # Nginx and SSL setup"
    echo "├── setup-service.sh       # Systemd service setup"
    echo "├── nginx-ltireports.conf  # Nginx configuration"
    echo "├── ltireporter.service    # Systemd service file"
    echo "├── streamlit-config.toml  # Streamlit configuration"
    echo "├── DEPLOYMENT_GUIDE.md    # Deployment documentation"
    echo "└── README.md              # Project documentation"
    echo ""
    echo "🔧 Useful Git commands:"
    echo "  git status              # Check repository status"
    echo "  git add .               # Stage all changes"
    echo "  git commit -m 'message' # Commit changes"
    echo "  git push                # Push to GitHub"
    echo "  git pull                # Pull latest changes"
else
    echo "❌ Failed to push to GitHub. Please check:"
    echo "1. Repository URL is correct"
    echo "2. You have push access to the repository"
    echo "3. Your GitHub credentials are set up (token/SSH key)"
fi