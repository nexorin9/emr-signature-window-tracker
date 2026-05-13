# EMR Dual-Signature Window Period Auto-Tracker

## Project Overview

The EMR Signature Window Tracker (EMR Signature Window Tracker) is designed to model the dual-signature window period in the medical record archiving process, where doctors electronically sign followed by quality control officers' signatures.

Timestamps are extracted from HIS/EMR logs to automatically identify high-frequency periods where "doctor has signed but quality control has not," outputting a risk list of unsigned records and remediation suggestions.

## Core Features

- **Log Parsing**: Supports HIS/EMR system log parsing, extracting signature events
- **State Machine Tracking**: Models medical record signature state transitions (Pending → Doctor Signed → QC Signed → Archive Complete)
- **Window Period Detection**: Detects overdue quality control records based on rule engine
- **Risk Assessment**: Calculates unsigned risk levels by department/doctor/record type
- **HTML Reports**: Generates visualized analysis reports (unsigned lists, department distribution charts, time distribution charts)
- **CLI Tool**: Complete command-line tool supporting analyze/report/export/config commands

## Applicable Departments

- Medical Records Office
- Quality Control Department
- Information Technology Department

## Tech Stack

- Python 3.10+
- Rich CLI
- Jinja2 Templates
- Pandas
- PyYAML

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Analyze Logs

```bash
python main.py analyze --input data/sample_his_log.csv --input data/sample_emr_log.csv
```

### Generate Reports

```bash
python main.py report --output output/report.html
```

### Export Data

```bash
python main.py export --output output/export.csv
```

## Technical Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLI Entry (cli.py)                      │
│                   Rich UI / Command Parsing / Subcommands        │
└─────────────────────────────────────────────────────────────────┘
                                  │
        ┌─────────────────────────┼─────────────────────────┐
        ▼                         ▼                         ▼
┌───────────────┐        ┌───────────────┐        ┌───────────────┐
│  analyze cmd   │        │   report cmd  │        │   export cmd  │
│  Log Analysis  │        │ HTML Report   │        │ Data Export   │
│    Engine      │        │  Generator    │        │   Module      │
└───────────────┘        └───────────────┘        └───────────────┘
        │                         │                         │
        ▼                         ▼                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Core Module Layer                           │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐   │
│  │  Parser   │  │ Extractor │  │State      │  │   Rules   │   │
│  │ parsers/  │  │ extractor │  │ Machine    │  │  Engine   │   │
│  └───────────┘  └───────────┘  └───────────┘  └───────────┘   │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐   │
│  │ Analytics │  │    CFG    │  │   Master  │  │  Visual   │   │
│  │ analytics │  │  Manager  │  │   Data    │  │  visuals/ │   │
│  └───────────┘  └───────────┘  └───────────┘  └───────────┘   │
└─────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Data Adapter Layer                          │
│  ┌─────────────────────┐    ┌─────────────────────┐            │
│  │   HIS Log Adapter   │    │   EMR Log Adapter   │            │
│  │ adapters/his_adapter│    │adapters/emr_adapter │            │
│  └─────────────────────┘    └─────────────────────┘            │
└─────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────┐
│                         Data Sources                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐     │
│  │  HIS Logs    │    │  EMR Logs    │    │ Config/Rules │     │
│  │   (CSV)      │    │   (CSV)      │    │   (YAML)     │     │
│  └──────────────┘    └──────────────┘    └──────────────┘     │
└─────────────────────────────────────────────────────────────────┘
```

## Deployment

### Environment Requirements

- Python 3.10+
- pip package management tool

### Installation Steps

1. **Clone the Project**
```bash
git clone <project-url>
cd emr-signature-window-tracker
```

2. **Install Dependencies**
```bash
pip install -r requirements.txt
```

3. **Verify Installation**
```bash
python main.py --version
```

### Configuration File

Default configuration is located at `data/default_config.yaml`. You can create custom configurations:

```yaml
window_thresholds:
  default: 4h
  by_department:
    Internal Medicine: 6h
    Surgery: 8h
  by_record_type:
    Surgery: 2h
    Inpatient: 4h

risk_levels:
  high: 24h
  medium: 12h
  low: 4h
```

### Output Directories

- `output/` - Analysis results and report output directory
- `logs/` - Log file directory (automatically created)

## Use Cases

### Case 1: Daily Medical Record Quality Control Tracking

A Grade-A hospital's medical records office generates a weekly unsigned report every Monday:

```bash
# Run every Monday at 9 AM
python main.py analyze \
  --input data/his_log_weekly.csv \
  --input data/emr_log_weekly.csv \
  --output output/weekly_report.json

python main.py report \
  --input output/weekly_report.json \
  --output output/weekly_report.html
```

### Case 2: Department-Specific Special Remediation

Specialized analysis for Internal Medicine unsigned issues:

```bash
python main.py analyze \
  --input data/his_log.csv \
  --output output/internal_medicine.json

# After generating report, send to Internal Medicine Director for remediation
python main.py export \
  --input output/internal_medicine.json \
  --output output/internal_medicine.csv
```

### Case 3: Scheduled Auto-Monitoring (Windows)

Use Task Scheduler to run automatically daily:

```batch
# Create run_daily.bat
@echo off
cd /d "%~dp0"
python main.py analyze --input data/daily_log.csv --output output/daily_result.json
python main.py report --input output/daily_result.json --output output/daily_report.html
```

### Case 4: Scheduled Auto-Monitoring (Linux)

Use cron scheduled tasks:

```bash
# Run every day at 9 AM
0 9 * * * cd /path/to/emr-signature-window-tracker && python main.py analyze --input data/daily_log.csv --output output/daily_result.json
```

## Project Structure

```
emr-signature-window-tracker/
├── data/               # Sample data and configuration
│   ├── sample_his_log.csv
│   ├── sample_emr_log.csv
│   ├── sample_config.yaml
│   └── README.md
├── templates/          # Jinja2 report templates
│   └── report.html
├── docs/               # Documentation
│   └── cli_guide.md
├── adapters/          # Data adapters
│   ├── base_adapter.py
│   ├── standard_his_adapter.py
│   └── standard_emr_adapter.py
├── exporters/         # Data export
│   ├── csv_exporter.py
│   └── json_exporter.py
├── parsers/           # Log parsers
│   ├── base_parser.py
│   ├── his_log_parser.py
│   └── emr_log_parser.py
├── visualizations/    # Visualization components
│   ├── risk_heatmap.py
│   ├── doctor_ranking.py
│   └── time_distribution.py
├── tests/             # Tests
│   ├── test_*.py
│   └── conftest.py
├── output/            # Output directory (auto-created)
├── logs/              # Log directory (auto-created)
├── README.md
├── requirements.txt
├── INSTALL.md
└── .gitignore
```

## Configuration

Alert thresholds can be configured in `data/default_config.yaml`:

```yaml
window_thresholds:
  default: 4h          # Default window period (hours)
  by_department: {}    # Configuration by department
  by_record_type: {}   # Configuration by record type

risk_levels:
  high: 24h            # High risk threshold
  medium: 12h          # Medium risk threshold
  low: 4h              # Low risk threshold
```

## Usage Examples

### 1. Prepare Log Files

Ensure log files are in CSV format with the following fields:
- `record_id`: Medical record number
- `patient_id`: Patient ID
- `doctor_name`: Doctor name
- `doctor_sign_time`: Doctor signature time
- `qc_sign_time`: QC officer signature time (optional)
- `record_status`: Record status
- `department`: Department

### 2. Run Analysis

```bash
python main.py analyze --input your_log.csv --config your_config.yaml
```

### 3. View Reports

Open the generated HTML report in a browser.

## License

MIT License
