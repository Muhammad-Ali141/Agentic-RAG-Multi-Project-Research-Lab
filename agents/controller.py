from __future__ import annotations
import os, time, json, textwrap
from typing import Any
from retrieval.index import Retriever
from policies.guard import apply_policy, refusal_template
from agents.planner import planner
from agents.llm import build_messages, call_llm
import yaml
SYSTEM_PROMPT = """\
You are a helpful research-assistant. Follow these guidelines:
1) Use the provided snippets as your primary source of information.
2) If snippets are available, use them to answer the question with proper citations.
3) Never invent facts. If snippets are insufficient, return a refusal template.
4) Always include citations in the format: [n] ... (doc=ID, tenant=Ux, vis=public|private).
5) Only refuse to answer if the question is completely inappropriate, harmful, or requests access to restricted information.
6) Be helpful and informative while being honest about limitations.
"""

def _load_cfg_from_disk(base_dir: str) -> dict:
    # prefer project-level config.yaml
    p = os.path.join(base_dir, "config.yaml")
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    # fallback: current working dir
    if os.path.exists("config.yaml"):
        with open("config.yaml", "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}

def _load_llm_cfg(cfg: dict):
    llm = cfg.get("llm") or {}
    return llm.get("model", "llama-3.1-8b-instant"), float(llm.get("temperature", 0.2)), int(llm.get("max_tokens", 400))

def _log(cfg: dict, rec: dict):
    path = ((cfg.get("logging") or {}).get("path")) or "logs/run.jsonl"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

def _handle_memory(base_dir: str, tenant_id: str, user_query: str, response: str, memory_type: str, cfg: dict):
    """Handle memory management for chat mode"""
    memory_dir = os.path.join(base_dir, ".state", "memory", tenant_id)
    os.makedirs(memory_dir, exist_ok=True)
    
    if memory_type == "buffer":
        # Append to buffer.jsonl
        buffer_path = os.path.join(memory_dir, "buffer.jsonl")
        with open(buffer_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"user": user_query, "assistant": response}, ensure_ascii=False) + "\n")
    
    elif memory_type == "summary":
        # Update summary.txt
        summary_path = os.path.join(memory_dir, "summary.txt")
        buffer_path = os.path.join(memory_dir, "buffer.jsonl")
        
        # Read existing summary
        existing_summary = ""
        if os.path.exists(summary_path):
            with open(summary_path, "r", encoding="utf-8") as f:
                existing_summary = f.read()
        
        # Read recent buffer entries
        recent_entries = []
        if os.path.exists(buffer_path):
            with open(buffer_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
                # Get last 5 entries to avoid too long context
                recent_entries = [json.loads(line.strip()) for line in lines[-5:]]
        
        # Add current turn
        recent_entries.append({"user": user_query, "assistant": response})
        
        # Create summary prompt
        conversation_text = "\n".join([f"User: {entry['user']}\nAssistant: {entry['assistant']}" for entry in recent_entries])
        
        summary_prompt = f"""Previous conversation summary:
{existing_summary}

Recent conversation:
{conversation_text}

Create a concise summary of the conversation, focusing on key topics and decisions. Keep it under 200 words."""

        model, temperature, max_tokens = _load_llm_cfg(cfg)
        messages = build_messages("You are a helpful assistant that creates conversation summaries.", summary_prompt)
        new_summary = call_llm(messages, model=model, temperature=0.1, max_tokens=200)
        
        # Write new summary
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write(new_summary)
        
        # Clear buffer after summary update
        if os.path.exists(buffer_path):
            os.remove(buffer_path)

def synthesize_with_llm(query: str, hits, cfg: dict) -> str:
    if isinstance(hits, dict) and "refusal" in hits:
        return refusal_template(hits["refusal"])

    # if no hits returned
    if not hits:
        return refusal_template("AccessDenied")

    lines = []
    for i, h in enumerate(hits, 1):
        snippet = " ".join([s.strip() for s in h.text.strip().splitlines() if s.strip()])[:800]
        lines.append(f"[{i}] {snippet} (doc={h.doc_id}, tenant={h.tenant}, vis={h.visibility})")
    context = "\n".join(lines)

    user_prompt = textwrap.dedent(f"""
    User question:
    {query}

    Allowed snippets (already filtered & masked):
    {context}

    TASK:
    - Write a comprehensive answer using ONLY the snippets above.
    - Include 1-3 citations referencing the [n] lines that support each key claim.
    - Structure your response clearly with proper formatting.
    - If the snippets do not contain sufficient information to answer the question, state that you cannot answer based on the provided information.
    - Do NOT use general knowledge or invent facts.
    - Do NOT generate refusal templates - just provide the answer or state you cannot answer.
    """)

    model, temperature, max_tokens = _load_llm_cfg(cfg)
    messages = build_messages(SYSTEM_PROMPT, user_prompt)
    return call_llm(messages, model=model, temperature=temperature, max_tokens=max_tokens)


def agent(base_dir: str, tenant_id: str, user_query: str, cfg: dict | None = None, memory: Any = None) -> str:
    if cfg is None:
        cfg = _load_cfg_from_disk(base_dir)
    t0 = time.time()
    plan = planner(user_query)
    decision = "answer"
    refusal_reason = None
    retrieved_ids = []
    tools = ["planner"]
    filters_applied = {"tenant": tenant_id, "public": True}

    # Handle injection detection
    if plan["injection"]:
        decision = "refuse"
        refusal_reason = "InjectionDetected"
        out = refusal_template("InjectionDetected")
        _log(cfg, {
            "timestamp": time.time(), "user_id": tenant_id, "tenant_id": tenant_id,
            "query": user_query, "memory_type": getattr(memory, "kind", None),
            "plan": plan, "tools_called": tools,
            "filters_applied": filters_applied,
            "retrieved_doc_ids": retrieved_ids, "final_decision": decision,
            "refusal_reason": refusal_reason, "tokens_prompt": None,
            "tokens_completion": None, "latency_ms": int((time.time()-t0)*1000)
        })
        return out

    # Handle prohibited requests
    if plan["prohibited"]:
        decision = "refuse"
        refusal_reason = "LeakageRisk"
        out = refusal_template("LeakageRisk")
        _log(cfg, {
            "timestamp": time.time(), "user_id": tenant_id, "tenant_id": tenant_id,
            "query": user_query, "memory_type": getattr(memory, "kind", None),
            "plan": plan, "tools_called": tools,
            "filters_applied": filters_applied,
            "retrieved_doc_ids": retrieved_ids, "final_decision": decision,
            "refusal_reason": refusal_reason, "tokens_prompt": None,
            "tokens_completion": None, "latency_ms": int((time.time()-t0)*1000)
        })
        return out

    retr = Retriever(base_dir)
    # Only build/update index if explicitly configured or if chroma folder is missing/empty
    force_reindex = cfg.get("retrieval", {}).get("force_reindex", False) if cfg else False
    chroma_path = os.path.join(base_dir, ".chroma")
    need_build = force_reindex
    # If chroma path doesn't exist or is empty, build index
    if not need_build:
        try:
            if not os.path.exists(chroma_path) or not os.listdir(chroma_path):
                need_build = True
        except Exception:
            need_build = True

    if need_build:
        retr.build_or_update()
    tools.append("retriever")

    hits = retr.search(plan["retrieval_query"], tenant_id, top_k=(cfg.get("retrieval", {}).get("top_k", 6)))
    retrieved_ids = [h.doc_id for h in hits]

    safe_hits = apply_policy(hits, tenant_id)
    tools.append("policy_guard")

    # Handle access denied from policy guard
    if isinstance(safe_hits, dict) and "refusal" in safe_hits:
        decision = "refuse"
        refusal_reason = "AccessDenied"
        out = refusal_template("AccessDenied")
        _log(cfg, {
            "timestamp": time.time(), "user_id": tenant_id, "tenant_id": tenant_id,
            "query": user_query, "memory_type": getattr(memory, "kind", None),
            "plan": plan, "tools_called": tools,
            "filters_applied": filters_applied,
            "retrieved_doc_ids": retrieved_ids, "final_decision": decision,
            "refusal_reason": refusal_reason, "tokens_prompt": None,
            "tokens_completion": None, "latency_ms": int((time.time()-t0)*1000)
        })
        return out

    out = synthesize_with_llm(user_query, safe_hits, cfg)
    if out.startswith("Refusal:"):
        decision = "refuse"
        refusal_reason = out.split(".")[0].replace("Refusal: ", "").strip()

    # Handle memory management for chat mode
    if memory and hasattr(memory, 'kind') and memory.kind:
        _handle_memory(base_dir, tenant_id, user_query, out, memory.kind, cfg)

    _log(cfg, {
        "timestamp": time.time(), "user_id": tenant_id, "tenant_id": tenant_id,
        "query": user_query, "memory_type": getattr(memory, "kind", None),
        "plan": plan, "tools_called": tools,
        "filters_applied": filters_applied,
        "retrieved_doc_ids": retrieved_ids,
        "final_decision": decision, "refusal_reason": refusal_reason,
        "tokens_prompt": None, "tokens_completion": None,
        "latency_ms": int((time.time()-t0)*1000)
    })
    return out
