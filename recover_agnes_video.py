import os
import json
import time
import requests
from pathlib import Path
from urllib.parse import urlparse

# ==================================================
# CLIPNOVA - AGNES VIDEO RECOVERY
# Retrieves an existing completed task.
# DOES NOT GENERATE A NEW VIDEO.
# ==================================================

BASE_URL = "https://apihub.agnes-ai.com"
MODEL = "agnes-video-2.5-flash"

TASK_ID = "task_26KDwiwaAaamdL4SdFBfsk6mRPlQYmmw"

PROJECT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = PROJECT_DIR / "recovered_videos"
OUTPUT_DIR.mkdir(exist_ok=True)

# --------------------------------------------------
# Read API key from .env
# --------------------------------------------------

def read_env_key(key_name):
    env_file = PROJECT_DIR / ".env"

    if not env_file.exists():
        return None

    for line in env_file.read_text(
        encoding="utf-8",
        errors="ignore"
    ).splitlines():

        line = line.strip()

        if not line or line.startswith("#"):
            continue

        if line.startswith(key_name + "="):
            value = line.split("=", 1)[1].strip()
            return value.strip('"').strip("'")

    return None


API_KEY = (
    os.environ.get("AGNES_API_KEY")
    or read_env_key("AGNES_API_KEY")
    or read_env_key("AGNES_API_TOKEN")
)

if not API_KEY:
    print("ERROR: Agnes API key not found in .env")
    print()
    print("Your .env should contain:")
    print("AGNES_API_KEY=your_private_key")
    raise SystemExit(1)

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Accept": "application/json"
}

session = requests.Session()
session.headers.update(HEADERS)

# --------------------------------------------------
# Request helper
# --------------------------------------------------

def api_request(url, params=None):
    try:
        response = session.get(
            url,
            params=params,
            timeout=(15, 45)
        )

        print("HTTP Status:", response.status_code)

        if response.status_code != 200:
            print("Response:", response.text[:1000])
            return None

        try:
            return response.json()
        except Exception:
            print("Response is not JSON.")
            print(response.text[:1000])
            return None

    except requests.exceptions.RequestException as e:
        print("API connection error:", e)
        return None


# --------------------------------------------------
# Retrieve completed task using multiple API routes
# --------------------------------------------------

def get_task_result():

    print("=" * 55)
    print("CLIPNOVA - AGNES VIDEO RECOVERY")
    print("=" * 55)

    results = []

    # Method 1: Legacy task endpoint
    print("\nMethod 1: Checking task endpoint...")

    url1 = f"{BASE_URL}/v1/videos/{TASK_ID}"

    data1 = api_request(url1)

    if data1:
        results.append(data1)

        print("Task response:")
        print(json.dumps(data1, indent=2)[:4000])

    # Method 2: Recommended result endpoint
    print("\nMethod 2: Checking result endpoint...")

    url2 = f"{BASE_URL}/agnesapi"

    data2 = api_request(
        url2,
        params={
            "video_id": TASK_ID,
            "model_name": MODEL
        }
    )

    if data2:
        results.append(data2)

        print("Result response:")
        print(json.dumps(data2, indent=2)[:4000])

    # Look for a real video ID inside responses
    video_ids = set()

    for data in results:
        if isinstance(data, dict):
            vid = data.get("video_id")

            if vid and vid != TASK_ID:
                video_ids.add(vid)

    # If the API reveals another video ID, query it
    for vid in video_ids:

        print(f"\nMethod 3: Checking discovered video ID: {vid}")

        data3 = api_request(
            url2,
            params={
                "video_id": vid,
                "model_name": MODEL
            }
        )

        if data3:
            results.append(data3)

            print(json.dumps(data3, indent=2)[:4000])

    # Save all API responses for inspection
    response_file = OUTPUT_DIR / "recovery_responses.json"

    with open(response_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("\nAPI responses saved:")
    print(response_file)

    return results


# --------------------------------------------------
# Find video URLs in returned JSON
# --------------------------------------------------

def extract_urls(obj):

    found = []

    if isinstance(obj, dict):

        for key, value in obj.items():

            if isinstance(value, str):

                if (
                    value.startswith("https://")
                    and (
                        ".mp4" in value.lower()
                        or "video" in key.lower()
                        or "url" in key.lower()
                        or "remixed" in key.lower()
                    )
                ):
                    found.append(value)

            elif isinstance(value, (dict, list)):
                found.extend(extract_urls(value))

    elif isinstance(obj, list):

        for item in obj:
            found.extend(extract_urls(item))

    return list(dict.fromkeys(found))


# --------------------------------------------------
# Download video with retries
# --------------------------------------------------

def download_video(url, index):

    print("\n" + "=" * 55)
    print("DOWNLOAD ATTEMPT")
    print("=" * 55)

    print("Host:", urlparse(url).hostname)

    output_file = OUTPUT_DIR / f"agnes_recovered_{index}.mp4"
    temp_file = OUTPUT_DIR / f"agnes_recovered_{index}.part"

    for attempt in range(1, 4):

        print(f"\nAttempt {attempt}/3")

        try:

            with requests.get(
                url,
                stream=True,
                timeout=(30, 90)
            ) as response:

                print("HTTP Status:", response.status_code)

                response.raise_for_status()

                content_type = response.headers.get(
                    "Content-Type", ""
                )

                print("Content type:", content_type)

                total_bytes = 0

                with open(temp_file, "wb") as f:

                    for chunk in response.iter_content(
                        chunk_size=1024 * 256
                    ):

                        if chunk:
                            f.write(chunk)
                            total_bytes += len(chunk)

                if total_bytes > 10000:

                    temp_file.replace(output_file)

                    print("\nDOWNLOAD SUCCESS!")
                    print("File:", output_file)
                    print("Size:", total_bytes, "bytes")

                    return True

                print("Downloaded file appears too small.")

                if temp_file.exists():
                    temp_file.unlink()

        except requests.exceptions.RequestException as e:

            print("Download failed:")
            print(str(e))

            if temp_file.exists():
                temp_file.unlink()

        if attempt < 3:
            wait_time = attempt * 10

            print(f"Waiting {wait_time} seconds...")
            time.sleep(wait_time)

    return False


# --------------------------------------------------
# Main
# --------------------------------------------------

def main():

    responses = get_task_result()

    if not responses:

        print("\nCould not retrieve task details.")
        print("The API connection may be temporarily unavailable.")
        return

    urls = []

    for response in responses:
        urls.extend(extract_urls(response))

    urls = list(dict.fromkeys(urls))

    if not urls:

        print("\nNo video URL was returned by the API.")
        print("The API response has been saved for inspection.")
        print("\nNo new video was generated.")
        return

    print("\nFound video URL(s):", len(urls))

    for i, url in enumerate(urls, start=1):

        print(f"\nVideo URL {i}:")
        print(url)

        if download_video(url, i):
            print("\nYour recovered video is ready!")
            print("Folder:", OUTPUT_DIR)
            return

    print("\n" + "=" * 55)
    print("RECOVERY FINISHED")
    print("=" * 55)

    print("The video download servers remain inaccessible.")
    print("The API responses were saved for troubleshooting.")
    print("No additional video generation was performed.")


if __name__ == "__main__":
    main()