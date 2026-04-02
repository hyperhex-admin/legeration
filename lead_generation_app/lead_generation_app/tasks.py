import frappe
import json
import logging
from datetime import datetime, timedelta

from lead_generation_app.services import discover, scraper, validator, lead_creator

logger = logging.getLogger(__name__)


def run_lead_generation(batch_size: int = None):
    """
    Main function to run lead generation.
    Called by scheduler or manually.
    """
    try:
        config = frappe.get_doc("Lead Generation Config", "Lead Generation Config")
        
        if not config.enabled:
            logger.info("Lead generation is disabled in config")
            return
        
        if not batch_size:
            batch_size = config.batch_size
        
        validate_emails = config.validate_emails
        auto_create = config.auto_create_leads
        
        if auto_create and config.max_daily_leads:
            today_count = get_today_lead_count()
            if today_count >= config.max_daily_leads:
                logger.info(f"Max daily leads reached ({today_count}/{config.max_daily_leads})")
                return
            batch_size = min(batch_size, config.max_daily_leads - today_count)
        
        sites = discover.discover_sites(batch_size)
        
        valid_contacts = []
        for url in sites:
            try:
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
                    
                    if validation['overall_valid']:
                        contact['specialty'] = lead_creator.extract_specialty(
                            url, contact.get('description')
                        )
                        valid_contacts.append(contact)
                        
            except Exception as e:
                logger.error(f"Error processing {url}: {e}")
        
        if auto_create and valid_contacts:
            lead_creator.create_multiple_leads(valid_contacts)
            logger.info(f"Created {len(valid_contacts)} leads")
        
        create_log_entry(
            sites_discovered=len(sites),
            sites_processed=len(sites),
            leads_created=len(valid_contacts) if auto_create else 0,
            contacts_found=valid_contacts,
            auto_run=True
        )
        
    except Exception as e:
        logger.error(f"Lead generation error: {e}")
        frappe.log_error(f"Lead generation failed: {e}")


def get_today_lead_count() -> int:
    today = frappe.utils.today()
    count = frappe.db.count("Lead", {
        "creation": [">=", today],
        "source": ["in", ["Lead Generation", None]]
    })
    return count


def create_log_entry(sites_discovered: int, sites_processed: int, 
                     leads_created: int, contacts_found: list = None, 
                     auto_run: bool = False):
    try:
        log = frappe.get_doc({
            "doctype": "Lead Generation Log",
            "status": "Completed",
            "sites_discovered": sites_discovered,
            "sites_processed": sites_processed,
            "leads_created": leads_created,
            "invalid_contacts": sites_processed - len(contacts_found) if contacts_found else 0,
            "started_at": frappe.utils.now(),
            "completed_at": frappe.utils.now(),
            "details": json.dumps(contacts_found, default=str) if contacts_found else None
        })
        log.insert()
        frappe.db.commit()
    except Exception as e:
        logger.error(f"Failed to create log entry: {e}")


def daily_lead_cleanup():
    """Daily cleanup task - archives old logs, etc."""
    try:
        retention_days = 30
        cutoff_date = frappe.utils.add_days(frappe.utils.today(), -retention_days)
        
        old_logs = frappe.get_all("Lead Generation Log", 
            filters={
                "creation": ["<", cutoff_date],
                "status": ["in", ["Completed", "Failed"]]
            },
            pluck="name"
        )
        
        for log_name in old_logs:
            try:
                frappe.delete_doc("Lead Generation Log", log_name)
            except:
                pass
        
        if old_logs:
            frappe.db.commit()
            logger.info(f"Cleaned up {len(old_logs)} old log entries")
            
    except Exception as e:
        logger.error(f"Cleanup error: {e}")


def on_lead_update(doc, method):
    """Called when a Lead is updated."""
    pass


def on_lead_created(doc, method):
    """Called when a Lead is created via this app."""
    if doc.source == "Lead Generation":
        logger.info(f"Lead created via Lead Generation App: {doc.name}")


def hourly_lead_check():
    """Hourly check - run auto lead generation if enabled."""
    try:
        config = frappe.get_doc("Lead Generation Config", "Lead Generation Config")
        
        if not config.enabled or not config.auto_create_leads:
            return
        
        run_lead_generation()
        
    except Exception as e:
        logger.error(f"Hourly lead check error: {e}")
