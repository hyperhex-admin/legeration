import frappe
import logging
import time
from typing import List, Set

try:
    from ddgs import DDGS
    HAS_DDGS = True
except ImportError:
    HAS_DDGS = False

logger = logging.getLogger(__name__)

EXCLUDE_DOMAINS = [
    'google', 'youtube', 'facebook', 'twitter', 'linkedin', 'wikipedia',
    'sciencedirect', 'dnb.com', 'builtinlondon', 'interestingengineering',
    'thomasnet', 'yell.com', 'hotfrog', 'companieslist.co.uk',
    'company-information.service.gov.uk', 'uktradeinfo.com', 'bidstat',
    'aliexpress', 'qimtek', 'ebay', 'amazon', 'etsy', 'shopify',
    'wordpress', 'wix', 'squarespace', 'gov.uk', 'businessmagnet', 'geomiq',
]

DEFAULT_QUERIES = [
    "precision engineering limited .co.uk",
    "CNC machining limited .co.uk",
    "metal fabrication limited .co.uk",
    "engineering manufacturers limited .co.uk",
    "toolroom limited .co.uk",
    "foundry limited .co.uk",
]


def get_keywords() -> List[str]:
    try:
        config = frappe.get_doc("Lead Generation Config", "Lead Generation Config")
        if config.keywords:
            keywords = [k.strip() for k in config.keywords.split("\n") if k.strip()]
            if keywords:
                return keywords
    except:
        pass
    return DEFAULT_QUERIES


def get_excluded_domains() -> List[str]:
    try:
        config = frappe.get_doc("Lead Generation Config", "Lead Generation Config")
        if config.excluded_domains:
            domains = [d.strip() for d in config.excluded_domains.split("\n") if d.strip()]
            if domains:
                return EXCLUDE_DOMAINS + domains
    except:
        pass
    return EXCLUDE_DOMAINS


def discover_sites(limit: int, processed_urls: Set[str] = None) -> List[str]:
    if processed_urls is None:
        processed_urls = set(get_processed_urls())

    keywords = get_keywords()
    excluded = get_excluded_domains()
    
    discovered = set()
    results_per_query = max(5, limit)
    num_queries = min(limit, len(keywords))
    queries_to_run = keywords[:num_queries]

    if not HAS_DDGS:
        logger.warning("DDGS not available, using fallback")
        return get_fallback_sites(limit, processed_urls)

    try:
        with DDGS() as ddgs:
            for query in queries_to_run:
                try:
                    for result in ddgs.text(query, max_results=results_per_query):
                        url = result.get('href', '')
                        if url and url.startswith('http'):
                            if not any(excl in url.lower() for excl in excluded):
                                if url not in processed_urls:
                                    discovered.add(url)
                        if len(discovered) >= limit:
                            break
                    time.sleep(2)
                    if len(discovered) >= limit:
                        break
                except Exception as e:
                    logger.error(f"Search error for query '{query}': {e}")
    except Exception as e:
        logger.error(f"DDGS connection error: {e}")
        return get_fallback_sites(limit, processed_urls)

    unprocessed = [u for u in discovered if u not in processed_urls]
    return unprocessed[:limit]


def get_fallback_sites(limit: int, processed_urls: Set[str]) -> List[str]:
    fallback_urls = [
        "https://www.ukprecision.co.uk",
        "https://www.pt-engineers.co.uk",
        "https://www.thompsonprecision.co.uk",
        "https://dowse-engineering.com",
        "https://ashteadeng.co.uk",
    ]
    return [u for u in fallback_urls if u not in processed_urls][:limit]


def get_processed_urls() -> List[str]:
    try:
        urls = frappe.get_all("Lead Generation Log", 
                            filters={"status": "Completed"},
                            pluck="details")
        processed = set()
        for d in urls:
            if d:
                try:
                    import json
                    details = json.loads(d)
                    if isinstance(details, list):
                        for item in details:
                            if 'url' in item:
                                processed.add(item['url'])
                except:
                    pass
        return list(processed)
    except:
        return []
