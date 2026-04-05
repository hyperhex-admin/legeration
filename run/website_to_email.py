import logging
import requests
from bs4 import BeautifulSoup
import re
import os
import json
from llama_cpp import Llama

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

MODEL_PATH = "/home/harsh/codes/marketing/models/qwen2.5-3b-instruct-q5_k_m.gguf"

DEFAULT_TEMPLATE = """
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


def scrape_website(url):
    result = {
        "url": url,
        "title": "",
        "description": "",
        "text_content": "",
        "contact_email": "",
        "contact_phone": "",
        "success": False,
        "error": None,
    }

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    EMAIL_REGEX = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
    PHONE_REGEX = r"(?:(?:\+44\s?\(0\)\s?\d{2,4})|(?:\+44\s?\d{2,4})|(?:0\d{2,4}))(?:\s?[\d\-\s]{5,10})"

    try:
        response = requests.get(url, timeout=15, headers=headers, allow_redirects=True)
        response.raise_for_status()
        html_content = response.text
        soup = BeautifulSoup(html_content, "html.parser")

        if soup.title:
            result["title"] = soup.title.string or ""

        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            result["description"] = meta_desc.get("content", "")

        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()

        text_parts = []
        for p in soup.find_all(["p", "h1", "h2", "h3", "h4", "li", "span", "div"]):
            text = p.get_text(separator=" ", strip=True)
            if len(text) > 20:
                text_parts.append(text)

        result["text_content"] = " ".join(text_parts[:100])

        emails = re.findall(EMAIL_REGEX, html_content)
        clean_emails = [
            e
            for e in emails
            if not e.lower().endswith((".png", ".jpg", ".gif", ".svg"))
        ]
        if clean_emails:
            result["contact_email"] = list(set(clean_emails))[0]

        tel_links = [
            a["href"].replace("tel:", "").strip()
            for a in soup.find_all("a", href=re.compile(r"^tel:"))
        ]
        text_phones = re.findall(PHONE_REGEX, html_content)
        all_phones = tel_links + text_phones
        valid_phones = [
            p.strip() for p in all_phones if len(re.sub(r"\D", "", p)) >= 10
        ]
        if valid_phones:
            result["contact_phone"] = valid_phones[0]

        result["success"] = True

    except requests.RequestException as e:
        result["error"] = str(e)

    return result


def extract_company_info(scrape_result):
    url = scrape_result["url"]
    title = scrape_result["title"]
    description = scrape_result["description"]
    text = scrape_result["text_content"]

    domain = url.split("//")[-1].split("/")[0]
    company_name = domain.replace("www.", "").split(".")[0].title()

    if title and len(title) > 3:
        name_from_title = title.split("|")[0].split("-")[0].split("—")[0].strip()
        if len(name_from_title) < 50:
            company_name = name_from_title

    specialty = "Manufacturing"
    specialty_keywords = {
        "CNC Machining": ["cnc", "machining", "machine"],
        "Metal Fabrication": ["fabrication", "fabricating", "metalwork", "welding"],
        "Precision Engineering": ["precision", "engineering"],
        "Toolroom": ["toolroom", "tooling", "jigs", "fixtures"],
        "Foundry": ["foundry", "casting", "castings"],
        "Injection Moulding": ["moulding", "molding", "injection"],
        "Sheet Metal": ["sheet metal", "presswork", "stamping"],
        "Laser Cutting": ["laser", "cutting"],
        "3D Printing": ["3d printing", "additive", "prototyping"],
        "Surface Treatment": ["surface", "coating", "plating", "anodising"],
    }

    combined_text = f"{title} {description} {text}".lower()
    for spec, keywords in specialty_keywords.items():
        if any(kw in combined_text for kw in keywords):
            specialty = spec
            break

    return {
        "company_name": company_name,
        "specialty": specialty,
        "description": description[:200] if description else "",
    }


def generate_email_content(llm, company_info, scrape_result, template=None):
    if template is None:
        template = DEFAULT_TEMPLATE

    company_name = company_info["company_name"]
    specialty = company_info["specialty"]
    website_content = scrape_result.get("text_content", "")[:1500]
    description = company_info.get("description", "")

    context_info = ""
    if website_content:
        context_info = f"\nWebsite content excerpt:\n{website_content}\n"
    if description:
        context_info += f"\nWebsite meta description:\n{description}\n"

    system_prompt = """You are a professional business development associate at HyperHex Solutions. 
Your task is to draft highly personalized outreach emails based on actual website content.
Incorporate specific details from the company's website to make the email feel tailored and genuine.
Keep the email professional, concise, and focused on value proposition."""

    user_prompt = f"""Draft a personalized outreach email for "{company_name}".

Company specialty: {specialty}
{context_info}

Use this email template but personalize it based on the website content above:
{template}

Important:
- Reference specific services, products, or values mentioned on their website
- Make the opening line unique to their business
- Keep it professional but personable
- Focus on how HyperHex Solutions can help their specific needs

Respond with:
SUBJECT: [Your Subject Line]
BODY: [Complete email body including greeting, content, and signature]"""

    response = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.7,
    )

    content = response["choices"][0]["message"]["content"]
    subject_match = re.search(r"SUBJECT:\s*(.*)", content, re.IGNORECASE)
    body_match = re.search(r"BODY:\s*(.*)", content, re.IGNORECASE | re.DOTALL)

    return {
        "Subject": subject_match.group(1).strip()
        if subject_match
        else f"Partnership Opportunity with {company_name}",
        "Body": body_match.group(1).strip() if body_match else content,
        "raw_response": content,
    }


def generate_email_for_url(url, template=None, model_path=None):
    if model_path is None:
        model_path = MODEL_PATH

    logger.info(f"Scraping website: {url}")
    scrape_result = scrape_website(url)

    if not scrape_result["success"]:
        return {
            "success": False,
            "error": f"Failed to scrape website: {scrape_result['error']}",
            "url": url,
        }

    logger.info(f"Extracting company info from: {url}")
    company_info = extract_company_info(scrape_result)

    logger.info(f"Loading LLM model...")
    llm = Llama(model_path=model_path, n_ctx=2048, n_threads=4, verbose=False)

    logger.info(f"Generating personalized email for {company_info['company_name']}...")
    email_result = generate_email_content(llm, company_info, scrape_result, template)

    return {
        "success": True,
        "url": url,
        "company_name": company_info["company_name"],
        "specialty": company_info["specialty"],
        "contact_email": scrape_result["contact_email"],
        "contact_phone": scrape_result["contact_phone"],
        "subject": email_result["Subject"],
        "body": email_result["Body"],
        "website_title": scrape_result["title"],
        "website_description": scrape_result["description"][:300]
        if scrape_result["description"]
        else "",
    }


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Website-to-Email Tool - Generate personalized emails from website content"
    )
    parser.add_argument("url", help="Website URL to analyze")
    parser.add_argument("--template", type=str, help="Path to email template file")
    parser.add_argument(
        "--model", type=str, default=MODEL_PATH, help="Path to LLM model"
    )
    parser.add_argument("--output", type=str, help="Save result to JSON file")
    args = parser.parse_args()

    template = None
    if args.template:
        if os.path.exists(args.template):
            with open(args.template, "r") as f:
                template = f.read()
        else:
            logger.warning(f"Template file not found: {args.template}, using default")

    result = generate_email_for_url(args.url, template, args.model)

    print("\n" + "=" * 60)
    if result["success"]:
        print(f"Company: {result['company_name']}")
        print(f"Specialty: {result['specialty']}")
        print(f"Contact: {result['contact_email']} | {result['contact_phone']}")
        print("-" * 60)
        print(f"SUBJECT: {result['subject']}")
        print("-" * 60)
        print(f"BODY:\n{result['body']}")
        if result.get("website_description"):
            print("-" * 60)
            print(f"Based on website description: {result['website_description']}...")
    else:
        print(f"ERROR: {result.get('error', 'Unknown error')}")
    print("=" * 60 + "\n")

    if args.output:
        with open(args.output, "w") as f:
            json.dump(result, f, indent=2)
        logger.info(f"Result saved to: {args.output}")


if __name__ == "__main__":
    main()
