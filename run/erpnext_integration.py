import logging
import os
import pandas as pd
import requests
import json

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

ERPNEXT_URL = os.environ.get("ERPNEXT_URL", "https://your-erpnext-site.com")
ERPNEXT_API_KEY = os.environ.get("ERPNEXT_API_KEY", "")
ERPNEXT_API_SECRET = os.environ.get("ERPNEXT_API_SECRET", "")
INPUT_CSV = "processed_leads.csv"
BATCH_SIZE = 50

FRAPPE_VERSION_V15 = True


def get_sid():
    auth_url = f"{ERPNEXT_URL}/api/method/login"
    data = {
        "usr": os.environ.get("ERPNEXT_USER", "admin"),
        "pwd": os.environ.get("ERPNEXT_PASSWORD", ""),
    }
    try:
        response = requests.post(auth_url, data=data, timeout=30)
        if response.status_code == 200:
            return response.cookies.get("sid") or response.cookies.get("full_name")
        return None
    except Exception as e:
        logger.error(f"Auth failed: {e}")
        return None


def get_session_headers():
    if ERPNEXT_API_KEY and ERPNEXT_API_SECRET:
        import base64

        credentials = f"{ERPNEXT_API_KEY}:{ERPNEXT_API_SECRET}"
        encoded = base64.b64encode(credentials.encode()).decode()
        return {"Authorization": f"Basic {encoded}", "Content-Type": "application/json"}

    sid = get_sid()
    if sid:
        return {"Cookie": f"sid={sid}", "Content-Type": "application/json"}

    return None


def api_call(method, endpoint, data=None):
    headers = get_session_headers()
    if not headers:
        logger.error("No authentication configured")
        return None, "Authentication failed"

    url = f"{ERPNEXT_URL}{endpoint}"

    try:
        if method == "GET":
            response = requests.get(url, headers=headers, params=data, timeout=30)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=30)
        elif method == "PUT":
            response = requests.put(url, headers=headers, json=data, timeout=30)
        else:
            return None, f"Unknown method: {method}"

        if response.status_code in (200, 201):
            return response.json(), None
        else:
            error_msg = response.text[:500] if response.text else "Unknown error"
            return None, f"API error {response.status_code}: {error_msg}"

    except requests.RequestException as e:
        return None, f"Request failed: {str(e)}"


def check_lead_exists(email):
    if not email or email == "Not Found":
        return None

    result, error = api_call(
        "GET", "/api/resource/Lead", {"filters": json.dumps({"email_id": email})}
    )

    if error:
        return None

    if result and result.get("data") and len(result["data"]) > 0:
        return result["data"][0].get("name")

    return None


def create_lead(lead_data):
    lead_doc = {
        "doctype": "Lead",
        "lead_name": lead_data.get("company_name", "Unknown"),
        "company_name": lead_data.get("company_name", ""),
        "email_id": lead_data.get("email", "Not Found"),
        "phone": lead_data.get("phone", ""),
        "mobile_no": lead_data.get("phone", ""),
        "source": "Website Research",
        "lead_owner": os.environ.get("ERPNEXT_LEAD_OWNER", ""),
        "status": "Lead",
        "notes": f"Specialty: {lead_data.get('specialty', 'N/A')}\n"
        f"Website: {lead_data.get('url', 'N/A')}\n"
        f"Source: Marketing Pipeline",
    }

    if lead_data.get("specialty"):
        lead_doc["industry"] = "Manufacturing"
        lead_doc["custom_specialty"] = lead_data.get("specialty", "")

    result, error = api_call("POST", "/api/resource/Lead", lead_doc)

    if error:
        return None, error

    if result and result.get("data"):
        return result["data"].get("name"), None

    return None, "Unexpected response format"


def create_opportunity(lead_name, lead_data):
    opp_doc = {
        "doctype": "Opportunity",
        "party_name": lead_name,
        "opportunity_type": "Sales",
        "source": "Website Research",
        "sales_stage": "Prospecting",
        "status": "Open",
        "opportunity_from": "Lead",
        "custom_specialty": lead_data.get("specialty", ""),
        "notes": f"Website: {lead_data.get('url', 'N/A')}\n"
        f"Generated from marketing pipeline",
    }

    result, error = api_call("POST", "/api/resource/Opportunity", opp_doc)

    if error:
        logger.warning(f"Failed to create opportunity: {error}")
        return None

    if result and result.get("data"):
        return result["data"].get("name")

    return None


def create_organization_contact(lead_name, lead_data):
    contact_doc = {
        "doctype": "Contact",
        "first_name": lead_data.get("company_name", "Unknown"),
        "company_name": lead_data.get("company_name", ""),
        "email_id": lead_data.get("email", "Not Found"),
        "phone": lead_data.get("phone", ""),
        "mobile_no": lead_data.get("phone", ""),
        "is_primary_contact": 1,
        "links": [{"link_doctype": "Lead", "link_name": lead_name}],
    }

    result, error = api_call("POST", "/api/resource/Contact", contact_doc)

    if error:
        logger.warning(f"Failed to create contact: {error}")
        return None

    if result and result.get("data"):
        return result["data"].get("name")

    return None


def process_lead(row, skip_existing=True, create_opportunities=False):
    email = str(row.get("Original Email", ""))
    url = str(row.get("Company URL", ""))
    phone = str(row.get("Original Phone", "Not Found"))
    specialty = str(row.get("Specialty", "Unknown"))
    email_valid = str(row.get("Email Valid", "")).lower() == "true"

    if not email_valid or email == "Not Found":
        return {"status": "skipped", "reason": "Invalid email"}

    domain = url.split("//")[-1].split("/")[0]
    company_name = domain.replace("www.", "").split(".")[0].title()

    lead_data = {
        "company_name": company_name,
        "email": email,
        "phone": phone,
        "specialty": specialty,
        "url": url,
    }

    if skip_existing:
        existing = check_lead_exists(email)
        if existing:
            return {"status": "skipped", "reason": f"Lead exists: {existing}"}

    lead_name, error = create_lead(lead_data)

    if error:
        return {"status": "failed", "reason": error}

    result = {"status": "created", "lead": lead_name}

    if create_opportunities:
        opp_name = create_opportunity(lead_name, lead_data)
        if opp_name:
            result["opportunity"] = opp_name

    contact_name = create_organization_contact(lead_name, lead_data)
    if contact_name:
        result["contact"] = contact_name

    return result


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Insert processed leads into ERPNext")
    parser.add_argument("--input", type=str, default=INPUT_CSV, help="Input CSV file")
    parser.add_argument("--limit", type=int, help="Limit number of leads to process")
    parser.add_argument(
        "--skip-existing", action="store_true", default=True, help="Skip existing leads"
    )
    parser.add_argument(
        "--check-only", action="store_true", help="Only check, don't create"
    )
    parser.add_argument(
        "--create-opportunities",
        action="store_true",
        help="Create opportunities alongside leads",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Simulate without making API calls"
    )
    args = parser.parse_args()

    if not os.environ.get("ERPNEXT_URL"):
        logger.error("ERPNEXT_URL environment variable not set")
        return

    if not os.path.exists(args.input):
        logger.error(f"Input file not found: {args.input}")
        return

    df = pd.read_csv(args.input)
    logger.info(f"Loaded {len(df)} leads from {args.input}")

    if args.limit:
        df = df.head(args.limit)
        logger.info(f"Processing limited to {args.limit} leads")

    results = {"created": [], "skipped": [], "failed": []}

    for i, (_, row) in enumerate(df.iterrows()):
        logger.info(
            f"[{i + 1}/{len(df)}] Processing: {row.get('Company URL', 'Unknown')}"
        )

        if args.dry_run:
            logger.info(
                f"[DRY RUN] Would process: {row.get('Original Email', 'No email')}"
            )
            results["created"].append(
                {"url": row.get("Company URL"), "status": "dry_run"}
            )
            continue

        if args.check_only:
            email = str(row.get("Original Email", ""))
            if email and email != "Not Found":
                existing = check_lead_exists(email)
                if existing:
                    results["skipped"].append({"email": email, "existing": existing})
                    logger.info(f"  EXISTS: {existing}")
                else:
                    results["created"].append({"email": email})
                    logger.info(f"  NEW: Would create")
            continue

        result = process_lead(row, args.skip_existing, args.create_opportunities)

        status = result.get("status")
        if status == "created":
            results["created"].append(result)
            logger.info(f"  CREATED: {result.get('lead', 'N/A')}")
        elif status == "skipped":
            results["skipped"].append(result)
            logger.info(f"  SKIPPED: {result.get('reason', 'Unknown')}")
        else:
            results["failed"].append(result)
            logger.info(f"  FAILED: {result.get('reason', 'Unknown')}")

    logger.info("\n" + "=" * 50)
    logger.info(
        f"SUMMARY: Created={len(results['created'])}, Skipped={len(results['skipped'])}, Failed={len(results['failed'])}"
    )
    logger.info("=" * 50)

    if results["failed"]:
        logger.info("\nFailed leads:")
        for f in results["failed"]:
            logger.info(f"  - {f}")


if __name__ == "__main__":
    main()
