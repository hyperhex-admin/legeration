# Lead Generation App for ERPNext

Automated lead generation app that discovers UK manufacturing companies, scrapes contact information, validates emails, and creates Lead documents in ERPNext CRM.

## Features

- **Site Discovery**: Search DuckDuckGo for manufacturing companies
- **Contact Scraping**: Extract emails, phones, and descriptions from websites
- **Email Validation**: MX record check, disposable domain detection, junk pattern filtering
- **ERPNext Integration**: Create Lead documents with auto-populated fields
- **Manual Trigger**: UI button to run lead generation with configurable batch size
- **Audit Logging**: Track all lead generation runs

## Installation

### 1. Copy to Bench Apps

```bash
cp -r lead_generation_app ~/frappe-bench/apps/
```

### 2. Install Dependencies

```bash
cd ~/frappe-bench
bench get-app ddgs
bench get-app dnspython
```

### 3. Install in Site

```bash
bench --site your-site.com install-app lead_generation_app
```

### 4. Run Setup

Visit:
```
https://your-site.com/app/lead-generation-config
```

Configure:
- Search keywords
- Batch size
- Excluded domains
- Email validation settings

## Usage

### From UI

1. Go to **Lead Generation > Generate Leads**
2. Enter number of leads to find
3. Click **Discover & Create Leads**

### From API

```javascript
frappe.call({
    method: 'lead_generation_app.api.lead_gen.trigger_lead_generation',
    args: {
        batch_size: 10,
        create_leads: true
    },
    callback: function(r) {
        console.log(r.message);
    }
});
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `trigger_lead_generation` | `POST` | Start lead generation |
| `get_lead_generation_logs` | `GET` | Get recent run logs |
| `get_pending_contacts` | `GET` | Get valid contacts without Lead |
| `create_lead_from_contact` | `POST` | Create single Lead |
| `get_config` | `GET` | Get current settings |
| `update_config` | `POST` | Update settings |

## DocTypes

| DocType | Purpose |
|---------|---------|
| `Lead Generation Config` | App settings and keywords |
| `Lead Generation Log` | Audit trail of runs |

## How It Works

```
┌──────────────┐
│  Discover    │  DuckDuckGo searches
│  Sites       │
└──────┬───────┘
       ▼
┌──────────────┐
│  Scrape      │  Extract email, phone, description
│  Contacts    │  from company websites
└──────┬───────┘
       ▼
┌──────────────┐
│  Validate    │  MX check, disposable detection
│  Emails      │
└──────┬───────┘
       ▼
┌──────────────┐
│  Create      │  ERPNext Lead document
│  Lead        │
└──────────────┘
```

## Configuration

### Keywords

One search query per line:
```
precision engineering limited .co.uk
CNC machining limited .co.uk
metal fabrication limited .co.uk
```

### Excluded Domains

Domains to skip (one per line):
```
google.com
facebook.com
linkedin.com
```

## Requirements

- ERPNext v15+
- Python 3.10+
- ddgs (DuckDuckGo search)
- dnspython (MX validation)
- requests
- beautifulsoup4

## License

MIT
