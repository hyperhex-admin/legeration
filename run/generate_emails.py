import logging
import pandas as pd
import os
import re
from llama_cpp import Llama

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

MODEL_PATH = "/home/harsh/codes/marketing/models/qwen2.5-3b-instruct-q5_k_m.gguf"
INPUT_CSV = "processed_leads.csv"
OUTPUT_CSV = "draft_emails.csv"

def create_email_drafter(llm_instance):
    def draft(company_name, specialty, template):
        system_prompt = "You are a professional business development associate. Your task is to draft personalized outreach emails based on a template."
        
        formatted_template = template.format(company_name=company_name, specialty=specialty)
        
        user_prompt = f"""
Draft a personalized email for a company called '{company_name}' that specializes in '{specialty}'.
Use the following template but ensure the tone is professional and the specialty is integrated naturally.

TEMPLATE:
{formatted_template}

Respond with the email subject and body in this exact format:
SUBJECT: [Your Subject Line]
BODY: [Your Email Body]
"""
        
        response = llm_instance.create_chat_completion(
            messages=[
                {"role": "system", "content": system_prompt},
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
    
    return draft

def extract_company_name_from_url(url):
    try:
        domain = url.split('//')[-1].split('/')[0]
        name = domain.replace('www.', '').split('.')[0]
        return name.title()
    except:
        return "Your Team"

def process_lead_to_draft(row, draft_fn, template):
    company_name = extract_company_name_from_url(str(row["Company URL"]))
    specialty = str(row["Specialty"])
    
    draft_result = draft_fn(company_name, specialty, template)
    
    return {
        "To": row["Original Email"],
        "Subject": draft_result["Subject"],
        "Body": draft_result["Body"],
        "Company": company_name
    }

MAIN_TEMPLATE = """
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

def main():
    if not os.path.exists(INPUT_CSV):
        logger.error(f"Input file not found: {INPUT_CSV}")
        return

    logger.info("Loading Qwen model...")
    llm = Llama(model_path=MODEL_PATH, n_ctx=2048, n_threads=4, verbose=False)
    email_drafter = create_email_drafter(llm)

    df = pd.read_csv(INPUT_CSV)
    df['Email Valid'] = df['Email Valid'].astype(str).str.lower() == 'true'
    valid_leads = df[df["Email Valid"] == True]
    
    logger.info(f"Found {len(valid_leads)} valid leads from {INPUT_CSV}")

    if valid_leads.empty:
        logger.warning("No valid leads found.")
        return

    draft_records = []
    for i, (_, row) in enumerate(valid_leads.iterrows()):
        logger.info(f"[{i+1}/{len(valid_leads)}] Generating: {row['Company URL']}")
        draft_record = process_lead_to_draft(row, email_drafter, MAIN_TEMPLATE)
        draft_records.append(draft_record)

    drafts_df = pd.DataFrame(draft_records)
    output_df = drafts_df[["To", "Subject", "Body"]]
    output_df.to_csv(OUTPUT_CSV, index=False)
    
    logger.info(f"Success - Saved {len(output_df)} drafts to {OUTPUT_CSV}")

if __name__ == "__main__":
    main()
