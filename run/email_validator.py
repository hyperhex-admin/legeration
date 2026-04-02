import logging
import re
import dns.resolver

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%H:%M:%S'
)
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
    r'\.png$', r'\.jpg$', r'\.gif$', r'\.svg$',
]

SYNTAX_REGEX = re.compile(
    r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
)

def is_syntax_valid(email):
    if not email or email == "Not Found":
        return False, "Missing or not found"
    if not SYNTAX_REGEX.match(email):
        return False, "Invalid syntax"
    return True, None

def is_disposable(email):
    domain = email.split('@')[-1].lower()
    if domain in DISPOSABLE_DOMAINS:
        return True
    for disposable in DISPOSABLE_DOMAINS:
        if domain.endswith(f'.{disposable}') or disposable in domain:
            return True
    return False

def is_junk_pattern(email):
    email_lower = email.lower()
    for pattern in JUNK_PATTERNS:
        if re.search(pattern, email_lower):
            return True
    return False

def has_mx_record(domain):
    try:
        mx_records = dns.resolver.resolve(domain, 'MX')
        return len(mx_records) > 0
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers):
        return False
    except Exception:
        return False

def is_role_based(email):
    role_accounts = {'info', 'noreply', 'no-reply', 'donotreply', 'contact', 
                     'support', 'sales', 'hello', 'admin', 'webmaster', 'postmaster',
                     'abuse', 'office', 'team', 'mail', 'office', 'accounts'}
    local_part = email.split('@')[0].lower()
    return local_part in role_accounts

def validate_email(email):
    result = {
        "valid": False,
        "syntax_valid": False,
        "is_disposable": False,
        "is_junk_pattern": False,
        "has_mx": False,
        "is_role_based": False,
        "reasoning": ""
    }
    
    syntax_ok, syntax_msg = is_syntax_valid(email)
    if not syntax_ok:
        result["reasoning"] = syntax_msg
        return result
    
    result["syntax_valid"] = True
    domain = email.split('@')[-1].lower()
    
    if is_disposable(email):
        result["is_disposable"] = True
        result["reasoning"] = "Disposable email domain"
        return result
    
    if is_junk_pattern(email):
        result["is_junk_pattern"] = True
        result["reasoning"] = "Junk/common pattern detected"
        return result
    
    if is_role_based(email):
        result["is_role_based"] = True
    
    result["has_mx"] = has_mx_record(domain)
    if not result["has_mx"]:
        result["reasoning"] = "No MX records - domain may not accept email"
        return result
    
    result["valid"] = True
    if result["is_role_based"]:
        result["reasoning"] = "Valid email but role-based account"
    else:
        result["reasoning"] = "Valid business email"
    
    return result

def validate_email_simple(email):
    result = validate_email(email)
    return result["valid"]
