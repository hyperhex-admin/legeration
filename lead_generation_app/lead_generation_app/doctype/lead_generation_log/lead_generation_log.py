import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime
import json

class LeadGenerationLog(Document):
    def validate(self):
        if self.status == "Processing" and not self.started_at:
            self.started_at = now_datetime()

    def on_update(self):
        if self.status == "Completed" and not self.completed_at:
            self.completed_at = now_datetime()

    def mark_completed(self):
        self.status = "Completed"
        self.completed_at = now_datetime()
        self.save()

    def mark_failed(self, error_message):
        self.status = "Failed"
        self.error_message = error_message
        self.completed_at = now_datetime()
        self.save()

    def get_details(self):
        if self.details:
            try:
                return json.loads(self.details)
            except:
                return []
        return []

    def get_success_rate(self):
        if self.sites_processed and self.sites_processed > 0:
            return round((self.leads_created / self.sites_processed) * 100, 1)
        return 0
