import os
import pandas as pd
import requests
import base64
import json

ERPNEXT_URL = os.environ.get("ERPNEXT_URL", "http://127.0.0.1:8000/")
API_KEY = os.environ.get("ERPNEXT_API_KEY", "3383c5c48b159e6")
API_SECRET = os.environ.get("ERPNEXT_API_SECRET", "bf9ea0dbc2b9235")
INPUT_CSV = "run/output/processed_leads.csv"


def get_headers():
    if API_KEY and API_SECRET:
        creds = base64.b64encode(f"{API_KEY}:{API_SECRET}".encode()).decode()
        return {"Authorization": f"Basic {creds}", "Content-Type": "application/json"}
    return {
        "Content-Type": "application/json",
        "Cookie": f"sid={os.environ.get('ERPNEXT_SID', '')}",
    }


def api(endpoint, data=None, method="POST"):
    url = f"{ERPNEXT_URL}{endpoint}"
    resp = requests.request(method, url, headers=get_headers(), json=data, timeout=30)
    try:
        return resp.json() if resp.ok else {"error": resp.text[:500]}
    except:
        return {"error": resp.text[:500]}


def lead_exists(email):
    if not email or email == "Not Found":
        return None
    r = api(
        "/api/resource/Lead?filters=" + json.dumps([["email_id", "=", email]]),
        None,
        "GET",
    )
    if r.get("data") and len(r["data"]) > 0:
        return r["data"][0].get("name")
    return None


def create_lead(row):
    url = str(row.get("Company URL", ""))
    domain = url.split("//")[-1].split("/")[0]
    company = domain.replace("www.", "").split(".")[0].title()

    return {
        "doctype": "Lead",
        "lead_name": company,
        "email_id": row.get("Original Email", "Not Found"),
        "phone": row.get("Original Phone", ""),
    }


def main():
    if not ERPNEXT_URL or "your-erpnext" in ERPNEXT_URL:
        print("Set ERPNEXT_URL environment variable")
        return

    df = pd.read_csv(INPUT_CSV)
    df = df[df["Email Valid"].astype(str).str.lower() == "true"]
    print(f"Processing {len(df)} valid leads...")

    created, skipped, failed = 0, 0, 0

    for _, row in df.iterrows():
        email = str(row.get("Original Email", ""))
        if not email or email == "Not Found":
            skipped += 1
            continue

        if API_KEY or os.environ.get("ERPNEXT_SID"):
            existing = lead_exists(email)
            if existing:
                print(f"Skip (exists): {email}")
                skipped += 1
                continue

        resp = api("/api/resource/Lead", create_lead(row))
        if resp.get("data"):
            print(f"Created: {resp['data'].get('name', 'OK')} - {email}")
            created += 1
        else:
            print(f"Failed: {email} - {resp.get('error', 'Unknown')[:100]}")
            failed += 1

    print(f"\nDone: Created={created}, Skipped={skipped}, Failed={failed}")


if __name__ == "__main__":
    main()
