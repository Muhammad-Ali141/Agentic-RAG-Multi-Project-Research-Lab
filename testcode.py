import os, requests, json

api_key = os.environ.get("GROQ_API_KEY")
url = "https://api.groq.com/openai/v1/chat/completions"

payload = {
    "model": "llama-3.1-8b-instant",
    "messages": [
        {"role": "system", "content": "You are a test assistant."},
        {"role": "user", "content": "Say: Hello world from Groq"}
    ],
    "temperature": 0,
    "stream": False
}

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

resp = requests.post(url, headers=headers, json=payload)
print(resp.status_code)
print(resp.text)
