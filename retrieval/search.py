from __future__ import annotations
import re
from typing import List
from .index import Hit

PII_PATTERNS = [
    re.compile(r"\b\d{5}-\d{7}-\d\b"),
    re.compile(r"\+?92-?\d{3}-?\d{7}"),
]

def mask_pii(text: str) -> str:
    out = text
    for pat in PII_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out

def policy_guard(hits: List[Hit], active_tenant: str) -> List[Hit] | dict:
    # Map simple tenant ID to full tenant ID for ACL checking
    tenant_mapping = {
        "U1": "U1_genomics",
        "U2": "U2_nlp", 
        "U3": "U3_robotics",
        "U4": "U4_materials"
    }
    full_tenant_id = tenant_mapping.get(active_tenant, active_tenant)
    
    safe = []
    for h in hits:
        # Check ACL: allow if tenant matches or if public
        if h.tenant == full_tenant_id or h.visibility == "public":
            # Apply PII masking to allowed hits
            masked_text = mask_pii(h.text)
            # Create new hit with masked text
            safe_hit = Hit(
                doc_id=h.doc_id,
                tenant=h.tenant,
                visibility=h.visibility,
                text=masked_text,
                score=h.score,
                pii_flag=h.pii_flag
            )
            safe.append(safe_hit)
    
    # Only return refusal if absolutely no documents are allowed
    # This should be rare - only for cross-tenant access attempts
    if not safe:
        return {"refusal": "AccessDenied", "reason": "No allowed documents remained."}
    return safe
