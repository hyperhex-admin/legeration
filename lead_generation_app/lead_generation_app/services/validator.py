import re
import dns.resolver
import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)

DISPOSABLE_DOMAINS = {
    'mailinator.com', 'guerrillamail.com', 'tempmail.com', '10minutemail.com',
    'throwaway.email', 'fakeinbox.com', 'trashmail.com', 'mailnesia.com',
    'getnada.com', 'temp-mail.org', 'yopmail.com', 'discard.email',
    'sharklasers.com', 'guerrillamail.info', 'grr.la', 'mailcatch.com',
    'maildrop.cc', 'mintemail.com', 'mohmal.com', 'tempr.email',
    'dispostable.com', 'mailinator2.com', 'spamgourmet.com', 'jetable.org',
    'mytrashmail.com', 'mailnull.com', 'spambox.us', 'tempinbox.com',
}

JUNK_PATTERNS = [
    r'^noreply@', r'^no-reply@', r'^donotreply@', r'^info@', r'^hello@',
    r'^contact@', r'^support@', r'^sales@', r'^webmaster@', r'^admin@',
    r'^test@', r'^example@', r'^sample@', r'^demo@',
]

SYNTAX_REGEX = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')

ROLE_ACCOUNTS = {
    'info', 'noreply', 'no-reply', 'donotreply', 'contact', 
    'support', 'sales', 'hello', 'admin', 'webmaster', 'postmaster',
    'abuse', 'office', 'team', 'mail', 'accounts'
}


def validate_email(email: Optional[str]) -> Dict:
    result = {
        "valid": False,
        "reason": None,
        "is_disposable": False,
        "is_junk_pattern": False,
        "has_mx": False,
        "is_role_based": False
    }
    
    if not email:
        result["reason"] = "No email provided"
        return result
    
    if not SYNTAX_REGEX.match(email):
        result["reason"] = "Invalid email syntax"
        return result
    
    domain = email.split('@')[-1].lower()
    
    if is_disposable_domain(domain):
        result["is_disposable"] = True
        result["reason"] = "Disposable email domain"
        return result
    
    if is_junk_pattern(email):
        result["is_junk_pattern"] = True
        result["reason"] = "Junk/common pattern"
        return result
    
    if is_role_based(email):
        result["is_role_based"] = True
    
    result["has_mx"] = has_mx_record(domain)
    if not result["has_mx"]:
        result["reason"] = "No MX records - domain may not accept email"
        return result
    
    result["valid"] = True
    if result["is_role_based"]:
        result["reason"] = "Valid but role-based account"
    else:
        result["reason"] = "Valid business email"
    
    return result


def is_disposable_domain(domain: str) -> bool:
    if domain in DISPOSABLE_DOMAINS:
        return True
    for disposable in DISPOSABLE_DOMAINS:
        if domain.endswith(f'.{disposable}') or disposable in domain:
            return True
    return False


def is_junk_pattern(email: str) -> bool:
    email_lower = email.lower()
    for pattern in JUNK_PATTERNS:
        if re.search(pattern, email_lower):
            return True
    return False


def is_role_based(email: str) -> bool:
    local_part = email.split('@')[0].lower()
    return local_part in ROLE_ACCOUNTS


def has_mx_record(domain: str) -> bool:
    try:
        mx_records = dns.resolver.resolve(domain, 'MX')
        return len(mx_records) > 0
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers):
        return False
    except Exception:
        return False


def validate_phone(phone: Optional[str]) -> Dict:
    result = {
        "valid": False,
        "reason": None
    }
    
    if not phone:
        result["reason"] = "No phone provided"
        return result
    
    digits = re.sub(r'\D', '', phone)
    
    if len(digits) < 10:
        result["reason"] = "Phone number too short"
        return result
    
    if len(digits) > 15:
        result["reason"] = "Phone number too long"
        return result
    
    result["valid"] = True
    result["reason"] = "Valid phone number"
    return result


def validate_contact(email: Optional[str], phone: Optional[str], validate_emails: bool = True) -> Dict:
    result = {
        "email_valid": False,
        "phone_valid": False,
        "overall_valid": False,
        "reasons": []
    }
    
    if validate_emails and email:
        email_result = validate_email(email)
        result["email_valid"] = email_result["valid"]
        if email_result["reason"]:
            result["reasons"].append(f"Email: {email_result['reason']}")
    
    if phone:
        phone_result = validate_phone(phone)
        result["phone_valid"] = phone_result["valid"]
        if phone_result["reason"]:
            result["reasons"].append(f"Phone: {phone_result['reason']}")
    
    result["overall_valid"] = result["email_valid"] or result["phone_valid"]
    
    return result
