# 📊 LTI Reporter - Student Performance Analytics Dashboard

A comprehensive Streamlit-based analytics dashboard for analyzing student programming assignment performance from AWS S3 test reports.

## 🌟 Features

### 📈 **Performance Analytics**
- **Real-time Dashboard** - Auto-loads current date data with progress indicators
- **Interactive Trends** - Performance trends, difficulty analysis, and student progress tracking
- **Actionable Insights** - Color-coded student performance with specific recommendations
- **Question Analysis** - Deep dive into question difficulty and student performance patterns

### 📁 **Data Integration**
- **AWS S3 Integration** - Automatically fetches test reports and solution files
- **Multiple Bucket Support** - Handle different S3 bucket structures
- **Real-time Processing** - Progress bars and status updates during data loading
- **Persistent Data** - Session state management for seamless tab switching

### 🔍 **Student Analysis**
- **Individual Deep Dive** - Detailed student performance analysis with recommendations
- **Solution Code Review** - Display and analyze student Python solution files
- **Test Case Correlation** - Match solution code with pass/fail test results
- **Performance Classification** - Automatic student categorization (Proficient/Developing/Struggling)

### 📊 **Visual Insights**
- **Interactive Charts** - Bar charts, line charts, and performance distributions
- **Color-coded Indicators** - Instant visual understanding of performance levels
- **Trend Analysis** - Performance over time with improvement tracking
- **Export Capabilities** - Download reports and data as CSV/PDF

## 🚀 Quick Start

### Local Development

1. **Clone the repository**:
   ```bash
   git clone https://github.com/yourusername/ltireporter.git
   cd ltireporter
   ```

2. **Set up virtual environment**:
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure AWS credentials** (choose one):
   ```bash
   # Option 1: Environment variables
   export AWS_ACCESS_KEY_ID=your_access_key
   export AWS_SECRET_ACCESS_KEY=your_secret_key
   export AWS_REGION=your_region
   
   # Option 2: AWS CLI
   aws configure
   
   # Option 3: Use existing AWS profile/role
   ```

5. **Run the application**:
   ```bash
   streamlit run app2.py
   ```

6. **Access the dashboard**:
   Open your browser to `http://localhost:8501`

## 🛠 Production Deployment

### Ubuntu Server Deployment

For production deployment on Ubuntu with SSL and domain setup:

1. **Upload deployment files** to your server
2. **Make scripts executable**:
   ```bash
   chmod +x *.sh
   ```
3. **Run complete deployment**:
   ```bash
   sudo ./complete-deploy.sh
   ```

This will set up:
- ✅ Nginx reverse proxy with SSL
- ✅ Systemd service for auto-restart
- ✅ Let's Encrypt SSL certificates
- ✅ Production-ready configuration

**Deployment Documentation**: See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for detailed instructions.

## 📋 Configuration

### S3 Bucket Structure

The application expects S3 buckets with the following structure:

**Bucket Type 1** (with 'submissions/' prefix):
```
bucket-name/
├── submissions/
│   └── StudentName_YYYYMMDDTHHMMSS/
│       └── question/
│           ├── test_report.log
│           └── solution.py
```

**Bucket Type 2** (without 'submissions/' prefix):
```
bucket-name/
└── StudentName_YYYYMMDDTHHMMSS/
    └── question/
        ├── test_report.log
        └── solution.py
```

### Application Settings

Configure the application through the sidebar:
- **AWS Settings** - Credentials and region configuration
- **S3 Buckets** - Primary and secondary bucket names
- **Date Range** - Analysis time period (defaults to current date)
- **Filters** - Student name and question filters
- **Options** - Latest attempt filtering and ordering

## 📊 Dashboard Tabs

### 📄 **Attempts Tab**
- Overview of all student attempts
- Summary metrics (students, questions, pass/fail totals)
- Downloadable CSV export
- Case-level outcomes data

### 🧠 **Insights Tab**
- Student performance summary with color-coded indicators
- Individual student analysis with personalized recommendations
- Overall class performance metrics

### 📈 **Trends Tab**
- Performance distribution analytics
- Question difficulty analysis with priority ranking
- Time-based performance trends
- Actionable intervention recommendations

### 🔍 **Student Deep Dive**
- Individual student timeline analysis
- Performance trends and improvement tracking
- Question-specific performance breakdown
- Personalized coaching recommendations

### ❓ **Question Analysis**
- Question difficulty assessment
- Student performance distribution per question
- Top performers vs struggling students identification
- Intervention recommendations for educators

### 💻 **Solutions Analysis**
- Automatic solution.py file fetching from S3
- Code display with syntax highlighting
- Performance correlation with test results
- Filtering by pass/fail status
- Code download functionality

## 🔒 Security Features

- **AWS Credential Management** - Multiple authentication methods
- **SSL/HTTPS Enforcement** - Production deployment with Let's Encrypt
- **Input Validation** - Secure handling of user inputs
- **Session Management** - Secure session state handling
- **File Type Validation** - Safe handling of uploaded/downloaded files

## 🛠 Technical Stack

- **Frontend**: Streamlit (Python web framework)
- **Data Processing**: Pandas, NumPy
- **Cloud Integration**: Boto3 (AWS SDK)
- **Visualization**: Altair, Streamlit charts
- **PDF Generation**: ReportLab
- **Web Server**: Nginx (production)
- **SSL**: Let's Encrypt/Certbot
- **Process Management**: Systemd

## 📈 Performance Features

- **Session State Management** - Data persists across tab switches
- **Progress Indicators** - Real-time loading feedback
- **Caching** - Optimized data loading and processing
- **Auto-refresh** - Smart data reloading on parameter changes
- **Efficient S3 Queries** - Optimized bucket scanning and file retrieval

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Built with [Streamlit](https://streamlit.io/) for the web interface
- AWS S3 integration powered by [Boto3](https://boto3.amazonaws.com/)
- Deployment automation with standard Linux tools (Nginx, Systemd, Certbot)

## 📞 Support

For support and questions:
- 📧 Email: support@learnlytica.us
- 🌐 Website: https://learnlytica.us
- 📋 Issues: [GitHub Issues](https://github.com/yourusername/ltireporter/issues)

---

**📊 Transform your student performance analysis with actionable insights and professional visualizations!**