import frappe
from frappe.model.document import Document

class LeadGenerationConfig(Document):
    def validate(self):
        if not self.keywords:
            self.keywords = """precision engineering limited .co.uk
CNC machining limited .co.uk
metal fabrication limited .co.uk
engineering manufacturers limited .co.uk"""

    def on_update(self):
        frappe.publish_realtime("lead_generation_config_updated")

    def get_keywords(self):
        if self.keywords:
            return [k.strip() for k in self.keywords.split("\n") if k.strip()]
        return []

    def get_excluded_domains(self):
        default_excluded = [
            'google', 'youtube', 'facebook', 'twitter', 'linkedin', 'wikipedia',
            'sciencedirect', 'dnb.com', 'builtinlondon', 'thomasnet', 'yell.com',
            'hotfrog', 'companieslist.co.uk', 'company-information.service.gov.uk',
            'uktradeinfo.com', 'bidstat', 'aliexpress', 'qimtek', 'ebay', 'amazon',
            'etsy', 'shopify', 'wordpress', 'wix', 'squarespace', 'gov.uk'
        ]
        if self.excluded_domains:
            custom = [d.strip() for d in self.excluded_domains.split("\n") if d.strip()]
            return default_excluded + custom
        return default_excluded
