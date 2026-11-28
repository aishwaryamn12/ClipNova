
import os
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("AGNES_API_KEY")

if not api_key:
    print("API key not found. Check your .env file.")
    exit()

url = "https://apihub.agnes-ai.com/v1/chat/completions"

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

payload = {
    "model": "agnes-2.5-flash",
    "messages": [
        {
            "role": "user",
            "content": "Reply with: ClipNova cloud connection successful!"
        }
    ],
    "stream": False
}

try:
    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=60
    )

    if response.status_code == 200:
        result = response.json()
        print("SUCCESS!")
        print(result["choices"][0]["message"]["content"])
    else:
        print("API Error:", response.status_code)
        print(response.text)

except Exception as e:
    print("Connection error:", e)
