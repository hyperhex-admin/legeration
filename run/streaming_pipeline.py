import logging
import argparse
import requests
from bs4 import BeautifulSoup
import re
import pandas as pd
import time
import json
import os
import random
from llama_cpp import Llama
from email_validator import validate_email

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

try:
    from ddgs import DDGS
    HAS_DDGS = True
except ImportError:
    HAS_DDGS = False

MODEL_PATH = "/home/harsh/codes/marketing/models/qwen2.5-3b-instruct-q5_k_m.gguf"

PHONE_REGEX = r'(?:(?:\+44\s?\(0\)\s?\d{2,4})|(?:\+44\s?\d{2,4})|(?:0\d{2,4}))(?:\s?[\d\-\s]{5,10})'
EMAIL_REGEX = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'

EXCLUDE_DOMAINS = ['google', 'youtube', 'facebook', 'twitter', 'linkedin', 'wikipedia', 
                   'sciencedirect', 'dnb.com', 'builtinlondon', 'interestingengineering',
                   'thomasnet', 'yell.com', 'hotfrog', 'facebook.com', 'instagram',
                   'companieslist.co.uk', 'company-information.service.gov.uk', 
                   'uktradeinfo.com', 'vlex.co.uk', 'bidstat', 'aliexpress', 'credencedata',
                   'qimtek', 'lush.com', 'dtsanytime', 'foundryco.com', 'nordinahome',
                   'ebay', 'amazon', 'etsy', 'shopify', 'wordpress', 'wix', 'squarespace',
                   'prototype-productions', 'gov.uk', 'businessmagnet', 'geomiq', 'f6s.com',
                   'smmt.co.uk', 'twinings', 'crossmanufacturing']

EMAIL_TEMPLATE = """
Dear Team at {company_name},

I am writing from HyperHex Solutions to discuss how we can support {company_name}'s leadership in {specialty} through enhanced digital infrastructure and secure automation.

In the high-precision manufacturing sector, the ability to seamlessly manage complex Bill of Materials (BOM) and production schedules while safeguarding your intellectual property is a competitive necessity. We help organizations like yours bridge the gap between engineering excellence and digital efficiency through:

- Precision-Driven ERP Customization: Tailoring workflows to handle complex assembly, inventory tracking, and shop-floor data collection with accuracy.
- Industrial Cybersecurity: Hardening your digital environment to protect proprietary designs and ensuring your operations meet global security standards.
- Operational Automation: Implementing secure, automated systems that reduce manual data friction and improve transparency across your manufacturing lifecycle.

We would appreciate the opportunity to discuss how our "security-first" approach to automation can help {company_name} further scale its operations while maintaining the highest standards of data integrity.

Are you available for a brief introductory call next Tuesday or Wednesday to explore how our expertise can support your current technical goals?

Best regards,

Harsh Bakori
Business Development Associate | HyperHex Solutions
hyperhexsolutions.com
"""

SPECIALTY_KEYWORDS = {
    'CNC Machining': ['cnc', 'machining', 'machine'],
    'Metal Fabrication': ['fabrication', 'fabricating', 'metalwork', 'welding'],
    'Precision Engineering': ['precision', 'engineering'],
    'Toolroom': ['toolroom', 'tooling', 'jigs', 'fixtures'],
    'Foundry': ['foundry', 'casting', 'castings'],
    'Injection Moulding': ['moulding', 'molding', 'injection'],
    'Sheet Metal': ['sheet metal', 'presswork', 'stamping'],
    'Laser Cutting': ['laser', 'cutting'],
    '3D Printing': ['3d printing', 'additive', 'prototyping'],
    'Surface Treatment': ['surface', 'coating', 'plating', 'anodising'],
}

def load_state(output_dir):
    state_file = os.path.join(output_dir, "leads_state.json")
    if os.path.exists(state_file):
        with open(state_file, 'r') as f:
            return set(json.load(f).get("processed", []))
    return set()

def save_state(processed, output_dir):
    state_file = os.path.join(output_dir, "leads_state.json")
    state = {"processed": list(processed)}
    with open(state_file, 'w') as f:
        json.dump(state, f, indent=2)

def extract_specialty(url):
    url_lower = url.lower()
    for specialty, keywords in SPECIALTY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in url_lower:
                return specialty
    return "Manufacturing"

def discover_sites(processed, limit):
    discovered = set()
    
    queries = [
        "precision engineering limited .co.uk",
        "CNC machining limited .co.uk",
        "metal fabrication limited .co.uk",
        "engineering manufacturers limited .co.uk",
        "toolroom limited .co.uk",
        "foundry limited .co.uk",
    ]
    
    num_queries = min(limit, len(queries))
    results_per_query = max(5, limit)
    queries_to_run = queries[:num_queries]
    
    if HAS_DDGS:
        try:
            with DDGS() as ddgs:
                for query in queries_to_run:
                    for result in ddgs.text(query, max_results=results_per_query):
                        url = result.get('href', '')
                        if url and url.startswith('http'):
                            if not any(excl in url.lower() for excl in EXCLUDE_DOMAINS):
                                discovered.add(url)
                        if len(discovered) >= limit:
                            break
                    time.sleep(2)
                    if len(discovered) >= limit:
                        break
        except Exception as e:
            logger.error(f"Search error: {e}")
    else:
        logger.warning("DDGS not available, using fallback URLs")
        fallback_urls = [
            "https://www.ukprecision.co.uk",
            "https://www.pt-engineers.co.uk",
            "https://www.thompsonprecision.co.uk",
            "https://dowse-engineering.com",
            "https://ashteadeng.co.uk",
        ]
        discovered.update(fallback_urls[:limit])
    
    unprocessed = [u for u in discovered if u not in processed]
    return unprocessed[:limit]

def scrape_contact(url):
    contacts = {"Company URL": url, "Email": "Not Found", "Phone": "Not Found"}
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    
    try:
        response = requests.get(url, timeout=15, headers=headers, allow_redirects=True)
        response.raise_for_status()
        html_content = response.text
        soup = BeautifulSoup(html_content, 'html.parser')
        
        tel_links = []
        for a in soup.find_all('a', href=re.compile(r'^tel:')):
            href = a.get('href', '')
            if href:
                tel_links.append(href.replace('tel:', '').strip())
        text_phones = re.findall(PHONE_REGEX, html_content)
        valid_phones = [p.strip() for p in (tel_links + text_phones) if len(re.sub(r'\D', '', p)) >= 10]
        if valid_phones:
            contacts["Phone"] = valid_phones[0]
        
        emails = re.findall(EMAIL_REGEX, html_content)
        clean_emails = [e for e in emails if not e.lower().endswith(('.png', '.jpg', '.gif', '.svg'))]
        if clean_emails:
            contacts["Email"] = list(set(clean_emails))[0]
    except Exception as e:
        logger.debug(f"Scrape error for {url}: {e}")
    
    return contacts

def validate_lead(url, email, phone):
    email_result = validate_email(email)
    
    phone_digits = re.sub(r'\D', '', phone)
    phone_valid = len(phone_digits) >= 10 if phone != "Not Found" else False
    
    specialty = extract_specialty(url)
    
    reasoning_parts = []
    if email_result["is_disposable"]:
        reasoning_parts.append("Disposable email")
    elif email_result["is_junk_pattern"]:
        reasoning_parts.append("Junk pattern")
    elif not email_result["has_mx"]:
        reasoning_parts.append("No MX record")
    elif email_result["is_role_based"]:
        reasoning_parts.append("Role-based account")
    elif email_result["valid"]:
        reasoning_parts.append("Valid")
    
    if not phone_valid and phone != "Not Found":
        reasoning_parts.append("Invalid phone")
    
    reasoning = ", ".join(reasoning_parts) if reasoning_parts else "Checked"
    
    return {
        "email_valid": email_result["valid"],
        "phone_valid": phone_valid,
        "specialty": specialty,
        "reasoning": reasoning
    }

def generate_email(llm, url, specialty):
    company_name = url.split('//')[-1].split('/')[0].replace('www.', '').split('.')[0].title()
    
    user_prompt = f"""Draft a personalized email for "{company_name}" specializing in "{specialty}".
Template: {EMAIL_TEMPLATE}

Respond with:
SUBJECT: [Subject]
BODY: [Email body]"""
    
    response = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": "You are a professional business development associate."},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.7
    )
    
    content = response["choices"][0]["message"]["content"]
    subject_match = re.search(r"SUBJECT:\s*(.*)", content, re.IGNORECASE)
    body_match = re.search(r"BODY:\s*(.*)", content, re.IGNORECASE | re.DOTALL)
    
    return {
        "Subject": subject_match.group(1).strip() if subject_match else "Outreach from HyperHex Solutions",
        "Body": body_match.group(1).strip() if body_match else content
    }

def append_to_csv(filepath, df):
    if os.path.exists(filepath):
        existing = pd.read_csv(filepath)
        df = pd.concat([existing, df], ignore_index=True)
    df.to_csv(filepath, index=False)

def main():
    parser = argparse.ArgumentParser(description="Streaming Lead Generation Pipeline")
    parser.add_argument("--limit", type=int, default=10, help="Number of sites to process")
    parser.add_argument("--output-dir", type=str, default="output", help="Output directory for generated files")
    args = parser.parse_args()
    
    os.makedirs(args.output_dir, exist_ok=True)
    
    logger.info(f"Output directory: {args.output_dir}/")
    logger.info("Loading Qwen model...")
    llm = Llama(model_path=MODEL_PATH, n_ctx=2048, n_threads=4, verbose=False)
    
    processed = load_state(args.output_dir)
    logger.info(f"Already processed: {len(processed)} sites")
    
    sites = discover_sites(processed, args.limit)
    if not sites:
        logger.warning("No new sites to process")
        return
    
    logger.info(f"Processing {len(sites)} sites")

    contacts_csv = os.path.join(args.output_dir, "manufacturing_contacts.csv")
    processed_csv = os.path.join(args.output_dir, "processed_leads.csv")
    emails_csv = os.path.join(args.output_dir, "draft_emails.csv")
    new_sites_csv = os.path.join(args.output_dir, "new_sites_discovered.csv")
    
    valid_count = 0
    phone_only_count = 0
    invalid_count = 0
    
    for i, url in enumerate(sites):
        logger.info(f"[{i+1}/{len(sites)}] {url}")
        
        contact = scrape_contact(url)
        append_to_csv(contacts_csv, pd.DataFrame([contact]))
        
        analysis = validate_lead(url, contact["Email"], contact["Phone"])
        email_valid = analysis.get("email_valid", False)
        phone_valid = analysis.get("phone_valid", False)
        
        processed_row = {
            "Company URL": url,
            "Original Email": contact["Email"],
            "Original Phone": contact["Phone"],
            "Email Valid": email_valid,
            "Phone Valid": phone_valid,
            "Specialty": analysis.get("specialty", "Unknown"),
            "Reasoning": analysis.get("reasoning", "")
        }
        append_to_csv(processed_csv, pd.DataFrame([processed_row]))
        
        if email_valid:
            email = generate_email(llm, url, analysis.get("specialty", "manufacturing"))
            company_name = url.split('//')[-1].split('/')[0].replace('www.', '').split('.')[0].title()
            email_row = {
                "To": contact["Email"],
                "Subject": email["Subject"],
                "Body": email["Body"],
                "Company": company_name
            }
            append_to_csv(emails_csv, pd.DataFrame([email_row]))
            logger.info(f"Email draft generated: {email_row['To']}")
            valid_count += 1
        elif phone_valid:
            logger.info(f"Phone only (no valid email): {contact['Phone']}")
            phone_only_count += 1
        else:
            logger.info(f"Invalid - no valid contact")
            invalid_count += 1
        
        processed.add(url)
        save_state(processed, args.output_dir)
        
        new_site_row = pd.DataFrame([{"url": url, "processed_at": pd.Timestamp.now()}])
        if os.path.exists(new_sites_csv):
            existing_sites = pd.read_csv(new_sites_csv)
            if url not in existing_sites["url"].values:
                append_to_csv(new_sites_csv, new_site_row)
        else:
            append_to_csv(new_sites_csv, new_site_row)
        
        time.sleep(random.uniform(1, 2))
    
    logger.info(f"Pipeline complete - Sites: {len(sites)}, Valid: {valid_count}, Phone only: {phone_only_count}, Invalid: {invalid_count}")
    logger.info(f"Output: {args.output_dir}/")

if __name__ == "__main__":
    main()
