# Lead Generation Pipeline

Automated system for discovering, verifying, and generating personalized outreach for manufacturing leads.

## Quick Start

```bash
cd run
source ../.venv/bin/activate
python3 master_run.py --limit 10
```

## Overview

1. **Discover** - UK manufacturing companies via DuckDuckGo search
2. **Scrape** - Contact info (email, phone) from company websites
3. **Validate** - Rule-based email/phone validation (MX lookup, disposable detection)
4. **Generate** - Personalized email drafts using local Qwen AI

## Project Structure

```
.
├── models/                              # AI models
│   └── qwen2.5-3b-instruct-q5_k_m.gguf  # Qwen 2.5 GGUF model
├── run/
│   ├── master_run.py           # Main entry point
│   ├── streaming_pipeline.py  # Real-time processing pipeline
│   ├── leads_generation.py    # Discovery & scraping
│   ├── process_leads.py       # Email/phone validation
│   ├── email_validator.py     # Email validation (MX, disposable, junk)
│   ├── generate_emails.py     # Email drafting with AI
│   ├── download_llama.py      # Model download utility
│   └── requirements.txt       # Dependencies
└── .venv/                      # Virtual environment
```

## Usage

### Standard (Streaming - Real-time)

```bash
python3 run/master_run.py --limit 10
```

Processes each site immediately: scrape → validate → email → save.

Custom output directory:
```bash
python3 run/master_run.py --limit 10 --output-dir my_leads
```

### Legacy Batch Mode

```bash
python3 run/master_run.py --legacy --limit 10
```

Runs 3 stages separately (discovery, validation, email gen).

### Direct Pipeline

```bash
python3 run/streaming_pipeline.py --limit 10 --output-dir output
```

### Individual Scripts

```bash
# Step 1: Discover and scrape leads
python3 run/leads_generation.py --limit 10

# Step 2: Validate emails and phones
python3 run/process_leads.py

# Step 3: Generate email drafts
python3 run/generate_emails.py
```

## Output Files

All files saved to output directory (default: `output/`):

| File | Description |
|------|-------------|
| `manufacturing_contacts.csv` | Raw scraped data |
| `processed_leads.csv` | Validated leads (valid/invalid, specialty) |
| `draft_emails.csv` | Personalized email drafts |
| `leads_state.json` | Processed URLs (prevents duplicates) |
| `new_sites_discovered.csv` | Newly discovered URLs |

## Email Validation

The pipeline validates emails using rule-based checks (no API required):

| Check | Description |
|-------|-------------|
| Syntax | RFC 5322 basic format validation |
| Disposable | Blocks known disposable domains (mailinator, tempmail, etc.) |
| Junk Pattern | Detects role-based accounts (info@, support@, noreply@, etc.) |
| MX Record | Verifies domain accepts email via DNS MX lookup |

## Installation

```bash
cd run
python3 -m venv ../.venv
source ../.venv/bin/activate
pip install -r requirements.txt
pip install llama-cpp-python huggingface-hub
```

## AI Model Setup

```bash
python3 run/download_llama.py
```

Or manually:
```bash
mkdir -p ../models
huggingface-cli download qwen/qwen2.5-3b-instruct-GGUF qwen2.5-3b-instruct-q5_k_m.gguf \
  --local-dir ../models --local-dir-use-symlinks False
```

## Configuration

### Model Settings (generate_emails.py)

| Setting | Default | Description |
|---------|---------|-------------|
| Model Path | `../models/qwen2.5-3b-instruct-q5_k_m.gguf` | Path to GGUF model |
| Context Size | 2048 | Model context window |
| Threads | 4 | CPU threads |
| Temperature | 0.7 | AI creativity for email drafting |

### Domain Filtering

`leads_generation.py` excludes certain domains to reduce noise:

- Search engines (google, bing)
- Social media (facebook, twitter, linkedin)
- Business directories (thomasnet, yell.com, dnb.com)
- E-commerce (amazon, ebay, etsy)
- Government sites (gov.uk)
- Aggregators and middlemen

## Logging

All scripts use Python logging with configurable levels:

| Level | Usage |
|-------|-------|
| INFO | Normal progress updates |
| WARNING | Non-critical issues |
| ERROR | File not found, search errors |
| DEBUG | Detailed per-item processing |

Enable debug logging:
```bash
export PYTHONUNBUFFERED=1  # Force unbuffered output
python3 -c "import logging; logging.basicConfig(level=logging.DEBUG)"
```
