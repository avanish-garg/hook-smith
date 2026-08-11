import re
import hashlib
from typing import Dict, Any, Tuple
from app.models.lead import EnrichmentInput, EnrichmentOutput

# Curated reference lists for industries and company sizes
INDUSTRIES = [
    "Software & SaaS",
    "Financial Services",
    "Healthcare & Biotech",
    "E-Commerce & Retail",
    "Education & EdTech",
    "Marketing & Advertising",
    "Manufacturing",
    "Consulting",
]

SIZES = [
    "1-10",
    "11-50",
    "51-200",
    "201-500",
    "501-1000",
    "1000-5000",
    "5000+",
]

# Database of famous companies for precise enrichment lookup
COMPANY_DB = {
    "acme inc": ("https://linkedin.com/company/acme-inc", "51-200", "Software & SaaS"),
    "google": ("https://linkedin.com/company/google", "5000+", "Software & SaaS"),
    "microsoft": ("https://linkedin.com/company/microsoft", "5000+", "Software & SaaS"),
    "apple": ("https://linkedin.com/company/apple", "5000+", "Consumer Electronics"),
    "stripe": ("https://linkedin.com/company/stripe", "1000-5000", "Financial Services"),
    "salesforce": ("https://linkedin.com/company/salesforce", "5000+", "Software & SaaS"),
    "amazon": ("https://linkedin.com/company/amazon", "5000+", "E-Commerce & Retail"),
    "netflix": ("https://linkedin.com/company/netflix", "1000-5000", "Entertainment & Media"),
    "tesla": ("https://linkedin.com/company/tesla", "5000+", "Automotive"),
    "northline labs": ("https://linkedin.com/company/northline-labs", "11-50", "Artificial Intelligence"),
}

# Domains that represent generic/free email providers
FREE_EMAIL_DOMAINS = {
    "gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com",
    "aol.com", "zoho.com", "protonmail.com", "mail.com", "gmx.com"
}


def parse_email(email: str) -> Tuple[str, str]:
    """Parses email and returns (username, domain)."""
    parts = email.lower().split("@")
    if len(parts) == 2:
        return parts[0], parts[1]
    return "", ""


def generate_deterministic_index(input_str: str, max_val: int) -> int:
    """Generates a deterministic integer index based on md5 hash of the input string."""
    hash_val = hashlib.md5(input_str.lower().encode("utf-8")).hexdigest()
    return int(hash_val, 16) % max_val


def enrich_lead_data(lead: EnrichmentInput) -> EnrichmentOutput:
    """
    Enriches the incoming lead information by:
    1. Looking up exact match in reference DB (company name or business domain)
    2. Analyzing email domain type (personal vs business)
    3. Generating deterministic heuristic metrics (linkedin profile, industry, size) for unknown domains.
    """
    name = lead.name.strip()
    email = lead.email.strip().lower()
    company = lead.company.strip()

    # Convert names for case-insensitive matching
    company_clean = company.lower()
    company_slug = re.sub(r'[^a-z0-9]', '-', company_clean).strip('-')
    username, domain = parse_email(email)

    # 1. Check exact match in COMPANY_DB
    # Match by clean company name
    if company_clean in COMPANY_DB:
        linkedin_url, size, industry = COMPANY_DB[company_clean]
        return EnrichmentOutput(linkedin_url=linkedin_url, company_size=size, industry=industry)
    
    # Match by key substring in company name
    for key, val in COMPANY_DB.items():
        if key in company_clean or company_clean in key:
            return EnrichmentOutput(linkedin_url=val[0], company_size=val[1], industry=val[2])

    # Match by business domain
    if domain not in FREE_EMAIL_DOMAINS:
        domain_name = domain.split(".")[0]
        if domain_name in COMPANY_DB:
            return EnrichmentOutput(
                linkedin_url=COMPANY_DB[domain_name][0],
                company_size=COMPANY_DB[domain_name][1],
                industry=COMPANY_DB[domain_name][2]
            )

    # 2. Heuristics fallback (Deterministic Generation)
    # Determine domain classification
    if domain in FREE_EMAIL_DOMAINS:
        # Generic lead - generate person profile url
        name_slug = re.sub(r'[^a-z0-9]', '-', name.lower()).strip('-')
        linkedin_url = f"https://linkedin.com/in/{name_slug}-{company_slug}"
        # Heuristically infer size and industry using the company name hash
        size_idx = generate_deterministic_index(company, len(SIZES))
        ind_idx = generate_deterministic_index(company, len(INDUSTRIES))
        size = SIZES[size_idx]
        industry = INDUSTRIES[ind_idx]
    else:
        # Business lead - generate company profile url
        linkedin_url = f"https://linkedin.com/company/{company_slug}"
        
        # Check domain extension suffix
        if domain.endswith(".edu"):
            industry = "Education & EdTech"
            size_idx = generate_deterministic_index(domain, len(SIZES))
            size = SIZES[size_idx]
        elif domain.endswith(".gov"):
            industry = "Government Administration"
            size = "5000+"
        elif domain.endswith(".org"):
            industry = "Non-Profit Organization"
            size_idx = generate_deterministic_index(domain, len(SIZES))
            size = SIZES[size_idx]
        else:
            # Deterministic business profile mapping
            size_idx = generate_deterministic_index(domain, len(SIZES))
            ind_idx = generate_deterministic_index(domain, len(INDUSTRIES))
            size = SIZES[size_idx]
            industry = INDUSTRIES[ind_idx]

    return EnrichmentOutput(
        linkedin_url=linkedin_url,
        company_size=size,
        industry=industry
    )
