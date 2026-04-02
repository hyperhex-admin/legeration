import frappe
import logging
from typing import Dict, Optional, List
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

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


def extract_specialty(url: str, description: str = None) -> str:
    text_to_search = (url + " " + (description or "")).lower()
    
    for specialty, keywords in SPECIALTY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text_to_search:
                return specialty
    
    return "Manufacturing"


def get_company_from_url(url: str) -> str:
    try:
        domain = urlparse(url).netloc
        name = domain.replace('www.', '').split('.')[0]
        name = name.replace('-', ' ').replace('_', ' ').title()
        return name
    except:
        return None


def create_lead(contact_data: Dict, auto_commit: bool = True) -> Optional[Dict]:
    try:
        email = contact_data.get('email')
        url = contact_data.get('url')
        company_name = contact_data.get('company_name') or get_company_from_url(url)
        description = contact_data.get('description')
        specialty = extract_specialty(url, description)
        
        existing = frappe.get_all("Lead", 
            filters={"email_id": email} if email else {"company_name": company_name},
            fields=["name"]
        )
        if existing:
            logger.info(f"Lead already exists: {existing[0].name}")
            return {"success": False, "reason": "Lead already exists", "lead_name": existing[0].name}
        
        lead = frappe.get_doc({
            "doctype": "Lead",
            "lead_name": company_name or email.split('@')[0] if email else "Unknown",
            "company_name": company_name,
            "email_id": email,
            "phone": contact_data.get('phone'),
            "source": get_lead_source(),
            "type": "External",
            "company": get_default_company(),
            "website": url,
            "lead_owner": frappe.session.user,
            "notes": build_notes(contact_data, specialty)
        })
        
        lead.insert()
        
        if auto_commit:
            frappe.db.commit()
        
        logger.info(f"Created lead: {lead.name} - {lead.lead_name}")
        
        return {
            "success": True,
            "lead_name": lead.name,
            "lead_id": lead.name,
            "company_name": lead.company_name,
            "specialty": specialty
        }
        
    except Exception as e:
        logger.error(f"Error creating lead: {e}")
        frappe.db.rollback()
        return {"success": False, "reason": str(e)}


def build_notes(contact_data: Dict, specialty: str) -> str:
    notes = []
    
    notes.append(f"**Specialty:** {specialty}")
    notes.append(f"**Source URL:** {contact_data.get('url')}")
    
    if contact_data.get('description'):
        notes.append(f"\n**Description from website:**\n{contact_data['description'][:500]}")
    
    validation_reasons = []
    if contact_data.get('email_valid'):
        validation_reasons.append("Email validated (MX record verified)")
    if contact_data.get('email_invalid_reason'):
        validation_reasons.append(f"Email issue: {contact_data['email_invalid_reason']}")
    if contact_data.get('phone_valid'):
        validation_reasons.append("Phone number found")
    
    if validation_reasons:
        notes.append(f"\n**Validation:**\n- " + "\n- ".join(validation_reasons))
    
    return "\n\n".join(notes)


def get_lead_source() -> str:
    try:
        config = frappe.get_doc("Lead Generation Config", "Lead Generation Config")
        if config.lead_source:
            return config.lead_source
    except:
        pass
    
    try:
        sources = frappe.get_all("Lead Source", filters={"name": "Lead Generation"})
        if sources:
            return "Lead Generation"
        
        lead_source = frappe.get_doc({
            "doctype": "Lead Source",
            "source_name": "Lead Generation"
        })
        lead_source.insert()
        frappe.db.commit()
        return "Lead Generation"
    except:
        return None


def get_default_company() -> str:
    try:
        config = frappe.get_doc("Lead Generation Config", "Lead Generation Config")
        if config.company:
            return config.company
    except:
        pass
    
    try:
        companies = frappe.get_all("Company", fields=["name"])
        if companies:
            return companies[0].name
    except:
        pass
    
    return None


def create_multiple_leads(contacts: List[Dict], auto_commit: bool = True) -> Dict:
    results = {
        "total": len(contacts),
        "created": 0,
        "skipped": 0,
        "failed": 0,
        "leads": []
    }
    
    for contact in contacts:
        if not contact.get('email_valid') and not contact.get('phone'):
            results["skipped"] += 1
            continue
        
        result = create_lead(contact, auto_commit=False)
        
        if result and result.get("success"):
            results["created"] += 1
            results["leads"].append(result)
        else:
            if result and result.get("reason") == "Lead already exists":
                results["skipped"] += 1
            else:
                results["failed"] += 1
    
    if auto_commit and (results["created"] > 0 or results["failed"] > 0):
        frappe.db.commit()
    
    return results
