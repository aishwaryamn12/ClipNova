
import os
import time
import requests
from dotenv import load_dotenv

# Load API key from .env
load_dotenv()

API_KEY = os.getenv("AGNES_API_KEY")

if not API_KEY:
    print("ERROR: API key not found.")
    print("Check your .env file.")
    raise SystemExit

BASE_URL = "https://apihub.agnes-ai.com"
MODEL = "agnes-video-2.5-flash"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

# Video prompt
prompt = (
    "A cinematic drone shot flying above a beautiful futuristic city "
    "at sunset, glowing skyscrapers, flying cars, golden lighting, "
    "realistic cinematic visuals, smooth camera movement, "
    "high detail, professional filmmaking"
)

# Generation settings
payload = {
    "model": MODEL,
    "prompt": prompt,
    "seconds": "5",
    "size": "720P",
    "aspect_ratio": "16:9",
    "mode": "text"
}


# --------------------------------------------------
# STEP 1: SUBMIT VIDEO GENERATION WITH RETRIES
# --------------------------------------------------

print("=" * 50)
print("CLIPNOVA AI VIDEO GENERATOR")
print("=" * 50)

video_id = None

for attempt in range(1, 4):

    print(f"\nSubmission attempt {attempt}/3")

    try:
        response = requests.post(
            f"{BASE_URL}/v1/videos",
            headers=HEADERS,
            json=payload,
            timeout=120
        )

        # Server queue is full
        if response.status_code == 503:

            try:
                error_data = response.json()
                error_code = error_data.get("code", "")
                error_message = error_data.get("message", "")
            except Exception:
                error_code = ""
                error_message = response.text

            print("Cloud server is busy.")
            print("Message:", error_message)

            if error_code == "video_queue_full":

                if attempt < 3:
                    wait_time = attempt * 30

                    print(
                        f"Retrying after {wait_time} seconds..."
                    )

                    time.sleep(wait_time)
                    continue

                print("\nThe free video queue is still full.")
                print("Please try again later.")
                raise SystemExit

            print("Unexpected 503 response.")
            raise SystemExit

        # Other HTTP errors
        if response.status_code not in (200, 201, 202):

            print("Generation request failed.")
            print("HTTP Status:", response.status_code)
            print("Response:", response.text)

            raise SystemExit

        # Successful submission
        data = response.json()

        video_id = (
            data.get("video_id")
            or data.get("id")
            or data.get("task_id")
        )

        if not video_id:
            print("Video ID not found in response.")
            print(data)
            raise SystemExit

        print("\nRequest submitted successfully!")
        print("Video ID:", video_id)

        break

    except requests.Timeout:
        print("Request timed out.")

        if attempt < 3:
            print("Retrying in 30 seconds...")
            time.sleep(30)
        else:
            print("Could not submit request.")
            raise SystemExit

    except requests.RequestException as e:
        print("Network error:", e)
        raise SystemExit


if not video_id:
    print("Video generation request was unsuccessful.")
    raise SystemExit


# --------------------------------------------------
# STEP 2: CHECK VIDEO GENERATION STATUS
# --------------------------------------------------

print("\nChecking video generation status...")

result_url = None

for attempt in range(60):

    try:

        status_response = requests.get(
            f"{BASE_URL}/agnesapi",
            headers=HEADERS,
            params={
                "video_id": video_id,
                "model_name": MODEL
            },
            timeout=60
        )

        status_response.raise_for_status()

        status_data = status_response.json()

        status = status_data.get("status", "unknown")
        progress = status_data.get("progress", 0)

        print(
            f"Check {attempt + 1}/60 | "
            f"Status: {status} | "
            f"Progress: {progress}%"
        )

        # Video finished
        if status == "completed":

            result_url = (
                status_data.get("url")
                or status_data.get("video_url")
            )

            if result_url:
                print("\nVideo generation completed!")
                break

            print("Completed, but video URL was not returned.")
            print(status_data)
            raise SystemExit

        # Video failed
        if status == "failed":

            print("\nVideo generation failed.")

            error = status_data.get("error")

            if error:
                print("Reason:", error)

            print(status_data)
            raise SystemExit

    except requests.RequestException as e:

        print("Status checking error:", e)

    # Wait before next status check
    time.sleep(10)


# --------------------------------------------------
# STEP 3: DOWNLOAD GENERATED VIDEO
# --------------------------------------------------

if not result_url:

    print("\nVideo generation timed out.")
    print("Check the Agnes account later.")
    raise SystemExit


print("\nDownloading your video...")

output_folder = "generated_videos"

os.makedirs(output_folder, exist_ok=True)

output_path = os.path.join(
    output_folder,
    "clipnova_ai_video.mp4"
)

try:

    download_response = requests.get(
        result_url,
        timeout=180
    )

    download_response.raise_for_status()

    with open(output_path, "wb") as file:

        file.write(download_response.content)

except Exception as e:

    print("Download failed:", e)
    print("Generated video URL:", result_url)
    raise SystemExit


# --------------------------------------------------
# STEP 4: SUCCESS
# --------------------------------------------------

print("\n" + "=" * 50)
print("VIDEO GENERATED SUCCESSFULLY!")
print("=" * 50)

print("\nSaved video:")
print(os.path.abspath(output_path))

print("\nOpen the generated_videos folder")
print("to watch your AI-generated video.")
