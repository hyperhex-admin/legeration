import frappe
import requests
from bs4 import BeautifulSoup
import re
import logging

logger = logging.getLogger(__name__)

PHONE_REGEX = r'(?:(?:\+44\s?\(0\)\s?\d{2,4})|(?:\+44\s?\d{2,4})|(?:0\d{2,4}))(?:\s?[\d\-\s]{5,10})'
EMAIL_REGEX = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}


def scrape_contact(url: str) -> dict:
    contacts = {
        "url": url,
        "email": None,
        "phone": None,
        "company_name": None,
        "description": None,
        "success": False,
        "error": None
    }
    
    try:
        response = requests.get(url, timeout=15, headers=HEADERS, allow_redirects=True)
        response.raise_for_status()
        html_content = response.text
        soup = BeautifulSoup(html_content, 'html.parser')
        
        company_name = extract_company_name(soup, url)
        if company_name:
            contacts["company_name"] = company_name
        
        contacts["description"] = extract_description(soup)
        
        email = extract_email(html_content)
        if email:
            contacts["email"] = email
        
        phone = extract_phone(html_content, soup)
        if phone:
            contacts["phone"] = phone
        
        contacts["success"] = True
        
    except requests.exceptions.Timeout:
        contacts["error"] = "Timeout"
    except requests.exceptions.ConnectionError:
        contacts["error"] = "Connection error"
    except requests.exceptions.HTTPError as e:
        contacts["error"] = f"HTTP {e.response.status_code}"
    except Exception as e:
        contacts["error"] = str(e)
        logger.debug(f"Scrape error for {url}: {e}")
    
    return contacts


def extract_company_name(soup: BeautifulSoup, url: str) -> str:
    name = None
    
    og_title = soup.find('meta', property='og:site_name')
    if og_title and og_title.get('content'):
        name = og_title['content'].strip()
    
    if not name:
        title = soup.find('title')
        if title:
            name = title.string
            if name:
                name = name.split('|')[0].split('-')[0].strip()
    
    if not name:
        from urllib.parse import urlparse
        domain = urlparse(url).netloc
        name = domain.replace('www.', '').split('.')[0]
        name = name.replace('-', ' ').replace('_', ' ').title()
    
    return name


def extract_description(soup: BeautifulSoup) -> str:
    description = None
    
    meta_desc = soup.find('meta', attrs={'name': 'description'})
    if meta_desc and meta_desc.get('content'):
        description = meta_desc['content'].strip()
    
    if not description:
        og_desc = soup.find('meta', property='og:description')
        if og_desc and og_desc.get('content'):
            description = og_desc['content'].strip()
    
    if not description:
        about = soup.find(['section', 'div'], id=lambda x: x and 'about' in x.lower())
        if about:
            text = about.get_text(separator=' ', strip=True)
            if text:
                description = text[:500]
    
    if description and len(description) > 500:
        description = description[:500] + "..."
    
    return description


def extract_email(html_content: str) -> str:
    emails = re.findall(EMAIL_REGEX, html_content)
    clean_emails = [e for e in emails if not e.lower().endswith(('.png', '.jpg', '.gif', '.svg'))]
    
    for email in clean_emails:
        local, domain = email.rsplit('@', 1)
        if not any(x in local.lower() for x in ['noreply', 'no-reply', 'example', 'test']):
            return email
    
    return clean_emails[0] if clean_emails else None


def extract_phone(html_content: str, soup: BeautifulSoup) -> str:
    tel_links = []
    for a in soup.find_all('a', href=re.compile(r'^tel:')):
        href = a.get('href', '')
        if href:
            tel_links.append(href.replace('tel:', '').strip())
    
    text_phones = re.findall(PHONE_REGEX, html_content)
    all_phones = tel_links + text_phones
    valid_phones = [p.strip() for p in all_phones if len(re.sub(r'\D', '', p)) >= 10]
    
    return valid_phones[0] if valid_phones else None
