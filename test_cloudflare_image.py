import os
import base64
import requests
from dotenv import load_dotenv

load_dotenv()

ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID")
API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN")

if not ACCOUNT_ID or not API_TOKEN:
    print("ERROR: Cloudflare credentials missing in .env")
    exit()

MODEL = "@cf/black-forest-labs/flux-1-schnell"

URL = (
    f"https://api.cloudflare.com/client/v4/accounts/"
    f"{ACCOUNT_ID}/ai/run/{MODEL}"
)

headers = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}

payload = {
    "prompt": (
        "A cinematic golden retriever running through a green meadow "
        "at sunset, beautiful golden sunlight, realistic photography, "
        "wide cinematic composition, highly detailed"
    ),
    "steps": 4
}

print("=" * 50)
print("CLIPNOVA - CLOUD AI IMAGE GENERATOR")
print("=" * 50)

try:
    print("\nGenerating image...")
    response = requests.post(
        URL,
        headers=headers,
        json=payload,
        timeout=180
    )

    if response.status_code != 200:
        print("\nGeneration failed!")
        print("Status:", response.status_code)
        print(response.text)
        exit()

    content_type = response.headers.get("content-type", "")

    # Cloudflare may return an image directly
    if "image/" in content_type:
        image_bytes = response.content

    else:
        # Or return JSON containing a Base64 image
        data = response.json()

        if not data.get("success", True):
            print("Cloudflare error:")
            print(data.get("errors"))
            exit()

        result = data.get("result", {})
        image_base64 = result.get("image")

        if not image_base64:
            print("No image found in API response.")
            print(data)
            exit()

        image_bytes = base64.b64decode(image_base64)

    output_file = "cloudflare_generated_image.png"

    with open(output_file, "wb") as file:
        file.write(image_bytes)

    print("\nSUCCESS!")
    print("Image saved:", output_file)
    print("Image size:", len(image_bytes), "bytes")
    print("\nOpen the generated image in your ClipNova folder.")

except requests.exceptions.Timeout:
    print("\nRequest timed out. Try again.")

except requests.exceptions.RequestException as error:
    print("\nConnection error:")
    print(error)

except Exception as error:
    print("\nUnexpected error:")
    print(error)