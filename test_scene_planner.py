import os
import json
import requests
from pathlib import Path

# ==========================================
# CLIPNOVA - AI SCENE PLANNER TEST
# ==========================================

PROJECT_DIR = Path(__file__).resolve().parent
ENV_FILE = PROJECT_DIR / ".env"

API_URL = "https://apihub.agnes-ai.com/v1/chat/completions"
MODEL = "agnes-2.5-flash"


def load_api_key():
    # Check environment first
    key = os.environ.get("AGNES_API_KEY")

    if key:
        return key

    # Read .env manually
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(
            encoding="utf-8",
            errors="ignore"
        ).splitlines():

            line = line.strip()

            if line.startswith("AGNES_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"')

            if line.startswith("AGNES_API_TOKEN="):
                return line.split("=", 1)[1].strip().strip('"')

    return None


def create_scene_plan(video_prompt, scene_count=5):

    api_key = load_api_key()

    if not api_key:
        raise RuntimeError(
            "Agnes API key not found in .env"
        )

    instructions = f"""
You are ClipNova's professional AI film director.

Convert the user's video idea into exactly {scene_count} scenes.

Rules:
1. Maintain the same main character or subject throughout.
2. Scenes must follow a logical chronological sequence.
3. Describe actual subject actions, not just static pictures.
4. Make every scene visually distinct.
5. Include camera direction.
6. Keep the story coherent.
7. Do not introduce unrelated subjects.
8. Return valid JSON only.
9. Do not use Markdown code fences.

JSON structure:

{{
  "title": "Short video title",
  "style": "Visual style",
  "main_subject": "Main character or subject",
  "scenes": [
    {{
      "scene_number": 1,
      "duration_seconds": 5,
      "action": "What the subject actually does",
      "visual_description": "Detailed scene appearance",
      "camera": "Camera framing and movement",
      "image_prompt": "Detailed prompt for generating this scene image"
    }}
  ]
}}

USER VIDEO IDEA:
{video_prompt}
"""

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a professional film director "
                    "and AI video storyboard planner."
                )
            },
            {
                "role": "user",
                "content": instructions
            }
        ],
        "temperature": 0.7,
        "max_tokens": 2000,
        "stream": False
    }

    print("Contacting AI scene planner...")
    print("Model:", MODEL)

    response = requests.post(
        API_URL,
        headers=headers,
        json=payload,
        timeout=120
    )

    print("HTTP Status:", response.status_code)

    if response.status_code != 200:
        raise RuntimeError(
            f"API request failed:\n{response.text}"
        )

    data = response.json()

    content = data["choices"][0]["message"]["content"]

    # Handle Markdown fences if returned
    content = content.strip()

    if content.startswith("```"):
        content = content.replace("```json", "", 1)
        content = content.replace("```", "")
        content = content.strip()

    scene_plan = json.loads(content)

    if "scenes" not in scene_plan:
        raise RuntimeError(
            "AI response does not contain scenes."
        )

    return scene_plan


# ==========================================
# TEST
# ==========================================

if __name__ == "__main__":

    print("=" * 50)
    print("CLIPNOVA AI SCENE PLANNER")
    print("=" * 50)

    prompt = input(
        "\nEnter your video idea: "
    ).strip()

    if not prompt:
        prompt = (
            "A golden retriever runs through a meadow "
            "chasing a red ball."
        )

    try:

        plan = create_scene_plan(
            prompt,
            scene_count=5
        )

        print("\n" + "=" * 50)
        print("SCENE PLAN GENERATED")
        print("=" * 50)

        print("\nTITLE:")
        print(plan.get("title", "Untitled"))

        print("\nMAIN SUBJECT:")
        print(plan.get("main_subject", ""))

        print("\nVISUAL STYLE:")
        print(plan.get("style", ""))

        for scene in plan["scenes"]:

            print("\n" + "-" * 50)

            print(
                f"SCENE {scene.get('scene_number')}"
            )

            print(
                "ACTION:",
                scene.get("action")
            )

            print(
                "VISUAL:",
                scene.get("visual_description")
            )

            print(
                "CAMERA:",
                scene.get("camera")
            )

            print(
                "IMAGE PROMPT:",
                scene.get("image_prompt")
            )

        output_file = (
            PROJECT_DIR / "scene_plan_test.json"
        )

        with open(
            output_file,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                plan,
                file,
                indent=4,
                ensure_ascii=False
            )

        print("\nSUCCESS!")
        print("Saved:", output_file)

    except Exception as error:

        print("\nSCENE PLANNER FAILED")
        print(str(error))