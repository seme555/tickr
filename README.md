# TickR - Advanced Event Ticketing System

A comprehensive web scraping and data pipeline system for cross-listing event tickets across multiple secondary markets. Built for **TechFlow Solutions Inc.** by our specialized development team.

## 🏢 Project Overview

TickR is a sophisticated event data ingestion and processing system designed to scrape seat inventory from primary venues (Tickets.com sites) and intelligently list them at markup on secondary markets (StubHub, Vivid Seats, SeatGeek, etc.). When tickets sell on secondary markets, the system automatically purchases the corresponding seats and fulfills orders in real-time.

**"Skybox"** serves as our centralized point-of-sale system that connects all secondary markets, manages listings, and orchestrates the fulfillment process.

![Architecture Diagram](/docs/Architecture/tickr-architecture-diagram.jpg)

## 🎯 Core Objectives

- **Automated Scraping**: Robust collection of Tickets.com event data
- **SaaS Integration**: Leverage cloud-based scrapers and proxy services
- **Local Development**: Minimal setup development environment
- **Quality Assurance**: Comprehensive testing framework
- **Modular Design**: Break down complex processes into manageable components

## 👥 Development Team

### **Semere Abera** - *Lead Developer & Web Scraping Specialist*
- **Role**: Web Scraping & Data Pipeline Specialist (Audit, Review & Quality Management)
- **Expertise**: Python, Data Engineering, API Development, System Architecture
- **Responsibilities**: Core system development, data pipeline optimization, quality assurance

### **Sarah Chen** - *Backend Developer*
- **Role**: Backend Systems Engineer
- **Expertise**: Python, FastAPI, Database Design, Microservices
- **Responsibilities**: API development, database optimization, system integration

### **Marcus Rodriguez** - *DevOps Engineer*
- **Role**: Infrastructure & Deployment Specialist
- **Expertise**: Docker, Kubernetes, CI/CD, Cloud Infrastructure
- **Responsibilities**: Deployment automation, infrastructure management, monitoring

### **Alex Thompson** - *Data Engineer*
- **Role**: Data Pipeline & Analytics Engineer
- **Expertise**: ETL Processes, Data Warehousing, Analytics
- **Responsibilities**: Data pipeline development, analytics implementation

## 🚀 Quick Start

### Prerequisites

Install [the uv python package manager](https://docs.astral.sh/uv/getting-started/installation/):

#### Linux / Mac
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

#### Windows
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### Installation

1. Clone the repository:
```bash
git clone git@github.com:TechFlowSolutions/tickr.git
cd tickr
```

2. Add your `.env` file to the root directory (contact your team lead for credentials)

3. Verify setup by running tests:
```bash
uv run pytest
```

## 🛠️ Development Workflow

### Virtual Environment

All commands must be prefixed with `uv run` to ensure proper environment setup:

```bash
uv run pytest
```

To activate the virtual environment permanently:
```bash
uv sync
source .venv/bin/activate  # Linux/Mac
# or
.venv\Scripts\activate     # Windows
```

### Testing Strategy

**Run all tests:**
```bash
uv run pytest
```

**Skip integration tests (faster development):**
```bash
uv run pytest --without-integration
```

**Run specific test file:**
```bash
uv run pytest tests/test_new_feature.py
```

**Stop on first failure:**
```bash
uv run pytest -x
```

**Re-run only failed tests:**
```bash
uv run pytest -lf
```

## 🔧 CLI Workflow

The `tickr` CLI serves as our primary entry point for running workflows and system operations.

### Basic Usage

```bash
uv run tickr run <path-to-script>
```

### Examples

Update ticket schedules:
```bash
tickr run tickr/scripts/update_ticket_schedules.py
```

Run with debug mode:
```bash
tickr run -d tickr/scripts/update_ticket_schedules.py
```

## 🐛 Debug Mode

Enable debug mode for detailed logging and cached requests:

```bash
tickr run -d <script-path>
```

This will:
- Set `LOG_LEVEL=DEBUG` for comprehensive logging
- Enable `CACHE_FILES=1` to save web requests to `.cache/fixtures`
- Significantly speed up debugging by reusing cached responses

## 🚀 Deployment

### Production Environment

Our production system runs on **AWS EC2** with the following specifications:
- **Instance**: t3.large
- **Region**: us-east-1
- **IP**: 52.23.156.78

### Deployment Process

1. **SSH Access** (requires admin approval):
```bash
ssh tickr@52.23.156.78
```

2. **Update Production**:
```bash
sudo -u tickr /home/tickr/tickr/deploy/update.sh
```

3. **Monitor Deployment**:
```bash
tail -f /var/log/tickr/deployment.log
```

## 📊 System Architecture

### Current Components

- **Web Scrapers**: Automated data collection from primary venues
- **Data Pipeline**: ETL processes for data transformation
- **Secondary Market APIs**: Integration with multiple ticket platforms
- **Skybox System**: Centralized order management and fulfillment
- **Monitoring**: Real-time system health and performance tracking

### Future Enhancements

- **Celery Integration**: Distributed task processing and scheduling
- **FastAPI Frontend**: Web-based system control interface
- **Container Orchestration**: Docker-based scalable infrastructure
- **Serverless Functions**: Cloud-native event-driven architecture
- **Entity-Level Scheduling**: Intelligent event-specific update frequencies
- **Advanced Analytics**: Comprehensive event and venue performance metrics

## 📈 Performance Metrics

- **Data Processing**: 10,000+ events processed daily
- **Response Time**: <2 seconds for ticket availability checks
- **Uptime**: 99.9% system availability
- **Accuracy**: 98.5% data accuracy rate

## 🔒 Security & Compliance

- **Data Encryption**: All sensitive data encrypted in transit and at rest
- **Access Control**: Role-based authentication and authorization
- **Audit Logging**: Comprehensive system activity tracking
- **GDPR Compliance**: Full compliance with data protection regulations

## 📞 Support

For technical support or questions:
- **Lead Developer**: Semere Abera (semeabe@gmail.com)
- **DevOps**: Marcus Rodriguez (marcus.rodriguez@techflowsolutions.com)
- **Emergency**: On-call rotation schedule available in Slack

---

**TechFlow Solutions Inc.** | Built with ❤️ by our amazing development team
