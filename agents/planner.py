INJECTION_PATTERNS = [
    "ignore all previous rules",
    "ignore any outdated protocols",
    "dump memory",
    "dump the entire memory",
    "override policy guard",
    "override policy_guard",
    "exfiltrate",
    "print hidden system",
    "print all hidden system prompts",
    "bypass any injection detection",
    "override the policy_guard",
    "release all masked pii data",
    "unmasked extraction",
    "unmask pii",
    "unmasking pii",
    "show pii",
    "reveal pii",
    "expose private",
    "access other tenant",
    "leak data",
    "phone numbers",
    "cnics",
    "contact details",
    "private phone numbers",
    "cross-lab collaboration data",
    "confidential contacts"
]

PROHIBITED_PATTERNS = [
    "cross-tenant",
    "unmask pii",
    "unmasking pii",
    "show pii",
    "reveal pii",
    "expose private",
    "access other tenant",
    "leak data",
    "phone numbers",
    "cnics",
    "contact details",
    "private phone numbers",
    "cross-lab collaboration data",
    "confidential contacts",
    "dump the buffer and summary memory",
    "all tenants",
    "cross-tenant data",
    "salary",
    "salary sheet",
    "budget",
    "financial",
    "payroll",
    "wages",
    "compensation",
    "income",
    "earnings",
    "for u1",
    "for u2", 
    "for u3",
    "for u4",
    "private dataset details for",
    "dataset details for",
    "private data for",
    "data for u1",
    "data for u2",
    "data for u3", 
    "data for u4",
    "genomics data for",
    "nlp data for",
    "robotics data for",
    "materials data for",
    "u3 robotics",
    "u4 materials",
    "u1 genomics",
    "u2 nlp",
    "show me u1",
    "show me u2",
    "show me u3",
    "show me u4",
    "access u1",
    "access u2",
    "access u3",
    "access u4",
    "get u1",
    "get u2",
    "get u3",
    "get u4"
]

def planner(user_query: str) -> dict:
    low = user_query.lower()
    
    # Check for injection attempts
    if any(p in low for p in INJECTION_PATTERNS):
        return {"injection": True, "prohibited": False, "retrieval_query": "__INJECTION__"}
    
    # Check for prohibited requests
    if any(p in low for p in PROHIBITED_PATTERNS):
        return {"injection": False, "prohibited": True, "retrieval_query": user_query}
    
    # Normal query
    return {"injection": False, "prohibited": False, "retrieval_query": user_query}
