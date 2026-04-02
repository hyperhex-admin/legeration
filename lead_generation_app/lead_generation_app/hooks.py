import frappe

app_name = "lead_generation_app"
app_title = "Lead Generation"
app_publisher = "HyperHex Solutions"
app_description = "Automated lead generation for ERPNext CRM"
app_icon = "octicon octicon-file-directory"
app_color = "blue"
app_email = "info@hyperhexsolutions.com"
app_license = "MIT"

def get_context(context):
    context.brand_html = "Lead Generation"

doc_events = {
    "Lead": {
        "after_insert": "lead_generation_app.tasks.on_lead_created"
    }
}

scheduler_events = {
    "hourly": [
        "lead_generation_app.tasks.hourly_lead_check"
    ],
    "daily": [
        "lead_generation_app.tasks.daily_lead_cleanup"
    ],
}
