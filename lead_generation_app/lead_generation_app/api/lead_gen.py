import frappe
import frappe.utils
from frappe import _
import json
import time

from lead_generation_app.services import discover, scraper, validator, lead_creator


@frappe.whitelist()
def trigger_lead_generation(batch_size: int = 10, create_leads: bool = True) -> dict:
    """
    API endpoint to manually trigger lead generation.
    
    Args:
        batch_size: Number of leads to discover
        create_leads: Whether to create Lead documents in ERPNext
    
    Returns:
        dict with status, counts, and details
    """
    frappe.has_permission("Lead Generation Log", "write", throw=True)
    
    start_time = frappe.utils.now()
    
    log = frappe.get_doc({
        "doctype": "Lead Generation Log",
        "status": "Processing",
        "batch_size": batch_size,
        "started_at": start_time,
        "triggered_by": frappe.session.user
    })
    log.insert()
    frappe.db.commit()
    
    try:
        config = frappe.get_doc("Lead Generation Config", "Lead Generation Config")
        validate_emails = config.validate_emails if config else True
        
        sites = discover.discover_sites(batch_size)
        
        log.sites_discovered = len(sites)
        log.save()
        frappe.db.commit()
        
        contacts = []
        valid_contacts = []
        
        for i, url in enumerate(sites):
            try:
                contact = scraper.scrape_contact(url)
                contact['url'] = url
                contacts.append(contact)
                
                if contact.get('success'):
                    validation = validator.validate_contact(
                        contact.get('email'),
                        contact.get('phone'),
                        validate_emails
                    )
                    contact['email_valid'] = validation['email_valid']
                    contact['phone_valid'] = validation['phone_valid']
                    contact['validation_reasons'] = validation['reasons']
                    
                    if validation['overall_valid']:
                        valid_contacts.append(contact)
                
                log.sites_processed = i + 1
                log.save()
                
                if (i + 1) % 5 == 0:
                    frappe.db.commit()
                
                time.sleep(1)
                
            except Exception as e:
                frappe.log_error(f"Error processing {url}: {e}")
        
        leads_created = []
        if create_leads and valid_contacts:
            result = lead_creator.create_multiple_leads(valid_contacts, auto_commit=True)
            log.leads_created = result['created']
            leads_created = result['leads']
        else:
            log.leads_created = 0
        
        log.invalid_contacts = len(contacts) - len(valid_contacts)
        log.status = "Completed"
        log.completed_at = frappe.utils.now()
        log.details = json.dumps(contacts, default=str)
        log.save()
        frappe.db.commit()
        
        return {
            "success": True,
            "log_name": log.name,
            "sites_discovered": log.sites_discovered,
            "sites_processed": log.sites_processed,
            "valid_contacts": len(valid_contacts),
            "leads_created": log.leads_created,
            "invalid_contacts": log.invalid_contacts,
            "contacts": valid_contacts if not create_leads else None,
            "leads": leads_created if create_leads else None
        }
        
    except Exception as e:
        log.status = "Failed"
        log.error_message = str(e)
        log.completed_at = frappe.utils.now()
        log.save()
        frappe.db.commit()
        frappe.log_error(f"Lead generation failed: {e}")
        
        return {
            "success": False,
            "error": str(e),
            "log_name": log.name
        }


@frappe.whitelist()
def get_lead_generation_logs(limit: int = 10) -> list:
    """Get recent lead generation logs."""
    logs = frappe.get_all(
        "Lead Generation Log",
        fields=["name", "status", "sites_discovered", "sites_processed", 
                "leads_created", "invalid_contacts", "started_at", "completed_at", "triggered_by"],
        order_by="started_at desc",
        limit=limit
    )
    return logs


@frappe.whitelist()
def get_pending_contacts() -> list:
    """Get valid contacts that haven't been converted to leads yet."""
    try:
        config = frappe.get_doc("Lead Generation Config", "Lead Generation Config")
        validate_emails = config.validate_emails if config else True
    except:
        validate_emails = True
    
    batch_size = config.batch_size if config else 10
    
    sites = discover.discover_sites(batch_size)
    contacts = []
    
    for url in sites:
        contact = scraper.scrape_contact(url)
        contact['url'] = url
        
        if contact.get('success'):
            validation = validator.validate_contact(
                contact.get('email'),
                contact.get('phone'),
                validate_emails
            )
            contact['email_valid'] = validation['email_valid']
            contact['phone_valid'] = validation['phone_valid']
            contact['validation_reasons'] = validation['reasons']
            
            if validation['overall_valid']:
                specialty = lead_creator.extract_specialty(url, contact.get('description'))
                contact['specialty'] = specialty
                contacts.append(contact)
    
    return contacts


@frappe.whitelist()
def create_lead_from_contact(contact: dict) -> dict:
    """Create a single lead from a contact dict."""
    frappe.has_permission("Lead", "write", throw=True)
    return lead_creator.create_lead(contact)


@frappe.whitelist()
def get_config() -> dict:
    """Get current lead generation config."""
    try:
        config = frappe.get_doc("Lead Generation Config", "Lead Generation Config")
        return {
            "name": config.name,
            "enabled": config.enabled,
            "keywords": config.keywords,
            "batch_size": config.batch_size,
            "validate_emails": config.validate_emails,
            "auto_create_leads": config.auto_create_leads,
            "max_daily_leads": config.max_daily_leads
        }
    except:
        return None


@frappe.whitelist()
def update_config(config_data: dict) -> dict:
    """Update lead generation config."""
    frappe.has_permission("Lead Generation Config", "write", throw=True)
    
    try:
        config = frappe.get_doc("Lead Generation Config", "Lead Generation Config")
        config.update(config_data)
        config.save()
        frappe.db.commit()
        return {"success": True, "message": "Config updated"}
    except Exception as e:
        return {"success": False, "error": str(e)}
