import os
import json
import base64
import requests
from pathlib import Path

# ==========================================
# CLIPNOVA - AUTOMATIC AI SCENE IMAGE GENERATOR
# Reads AI scene plan and generates each image
# using Cloudflare FLUX.
# ==========================================

PROJECT_DIR = Path(__file__).resolve().parent

PLAN_FILE = PROJECT_DIR / "scene_plan_test.json"
OUTPUT_DIR = PROJECT_DIR / "scene_images"

OUTPUT_DIR.mkdir(exist_ok=True)

MODEL = "@cf/black-forest-labs/flux-1-schnell"


# ==========================================
# LOAD CLOUDFLARE CREDENTIALS
# ==========================================

def load_env_value(name):

    # Check system environment first
    value = os.environ.get(name)

    if value:
        return value

    # Read .env file
    env_file = PROJECT_DIR / ".env"

    if env_file.exists():

        for line in env_file.read_text(
            encoding="utf-8",
            errors="ignore"
        ).splitlines():

            line = line.strip()

            if not line or line.startswith("#"):
                continue

            if line.startswith(name + "="):

                value = line.split("=", 1)[1].strip()

                return value.strip('"').strip("'")

    return None


ACCOUNT_ID = load_env_value(
    "CLOUDFLARE_ACCOUNT_ID"
)

API_TOKEN = load_env_value(
    "CLOUDFLARE_API_TOKEN"
)


if not ACCOUNT_ID or not API_TOKEN:

    print("ERROR: Cloudflare credentials missing.")
    print("Check your .env file.")
    raise SystemExit(1)


API_URL = (
    "https://api.cloudflare.com/client/v4/accounts/"
    f"{ACCOUNT_ID}/ai/run/{MODEL}"
)


HEADERS = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}


# ==========================================
# GENERATE IMAGE
# ==========================================

def generate_image(prompt, output_path):

    payload = {
        "prompt": prompt,
        "steps": 4
    }

    print("\nSending image generation request...")

    response = requests.post(
        API_URL,
        headers=HEADERS,
        json=payload,
        timeout=180
    )

    print("HTTP Status:", response.status_code)

    if response.status_code != 200:

        print("Cloudflare error:")
        print(response.text[:1000])

        return False

    content_type = response.headers.get(
        "Content-Type", ""
    )

    # Case 1: API returns image bytes directly
    if "image/" in content_type:

        image_bytes = response.content

    # Case 2: API returns JSON with base64 image
    else:

        data = response.json()

        if not data.get("success", True):

            print("Generation failed:")
            print(data)

            return False

        result = data.get("result", {})

        image_base64 = result.get("image")

        if not image_base64:

            print("No image found in API response.")
            print(data)

            return False

        image_bytes = base64.b64decode(
            image_base64
        )

    # Save image
    with open(output_path, "wb") as file:

        file.write(image_bytes)

    print("Image saved:", output_path.name)
    print("Size:", len(image_bytes), "bytes")

    return True


# ==========================================
# MAIN
# ==========================================

def main():

    print("=" * 55)
    print("CLIPNOVA - AUTOMATIC SCENE IMAGE GENERATOR")
    print("=" * 55)

    if not PLAN_FILE.exists():

        print("\nScene plan not found:")
        print(PLAN_FILE)

        print("\nRun test_scene_planner.py first.")

        return

    with open(
        PLAN_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        scene_plan = json.load(file)

    scenes = scene_plan.get("scenes", [])

    if not scenes:

        print("No scenes found in the plan.")
        return

    print("\nVideo title:")
    print(scene_plan.get("title", "Untitled"))

    print("\nTotal scenes:", len(scenes))

    print("\nOutput folder:")
    print(OUTPUT_DIR)

    successful = 0
    failed = 0

    # Generate images sequentially
    for index, scene in enumerate(scenes, start=1):

        print("\n")
        print("=" * 55)
        print(f"GENERATING SCENE {index}/{len(scenes)}")
        print("=" * 55)

        prompt = scene.get("image_prompt", "")

        if not prompt:

            print("Scene has no image prompt.")
            failed += 1
            continue

        print("\nPrompt:")
        print(prompt)

        output_path = OUTPUT_DIR / (
            f"scene_{index:02d}.png"
        )

        # Skip already generated images
        if output_path.exists():

            print("\nImage already exists.")
            print("Skipping:", output_path.name)

            successful += 1
            continue

        try:

            result = generate_image(
                prompt,
                output_path
            )

            if result:
                successful += 1
            else:
                failed += 1

        except Exception as error:

            print("\nGeneration error:")
            print(error)

            failed += 1

    # ======================================
    # RESULTS
    # ======================================

    print("\n")
    print("=" * 55)
    print("SCENE IMAGE GENERATION FINISHED")
    print("=" * 55)

    print("Successful:", successful)
    print("Failed:", failed)
    print("Total:", len(scenes))

    print("\nImages folder:")
    print(OUTPUT_DIR)

    if successful > 0:

        print("\nGenerated images:")

        for image_file in sorted(
            OUTPUT_DIR.glob("scene_*.png")
        ):

            print(" -", image_file.name)

    print("\nNext step: combine these scenes into a video.")


if __name__ == "__main__":
    main()