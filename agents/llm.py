import os
import requests
import json
from typing import List, Dict

# Disable telemetry for Chroma for this process
os.environ.setdefault("CHROMADB_ALLOW_TELEMETRY", "false")
os.environ.setdefault("CHROMA_TELEMETRY_DISABLED", "1")

def build_messages(system_prompt: str, user_prompt: str) -> List[Dict[str, str]]:
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user",   "content": user_prompt},
    ]

def call_llm(messages, model: str = "llama-3.1-8b-instant", temperature: float = 0.2, max_tokens: int = 400):
    """
    Calls Groq's API for chat completions.
    """
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY not set in environment.")

    url = "https://api.groq.com/openai/v1/chat/completions"

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        result = response.json()

        if "choices" in result and len(result["choices"]) > 0:
            return result["choices"][0]["message"]["content"].strip()

        raise RuntimeError(f"Unexpected response format: {json.dumps(result, indent=2)}")

    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Groq API request failed: {e}")
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"Failed to parse Groq API response: {e}")

    
   