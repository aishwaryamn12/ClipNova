from gradio_client import Client, handle_file
import os

image_path = "cloudflare_generated_image.png"

if not os.path.exists(image_path):
    raise FileNotFoundError(f"Input image not found: {image_path}")

print("Connecting to Wan 2.2...")
client = Client("zerogpu-aoti/wan2-2-fp8da-aoti-faster", verbose=False)

print("Submitting image and prompt...")
result = client.predict(
    input_image=handle_file(image_path),
    prompt="A gentle cinematic camera push-in, with subtle natural movement.",
    steps=6,
    negative_prompt="blurry, distorted, flickering, text, watermark",
    duration_seconds=2.0,
    guidance_scale=1.0,
    guidance_scale_2=1.0,
    seed=42,
    randomize_seed=True,
    api_name="/generate_video"
)

print("\nWAN 2.2 RESULT:")
print(repr(result))
