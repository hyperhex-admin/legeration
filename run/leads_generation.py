import logging
import requests
from bs4 import BeautifulSoup
import re
import pandas as pd
import time
import json
import os
import random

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

PHONE_REGEX = r'(?:(?:\+44\s?\(0\)\s?\d{2,4})|(?:\+44\s?\d{2,4})|(?:0\d{2,4}))(?:\s?[\d\-\s]{5,10})'
EMAIL_REGEX = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'

STATE_FILE = "leads_state.json"
OUTPUT_CSV = "manufacturing_contacts.csv"
NEW_SITES_CSV = "new_sites_discovered.csv"
BATCH_SIZE = 10

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r') as f:
            return json.load(f)
    return {"processed": [], "discovered": []}

def save_state(state):
    with open(STATE_FILE, 'w') as f:
        json.dump(state, f, indent=2)

def load_existing_leads():
    if os.path.exists(OUTPUT_CSV):
        df = pd.read_csv(OUTPUT_CSV)
        return df.to_dict('records')
    return []

EXCLUDE_DOMAINS = ['google', 'youtube', 'facebook', 'twitter', 'linkedin', 'wikipedia', 
                   'sciencedirect', 'dnb.com', 'builtinlondon', 'interestingengineering',
                   'thomasnet', 'yell.com', 'hotfrog', 'facebook.com', 'instagram',
                   'companieslist.co.uk', 'company-information.service.gov.uk', 
                   'uktradeinfo.com', 'vlex.co.uk', 'bidstat', 'aliexpress', 'credencedata',
                   'qimtek', 'lush.com', 'dtsanytime', 'foundryco.com', 'nordinahome',
                   'ebay', 'amazon', 'etsy', 'shopify', 'wordpress', 'wix', 'squarespace',
                   'prototype-productions', 'gov.uk', 'businessmagnet', 'geomiq', 'f6s.com',
                   'smmt.co.uk', 'twinings', 'crossmanufacturing']

def discover_new_sites(state):
    discovered = set(state.get("discovered", []))
    processed = set(state.get("processed", []))
    
    queries = [
        "precision engineering limited .co.uk",
        "CNC machining limited .co.uk",
        "metal fabrication limited .co.uk",
        "engineering manufacturers limited .co.uk",
        "toolroom limited .co.uk",
        "foundry limited .co.uk",
    ]
    
    num_queries = min(BATCH_SIZE, len(queries))
    results_per_query = max(5, BATCH_SIZE)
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
                        if len(discovered) >= BATCH_SIZE:
                            break
                    time.sleep(2)
                    if len(discovered) >= BATCH_SIZE:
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
        discovered.update(fallback_urls[:BATCH_SIZE])
    
    state["discovered"] = list(discovered)
    unprocessed = [u for u in discovered if u not in processed]
    
    return unprocessed[:BATCH_SIZE]

def get_contact_info(url):
    contacts = {"Company URL": url, "Email": "Not Found", "Phone": "Not Found"}
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }

    try:
        response = requests.get(url, timeout=15, headers=headers, allow_redirects=True)
        response.raise_for_status()
        html_content = response.text
        soup = BeautifulSoup(html_content, 'html.parser')

        tel_links = [a['href'].replace('tel:', '').strip() for a in soup.find_all('a', href=re.compile(r'^tel:'))]
        text_phones = re.findall(PHONE_REGEX, html_content)
        all_phones = tel_links + text_phones
        valid_phones = [p.strip() for p in all_phones if len(re.sub(r'\D', '', p)) >= 10]
        if valid_phones:
            contacts["Phone"] = valid_phones[0]

        emails = re.findall(EMAIL_REGEX, html_content)
        if emails:
            clean_emails = [e for e in emails if not e.lower().endswith(('.png', '.jpg', '.gif', '.svg'))]
            if clean_emails:
                contacts["Email"] = list(set(clean_emails))[0]

    except Exception as e:
        logger.debug(f"Error processing {url}: {e}")

    return contacts

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=10, help="Number of new sites to process")
    args = parser.parse_args()
    
    global BATCH_SIZE
    BATCH_SIZE = args.limit
    
    state = load_state()
    processed = set(state.get("processed", []))
    
    existing_leads = load_existing_leads()
    logger.info(f"Existing leads: {len(existing_leads)}")
    logger.info(f"Already processed: {len(processed)} sites")
    
    new_sites = discover_new_sites(state)
    
    if not new_sites:
        logger.warning("No new sites discovered. Run again later.")
        return
    
    logger.info(f"Discovered {len(new_sites)} new sites to process")
    
    new_leads = []
    for site in new_sites:
        logger.info(f"Scraping: {site}")
        result = get_contact_info(site)
        new_leads.append(result)
        processed.add(site)
        state["processed"] = list(processed)
        save_state(state)
        time.sleep(random.uniform(1, 2))
    
    all_leads = existing_leads + new_leads
    df = pd.DataFrame(all_leads)
    df.to_csv(OUTPUT_CSV, index=False)
    
    if new_sites:
        new_sites_df = pd.DataFrame({"url": new_sites, "processed_at": pd.Timestamp.now()})
        if os.path.exists(NEW_SITES_CSV):
            existing_new = pd.read_csv(NEW_SITES_CSV)
            new_sites_df = pd.concat([existing_new, new_sites_df], ignore_index=True)
        new_sites_df.to_csv(NEW_SITES_CSV, index=False)
    
    save_state(state)
    
    logger.info(f"Scraping complete - New: {len(new_leads)}, Total: {len(df)}")

if __name__ == "__main__":
    main()
