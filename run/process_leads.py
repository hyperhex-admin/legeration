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

INPUT_CSV = "manufacturing_contacts.csv"
OUTPUT_CSV = "processed_leads.csv"

def extract_company_specialty(url):
    url_lower = url.lower()
    
    specialty_keywords = {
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
    
    for specialty, keywords in specialty_keywords.items():
        for keyword in keywords:
            if keyword in url_lower:
                return specialty
    
    return "Manufacturing"

def analyze_lead(url, email, phone):
    from email_validator import validate_email
    
    email_result = validate_email(email)
    
    phone_digits = re.sub(r'\D', '', phone)
    phone_valid = len(phone_digits) >= 10 if phone != "Not Found" else False
    
    specialty = extract_company_specialty(url)
    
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

def main():
    if not os.path.exists(INPUT_CSV):
        logger.error(f"Input file not found: {INPUT_CSV}")
        return

    df = pd.read_csv(INPUT_CSV)
    logger.info(f"Loaded {len(df)} leads from {INPUT_CSV}")
    
    if os.path.exists(OUTPUT_CSV):
        processed_df = pd.read_csv(OUTPUT_CSV)
        processed_urls = set(processed_df["Company URL"].tolist())
        logger.info(f"Resuming from {len(processed_urls)} previously processed leads")
    else:
        processed_df = pd.DataFrame()
        processed_urls = set()

    new_rows = []
    
    to_process = df[~df["Company URL"].isin(list(processed_urls))]
    
    if to_process.empty:
        logger.warning("No new leads to process.")
        return

    logger.info(f"Processing {len(to_process)} new leads")
    
    for i, (_, row) in enumerate(to_process.iterrows()):
        url = str(row["Company URL"])
        email = str(row["Email"])
        phone = str(row["Phone"])
        
        logger.debug(f"[{i+1}/{len(to_process)}] Analyzing: {url}")
        analysis = analyze_lead(url, email, phone)
        
        new_row = {
            "Company URL": url,
            "Original Email": email,
            "Original Phone": phone,
            "Email Valid": analysis.get("email_valid", False),
            "Phone Valid": analysis.get("phone_valid", False),
            "Specialty": analysis.get("specialty", "Unknown"),
            "Reasoning": analysis.get("reasoning", "")
        }
        new_rows.append(new_row)
        
        if (i + 1) % 5 == 0:
            temp_df = pd.DataFrame(new_rows)
            combined_df = pd.concat([processed_df, temp_df], ignore_index=True)
            combined_df.to_csv(OUTPUT_CSV, index=False)
            logger.info(f"Progress saved: {i+1}/{len(to_process)}")

    new_results_df = pd.DataFrame(new_rows)
    final_df = pd.concat([processed_df, new_results_df], ignore_index=True)
    final_df.to_csv(OUTPUT_CSV, index=False)
    
    valid_leads = final_df[final_df["Email Valid"] | final_df["Phone Valid"]]
    logger.info(f"Complete - Total: {len(final_df)}, Valid: {len(valid_leads)}")

if __name__ == "__main__":
    main()
