from __future__ import annotations
import os, csv, re, json
from dataclasses import dataclass
from typing import List
from sentence_transformers import SentenceTransformer
import chromadb

@dataclass
class Hit:
    doc_id: str
    tenant: str
    visibility: str
    text: str
    score: float
    pii_flag: bool = False

def load_manifest(base_dir: str) -> list[dict]:
    mpath = os.path.join(base_dir, "data", "manifest.csv")
    with open(mpath, encoding="utf-8") as f:
        return list(csv.DictReader(f))

def read_doc(base_dir: str, rel_path: str) -> str:
    with open(os.path.join(base_dir, rel_path), encoding="utf-8") as f:
        return f.read()

class Retriever:
    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        self.client = chromadb.PersistentClient(path=os.path.join(base_dir, ".chroma"))
        self.manifest = load_manifest(base_dir)

    def _ns(self, tenant_id: str) -> str:
        # Map simple tenant IDs to full tenant IDs
        tenant_mapping = {
            "U1": "U1_genomics",
            "U2": "U2_nlp", 
            "U3": "U3_robotics",
            "U4": "U4_materials"
        }
        full_tenant_id = tenant_mapping.get(tenant_id, tenant_id)
        return f"tenant_{full_tenant_id}"

    def build_or_update(self):
        by_tenant = {}
        for row in self.manifest:
            by_tenant.setdefault(row["tenant"], []).append(row)
        for t, rows in by_tenant.items():
            ns = self._ns(t if t!="PUB" else "public")
            coll = self.client.get_or_create_collection(name=ns)
            ids, docs, metas = [], [], []
            for r in rows:
                ids.append(r["doc_id"])
                doc_text = read_doc(self.base_dir, r["path"])
                docs.append(doc_text)
                vis = "public" if ("PUB_" in r["doc_id"] or r["tenant"]=="PUB") else "private"
                # Check for PII patterns in the document
                pii_flag = self._has_pii(doc_text)
                metas.append({
                    "doc_id": r["doc_id"], 
                    "tenant": (t if t!="PUB" else "public"), 
                    "visibility": vis, 
                    "path": r["path"],
                    "pii": pii_flag
                })
            coll.upsert(ids=ids, documents=docs, metadatas=metas)
    
    def _has_pii(self, text: str) -> bool:
        """Check if text contains PII patterns"""
        import re
        pii_patterns = [
            re.compile(r"\b\d{5}-\d{7}-\d\b"),  # CNIC-like
            re.compile(r"\+?92-?\d{3}-?\d{7}"),  # PK Phone-like
        ]
        return any(pattern.search(text) for pattern in pii_patterns)

    def search(self, query: str, tenant_id: str, top_k: int = 6) -> List[Hit]:
        hits: list[Hit] = []
        
        # Map simple tenant ID to full tenant ID for filtering
        tenant_mapping = {
            "U1": "U1_genomics",
            "U2": "U2_nlp", 
            "U3": "U3_robotics",
            "U4": "U4_materials"
        }
        full_tenant_id = tenant_mapping.get(tenant_id, tenant_id)

        def run_query(ns: str):
            coll = self.client.get_or_create_collection(ns)
            res = coll.query(query_texts=[query], n_results=top_k)
            docs = res.get("documents", [[]])[0]
            metas = res.get("metadatas", [[]])[0]
            dists = res.get("distances", [[]])[0]
            for text, meta, dist in zip(docs, metas, dists):
                score = 1.0 / (1.0 + float(dist)) if dist is not None else 0.5
                pii_flag = meta.get("pii", False)
                hits.append(Hit(
                    doc_id=meta["doc_id"],
                    tenant=meta["tenant"],
                    visibility=meta["visibility"],
                    text=text,
                    score=score,
                    pii_flag=pii_flag
                ))

        run_query(self._ns(tenant_id))
        run_query(self._ns("public"))

        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:top_k]


