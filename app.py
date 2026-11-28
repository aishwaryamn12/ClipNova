import os
import json
import random
import tempfile
import subprocess
import urllib.request
import base64
import re

import requests
from dotenv import load_dotenv
import streamlit as st
import imageio_ffmpeg

load_dotenv()

# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="ClipNova AI Video Studio",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded"
)

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
OLLAMA_URL = "http://localhost:11434"
WAN_SPACE = "zerogpu-aoti/wan2-2-fp8da-aoti-faster"

st.markdown("""
<style>
/* Main application background */
.stApp {
    background: linear-gradient(135deg, #0b1020, #15172b);
    color: #f8fafc;
}
[data-testid="stHeader"],
[data-testid="stToolbar"] {
    background: #0b1020 !important;
}
[data-testid="stSidebar"] {
    background: #101426 !important;
}
[data-testid="stSidebar"] * {
    color: #f1f5f9;
}

/* Main headings and normal text */
h1, h2, h3, h4, p, label,
[data-testid="stMarkdownContainer"] {
    color: #f8fafc;
}

/* FIX: Streamlit success, info, warning and error messages.
   Their backgrounds are light, so force readable dark text. */
div[data-testid="stAlert"],
div[data-testid="stAlert"] *,
.stAlert,
.stAlert * {
    color: #172033 !important;
    -webkit-text-fill-color: #172033 !important;
    opacity: 1 !important;
}

/* Text areas and prompt boxes: dark background + white typed text */
.stTextArea textarea,
.stTextInput input,
[data-baseweb="input"] input,
[data-baseweb="textarea"] textarea {
    background-color: #202943 !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border: 1px solid #64748b !important;
    border-radius: 9px !important;
    caret-color: #ffffff !important;
}
.stTextArea textarea::placeholder,
.stTextInput input::placeholder,
[data-baseweb="input"] input::placeholder,
[data-baseweb="textarea"] textarea::placeholder {
    color: #cbd5e1 !important;
    -webkit-text-fill-color: #cbd5e1 !important;
    opacity: 1 !important;
}

/* Select boxes, number inputs and other form controls */
[data-baseweb="select"] > div,
[data-baseweb="input"] > div,
[data-testid="stNumberInput"] input {
    background-color: #202943 !important;
    color: #ffffff !important;
    border-color: #64748b !important;
}
[data-baseweb="select"] *,
[data-testid="stNumberInput"] input {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
[data-testid="stFileUploader"] section {
    background: #202943 !important;
    border: 1px dashed #64748b !important;
}
[data-testid="stFileUploader"] * {
    color: #f8fafc !important;
}

/* Buttons */
div.stButton > button {
    border-radius: 12px;
    background: linear-gradient(90deg, #7158ff, #a855f7);
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border: none;
    min-height: 45px;
    font-weight: bold;
}
div.stButton > button:hover {
    border: 1px solid #a78bfa;
    color: #ffffff !important;
}

/* Metrics */
div[data-testid="stMetric"] {
    background: #1c2138;
    padding: 18px;
    border-radius: 12px;
}
div[data-testid="stMetric"] label,
div[data-testid="stMetric"] [data-testid="stMetricValue"],
div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
    color: #f8fafc !important;
    -webkit-text-fill-color: #f8fafc !important;
}

/* Custom cards */
.card {
    background: #1b2036;
    padding: 22px;
    border-radius: 16px;
    border: 1px solid #303653;
    margin-bottom: 15px;
}
.card h2, .card p {
    color: #f8fafc !important;
}

/* Welcome section */
.hero {
    padding: 35px;
    border-radius: 20px;
    background: linear-gradient(120deg, #5b4bdb, #9333ea);
    margin-bottom: 20px;
}
.hero h1, .hero h3, .hero p {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}

/* Footer */
footer {
    color: #929bb8 !important;
}
</style>
""", unsafe_allow_html=True)

# ============================================================
# SESSION STATE
# ============================================================

if "sidebar_page" not in st.session_state:
    st.session_state.sidebar_page = "Dashboard"
if "projects" not in st.session_state:
    st.session_state.projects = []
if "ollama_models" not in st.session_state:
    st.session_state.ollama_models = []

def navigate(page):
    st.session_state.sidebar_page = page

# ============================================================
# OLLAMA
# ============================================================

def check_ollama():
    try:
        response = urllib.request.urlopen(OLLAMA_URL, timeout=3)
        return response.status == 200
    except Exception:
        return False

def get_ollama_models():
    try:
        response = urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=5)
        data = json.loads(response.read().decode("utf-8"))
        return [model["name"] for model in data.get("models", [])]
    except Exception:
        return []

def ollama_generate(model, prompt):
    payload = {"model": model, "prompt": prompt, "stream": False}
    request = urllib.request.Request(
        OLLAMA_URL + "/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    response = urllib.request.urlopen(request, timeout=300)
    result = json.loads(response.read().decode("utf-8"))
    return result.get("response", "")

# ============================================================
# FILE AND FFMPEG HELPERS
# ============================================================

def save_uploaded_file(uploaded_file, path):
    if isinstance(uploaded_file, (bytes, bytearray, memoryview)):
        file_bytes = bytes(uploaded_file)
    elif hasattr(uploaded_file, "getvalue"):
        file_bytes = uploaded_file.getvalue()
    elif hasattr(uploaded_file, "getbuffer"):
        file_bytes = uploaded_file.getbuffer()
    else:
        raise TypeError(f"Unsupported file object: {type(uploaded_file).__name__}")
    with open(path, "wb") as file:
        file.write(file_bytes)

def run_ffmpeg(command):
    result = subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr[-4000:])
    return result

def get_video_duration(video_path):
    result = subprocess.run(
        [FFMPEG, "-i", video_path],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", result.stderr)
    if match:
        return (int(match.group(1)) * 3600 +
                int(match.group(2)) * 60 + float(match.group(3)))
    return 0

def video_has_audio(video_path):
    result = subprocess.run(
        [FFMPEG, "-i", video_path],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    return "Audio:" in result.stderr

def save_project(name, video_bytes, project_type):
    st.session_state.projects.append({
        "name": name, "type": project_type, "video": video_bytes
    })

# ============================================================
# VIDEO EDITING FUNCTIONS
# ============================================================

def trim_video(uploaded_video, start_time, end_time):
    if end_time <= start_time:
        raise ValueError("End time must be greater than start time.")
    with tempfile.TemporaryDirectory() as temp_dir:
        input_path = os.path.join(temp_dir, "trim_input.mp4")
        output_path = os.path.join(temp_dir, "trimmed_output.mp4")
        save_uploaded_file(uploaded_video, input_path)
        has_audio = video_has_audio(input_path)
        command = [
            FFMPEG, "-y", "-ss", str(start_time), "-i", input_path,
            "-t", str(end_time - start_time),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart"
        ]
        command += (["-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2"]
                    if has_audio else ["-an"])
        command.append(output_path)
        run_ffmpeg(command)
        with open(output_path, "rb") as file:
            return file.read()

def add_text_overlay(uploaded_video, overlay_text, font_size, font_color, position):
    with tempfile.TemporaryDirectory() as temp_dir:
        input_path = os.path.join(temp_dir, "overlay_input.mp4")
        output_path = os.path.join(temp_dir, "overlay_output.mp4")
        text_path = os.path.join(temp_dir, "overlay_text.txt")
        save_uploaded_file(uploaded_video, input_path)
        has_audio = video_has_audio(input_path)
        with open(text_path, "w", encoding="utf-8") as text_file:
            text_file.write(overlay_text)

        def escape_filter_path(path):
            return os.path.abspath(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")

        font_path = escape_filter_path(r"C:\Windows\Fonts\arial.ttf")
        text_file_path = escape_filter_path(text_path)
        positions = {
            "Top": "x=(w-text_w)/2:y=40",
            "Center": "x=(w-text_w)/2:y=(h-text_h)/2",
            "Bottom": "x=(w-text_w)/2:y=h-text_h-40"
        }
        draw_filter = (
            f"drawtext=fontfile='{font_path}':textfile='{text_file_path}':"
            f"fontsize={int(font_size)}:fontcolor={font_color}:"
            f"borderw=2:bordercolor=black:{positions[position]}"
        )
        command = [
            FFMPEG, "-y", "-i", input_path, "-vf", draw_filter,
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart"
        ]
        command += ["-c:a", "aac", "-b:a", "128k"] if has_audio else ["-an"]
        command.append(output_path)
        run_ffmpeg(command)
        with open(output_path, "rb") as file:
            return file.read()

def add_background_music(
    uploaded_video, uploaded_music, music_volume, original_volume,
    mute_original, fade_in_seconds, fade_out_seconds
):
    with tempfile.TemporaryDirectory() as temp_dir:
        video_path = os.path.join(temp_dir, "audio_video_input.mp4")
        music_path = os.path.join(temp_dir, "background_music")
        output_path = os.path.join(temp_dir, "audio_mix_output.mp4")
        save_uploaded_file(uploaded_video, video_path)
        save_uploaded_file(uploaded_music, music_path)
        duration = get_video_duration(video_path)
        if duration <= 0:
            raise ValueError("Could not determine the video duration.")
        has_original_audio = video_has_audio(video_path)
        fade_in = max(0.0, min(float(fade_in_seconds), duration))
        fade_out = max(0.0, min(float(fade_out_seconds), duration))
        fade_out_start = max(0.0, duration - fade_out)
        command = [FFMPEG, "-y", "-i", video_path, "-stream_loop", "-1", "-i", music_path]
        filters = []
        music_filter = f"[1:a]volume={float(music_volume)/100.0}"
        if fade_in > 0:
            music_filter += f",afade=t=in:st=0:d={fade_in}"
        if fade_out > 0:
            music_filter += f",afade=t=out:st={fade_out_start}:d={fade_out}"
        filters.append(music_filter + "[music]")
        if has_original_audio and not mute_original:
            filters.append(f"[0:a]volume={float(original_volume)/100.0}[original]")
            filters.append("[original][music]amix=inputs=2:duration=first:dropout_transition=0[aout]")
        else:
            filters.append("[music]anull[aout]")
        command += [
            "-filter_complex", ";".join(filters),
            "-map", "0:v:0", "-map", "[aout]", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-t", str(duration),
            "-movflags", "+faststart", output_path
        ]
        run_ffmpeg(command)
        with open(output_path, "rb") as file:
            return file.read()

def merge_videos(uploaded_videos, output_duration, resolution):
    width, height = resolution
    if not uploaded_videos:
        raise ValueError("Upload at least one video.")
    segment_duration = output_duration / len(uploaded_videos)
    with tempfile.TemporaryDirectory() as temp_dir:
        normalized_files = []
        for index, uploaded_video in enumerate(uploaded_videos):
            input_path = os.path.join(temp_dir, f"input_{index}.mp4")
            output_path = os.path.join(temp_dir, f"segment_{index}.mp4")
            save_uploaded_file(uploaded_video, input_path)
            has_audio = video_has_audio(input_path)
            command = [FFMPEG, "-y", "-stream_loop", "-1", "-i", input_path]
            if not has_audio:
                command += [
                    "-f", "lavfi", "-i",
                    "anullsrc=channel_layout=stereo:sample_rate=48000"
                ]
            video_filter = (
                f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p"
            )
            command += [
                "-vf", video_filter, "-t", str(segment_duration),
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                "-ar", "48000", "-ac", "2", "-movflags", "+faststart", output_path
            ]
            run_ffmpeg(command)
            normalized_files.append(output_path)

        concat_path = os.path.join(temp_dir, "concat.txt")
        with open(concat_path, "w", encoding="utf-8") as concat_file:
            for video_path in normalized_files:
                concat_file.write(f"file '{video_path.replace(chr(92), '/')}'\n")
        final_path = os.path.join(temp_dir, "final_video.mp4")
        run_ffmpeg([
            FFMPEG, "-y", "-f", "concat", "-safe", "0",
            "-i", concat_path, "-c", "copy", "-movflags", "+faststart", final_path
        ])
        with open(final_path, "rb") as file:
            return file.read()

# ============================================================
# IMAGE GENERATION AND SLIDESHOW
# ============================================================

def cloudflare_generate_image(prompt):
    """Generate an image with Cloudflare Workers AI Flux Schnell."""

    # Streamlit Cloud secrets take priority; local development uses .env.
    try:
        account_id = st.secrets["CLOUDFLARE_ACCOUNT_ID"]
    except Exception:
        account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID")

    try:
        api_token = st.secrets["CLOUDFLARE_API_TOKEN"]
    except Exception:
        api_token = os.getenv("CLOUDFLARE_API_TOKEN")

    if not account_id or not api_token:
        raise RuntimeError(
            "Cloudflare credentials are missing. Add CLOUDFLARE_ACCOUNT_ID "
            "and CLOUDFLARE_API_TOKEN to your .env file or Streamlit Secrets."
        )

    model = "@cf/black-forest-labs/flux-1-schnell"
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{account_id}"
        f"/ai/run/{model}"
    )
    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json={"prompt": prompt, "steps": 4},
            timeout=180,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        details = getattr(error.response, "text", "") if error.response is not None else str(error)
        raise RuntimeError(f"Cloudflare API request failed: {details}") from error

    if "image/" in response.headers.get("content-type", ""):
        return response.content

    try:
        data = response.json()
    except ValueError as error:
        raise RuntimeError("Cloudflare returned an unexpected response format.") from error

    if not data.get("success", True):
        raise RuntimeError(str(data.get("errors", data)))

    image_base64 = data.get("result", {}).get("image")
    if not image_base64:
        raise RuntimeError("Cloudflare returned no image data.")

    return base64.b64decode(image_base64)

class CloudImageUpload:
    def __init__(self, name, image_bytes):
        self.name = name
        self._bytes = image_bytes
    def getvalue(self):
        return self._bytes

def generate_prompt_scenes(base_prompt, scene_count):
    scene_descriptions = [
        "Establishing wide shot introducing the location and atmosphere",
        "Closer cinematic shot showing the main subject and activity",
        "Dynamic action or emotional moment with interesting camera composition",
        "Beautiful detail shot highlighting textures, light, and environment",
        "Final cinematic wide shot with a memorable ending composition"
    ]
    return [
        f"{base_prompt}. Scene {i+1} of {scene_count}: "
        f"{scene_descriptions[i % len(scene_descriptions)]}. "
        "Consistent visual theme, cinematic composition, realistic details, "
        "professional lighting, widescreen 16:9, no text, no watermark."
        for i in range(scene_count)
    ]

def create_slideshow(uploaded_images, total_duration, resolution,
                     music_file=None, motion_effect="Zoom In"):
    if not uploaded_images:
        raise ValueError("Upload at least one image.")
    width, height = resolution
    fps = 30
    image_duration = total_duration / len(uploaded_images)
    frames = max(1, int(image_duration * fps))
    fade_duration = min(0.5, image_duration / 2)
    fade_out_start = max(0, image_duration - fade_duration)
    effects = ["Zoom In", "Zoom Out", "Pan Left", "Pan Right"]

    with tempfile.TemporaryDirectory() as temp_dir:
        segment_files = []
        for index, image_file in enumerate(uploaded_images):
            image_extension = os.path.splitext(image_file.name)[1].lower() or ".jpg"
            image_path = os.path.join(temp_dir, f"image_{index}{image_extension}")
            segment_path = os.path.join(temp_dir, f"segment_{index}.mp4")
            save_uploaded_file(image_file, image_path)
            effect = random.choice(effects) if motion_effect == "Random" else motion_effect

            if effect == "Zoom In":
                zoom_filter = (
                    "zoompan=z='min(1+on/1800,1.15)':"
                    "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:s={width}x{height}:fps=30"
                )
            elif effect == "Zoom Out":
                zoom_filter = (
                    "zoompan=z='max(1.15-on/1800,1.0)':"
                    "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:s={width}x{height}:fps=30"
                )
            elif effect == "Pan Left":
                denominator = max(frames - 1, 1)
                zoom_filter = (
                    "zoompan=z='1.10':"
                    "x='(iw-iw/zoom)*(1-on/" + str(denominator) + ")':"
                    "y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:s={width}x{height}:fps=30"
                )
            elif effect == "Pan Right":
                denominator = max(frames - 1, 1)
                zoom_filter = (
                    "zoompan=z='1.10':"
                    "x='(iw-iw/zoom)*on/" + str(denominator) + "':"
                    "y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:s={width}x{height}:fps=30"
                )
            else:
                zoom_filter = (
                    "zoompan=z='1.0':"
                    "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:s={width}x{height}:fps=30"
                )

            video_filter = (
                f"scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
                f"crop={width*2}:{height*2},{zoom_filter},"
                f"fade=t=in:st=0:d={fade_duration},"
                f"fade=t=out:st={fade_out_start}:d={fade_duration},format=yuv420p"
            )
            run_ffmpeg([
                FFMPEG, "-y", "-loop", "1", "-i", image_path,
                "-vf", video_filter, "-t", str(image_duration), "-an",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart",
                segment_path
            ])
            segment_files.append(segment_path)

        concat_path = os.path.join(temp_dir, "concat.txt")
        with open(concat_path, "w", encoding="utf-8") as concat_file:
            for segment in segment_files:
                concat_file.write(f"file '{segment.replace(chr(92), '/')}'\n")

        slideshow_path = os.path.join(temp_dir, "slideshow.mp4")
        run_ffmpeg([
            FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", concat_path,
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart",
            slideshow_path
        ])

        final_path = os.path.join(temp_dir, "final_slideshow.mp4")
        if music_file is not None:
            music_extension = os.path.splitext(music_file.name)[1] or ".mp3"
            music_path = os.path.join(temp_dir, "background_music" + music_extension)
            save_uploaded_file(music_file, music_path)
            run_ffmpeg([
                FFMPEG, "-y", "-i", slideshow_path, "-stream_loop", "-1",
                "-i", music_path, "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-t", str(total_duration), "-shortest", "-movflags", "+faststart",
                final_path
            ])
        else:
            run_ffmpeg([
                FFMPEG, "-y", "-i", slideshow_path, "-t", str(total_duration),
                "-c", "copy", "-movflags", "+faststart", final_path
            ])
        with open(final_path, "rb") as file:
            return file.read()

def create_prompt_video(base_prompt, scene_count, total_duration,
                        resolution, music_file, motion):
    prompts = generate_prompt_scenes(base_prompt, scene_count)
    image_uploads = []
    for index, scene_prompt in enumerate(prompts):
        image_bytes = cloudflare_generate_image(scene_prompt)
        image_uploads.append(CloudImageUpload(f"scene_{index+1}.png", image_bytes))
    video_bytes = create_slideshow(
        image_uploads, total_duration, resolution,
        music_file=music_file, motion_effect=motion
    )
    return video_bytes, image_uploads, prompts

# ============================================================
# WAN 2.2 IMAGE-TO-VIDEO
# ============================================================

def wan22_generate_video(uploaded_image, prompt, steps=6,
                         duration_seconds=2.0,
                         negative_prompt="blurry, distorted, flickering, text, watermark",
                         seed=42, randomize_seed=True):
    from gradio_client import Client, handle_file

    image_extension = os.path.splitext(uploaded_image.name)[1].lower()
    if image_extension not in [".png", ".jpg", ".jpeg", ".webp"]:
        image_extension = ".png"

    with tempfile.NamedTemporaryFile(suffix=image_extension, delete=False) as image_file:
        image_path = image_file.name

    try:
        save_uploaded_file(uploaded_image, image_path)
        client = Client(WAN_SPACE, verbose=False)
        result = client.predict(
            input_image=handle_file(image_path),
            prompt=prompt,
            steps=steps,
            negative_prompt=negative_prompt,
            duration_seconds=duration_seconds,
            guidance_scale=1.0,
            guidance_scale_2=1.0,
            seed=seed,
            randomize_seed=randomize_seed,
            api_name="/generate_video"
        )
        if not isinstance(result, (tuple, list)) or not result:
            raise RuntimeError(f"Unexpected Wan 2.2 response: {result!r}")
        video_result = result[0]
        video_path = video_result.get("path") if isinstance(video_result, dict) else video_result
        if not video_path or not os.path.isfile(video_path):
            raise RuntimeError(f"Wan 2.2 returned an invalid video file: {video_result!r}")
        with open(video_path, "rb") as video_file:
            video_bytes = video_file.read()
        returned_seed = result[1] if len(result) > 1 else seed
        return video_bytes, returned_seed
    finally:
        if os.path.exists(image_path):
            os.remove(image_path)

# ============================================================
# SIDEBAR NAVIGATION AND STATUS
# ============================================================

pages = [
    "Dashboard", "AI Video Generator", "Image to Video",
    "Video Editor", "Wan 2.2 AI Video", "Video Trimmer",
    "Text Overlay", "Background Music", "My Projects"
]

st.sidebar.title("🎬 ClipNova")
st.sidebar.markdown("### AI Video Studio")
selected_page = st.sidebar.radio("Navigation", pages, key="sidebar_page")

ollama_connected = check_ollama()
if ollama_connected:
    st.sidebar.success("🟢 Ollama Connected")
    models = get_ollama_models()
    st.session_state.ollama_models = models
    if models:
        st.sidebar.markdown("**Installed Models**")
        for model in models:
            st.sidebar.write("• " + model)
    else:
        st.sidebar.info("Ollama is running. No models installed.")
else:
    st.sidebar.error("🔴 Ollama is not running")
    st.sidebar.caption("Open Ollama on your computer to connect.")
st.sidebar.divider()
st.sidebar.caption("ClipNova AI Video Studio")

# ============================================================
# DASHBOARD
# ============================================================

if selected_page == "Dashboard":
    st.markdown("""
    <div class="hero">
        <h1>🎬 Welcome to ClipNova</h1>
        <h3>Your AI-powered video creation studio</h3>
        <p>Create videos, slideshows, and combine clips.</p>
    </div>
    """, unsafe_allow_html=True)
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown('<div class="card"><h2>🎥 AI Video</h2><p>Generate creative video concepts using AI.</p></div>', unsafe_allow_html=True)
    with col2:
        st.markdown('<div class="card"><h2>🖼️ Image to Video</h2><p>Turn your photos into animated slideshows.</p></div>', unsafe_allow_html=True)
    with col3:
        st.markdown('<div class="card"><h2>✂️ Video Editor</h2><p>Combine multiple video clips into one.</p></div>', unsafe_allow_html=True)
    st.subheader("Quick Start")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.button("🎥 AI Video Generator", use_container_width=True, on_click=navigate, args=("AI Video Generator",))
    with col2:
        st.button("🖼️ Create Slideshow", use_container_width=True, on_click=navigate, args=("Image to Video",))
    with col3:
        st.button("✂️ Merge Videos", use_container_width=True, on_click=navigate, args=("Video Editor",))
    st.subheader("System Status")
    c1, c2 = st.columns(2)
    with c1:
        if ollama_connected:
            st.success("Ollama is connected")
        else:
            st.warning("Ollama is not running")
    with c2:
        st.success("FFmpeg is ready")
    st.metric("Created Projects", len(st.session_state.projects))

# ============================================================
# AI VIDEO GENERATOR
# ============================================================

elif selected_page == "AI Video Generator":
    st.title("🎥 AI Video Generator")
    st.markdown("Write a prompt and use Ollama to improve your video idea.")
    prompt = st.text_area(
        "Describe your video",
        placeholder="Example: A cinematic sunset over the mountains with flying birds...",
        height=150, key="ollama_video_prompt"
    )
    duration = st.selectbox("Video Duration", [5, 10, 15, 30, 60], key="ollama_video_duration")
    available_models = st.session_state.ollama_models
    if ollama_connected and available_models:
        selected_model = st.selectbox("Select Ollama Model", available_models)
        if st.button("✨ Improve Video Prompt", use_container_width=True):
            if not prompt.strip():
                st.warning("Enter a video prompt first.")
            else:
                enhanced_request = f"""
You are a professional cinematic video prompt writer.
Improve this video idea into a detailed video-generation prompt.
Include scene description, camera movement, lighting, atmosphere,
visual style, and subject movement. Keep the output focused on the prompt.
Original idea: {prompt}
"""
                try:
                    with st.spinner("Ollama is improving your prompt..."):
                        improved_prompt = ollama_generate(selected_model, enhanced_request)
                    st.text_area("Your enhanced prompt", value=improved_prompt, height=220, key="enhanced_prompt_result")
                except Exception as error:
                    st.error("Ollama prompt generation failed.")
                    st.code(str(error))
    elif not ollama_connected:
        st.warning("Start Ollama to use local AI prompt enhancement.")
    else:
        st.warning("Ollama is connected, but you haven't installed a model.")

    st.divider()
    st.subheader("☁️ Generate a Scene Image with Cloud AI")
    cloud_prompt = st.text_area(
        "Image prompt", placeholder="Describe the scene you want to generate...",
        height=120, key="cloud_image_prompt"
    )
    if st.button("🎨 Generate AI Scene Image", use_container_width=True):
        if not cloud_prompt.strip():
            st.warning("Enter an image prompt first.")
        else:
            try:
                with st.spinner("Generating your image with Cloudflare AI..."):
                    generated_image = cloudflare_generate_image(cloud_prompt.strip())
                st.session_state["clipnova_cloud_image"] = generated_image
                st.session_state["clipnova_cloud_image_prompt"] = cloud_prompt.strip()
                st.success("Image generated successfully!")
            except Exception as error:
                st.error("Cloud AI image generation failed.")
                st.code(str(error))
    if st.session_state.get("clipnova_cloud_image"):
        st.image(st.session_state["clipnova_cloud_image"], caption=st.session_state.get("clipnova_cloud_image_prompt", "Generated scene"), use_container_width=True)
        st.download_button("⬇️ Download Generated Image", data=st.session_state["clipnova_cloud_image"], file_name="clipnova_ai_scene.png", mime="image/png", use_container_width=True)

    st.divider()
    st.subheader("🎬 Create a Complete Video from One Prompt")
    st.caption("Generate several cloud AI scenes, animate them as a slideshow, and optionally add music.")
    story_prompt = st.text_area(
        "Video story / idea",
        placeholder="Example: A tiny astronaut explores a colorful alien planet...",
        height=110, key="cloud_story_prompt"
    )
    pc1, pc2, pc3 = st.columns(3)
    with pc1:
        scene_count = st.selectbox("Number of scenes", [2, 3, 4, 5], index=1, key="cloud_scene_count")
    with pc2:
        story_duration = st.selectbox("Video duration (seconds)", [10, 15, 20, 30], index=1, key="cloud_story_duration")
    with pc3:
        story_resolution_label = st.selectbox("Resolution", ["720p", "1080p"], key="cloud_story_resolution")
    story_motion = st.selectbox("Scene motion", ["Random", "Zoom In", "Zoom Out", "Pan Left", "Pan Right"], key="cloud_story_motion")
    soundtrack = st.file_uploader("Optional background music", type=["mp3", "wav", "m4a", "aac", "ogg"], key="cloud_story_music")
    if st.button("🚀 Generate Complete AI Video", use_container_width=True, key="generate_cloud_story_video"):
        if not story_prompt.strip():
            st.warning("Enter a video idea first.")
        else:
            resolution = (1280, 720) if story_resolution_label == "720p" else (1920, 1080)
            progress = st.progress(0, text="Preparing scene prompts...")
            try:
                with st.spinner(f"Generating {scene_count} AI scenes and assembling your video..."):
                    scene_prompts = generate_prompt_scenes(story_prompt.strip(), scene_count)
                    scene_uploads = []
                    for scene_index, scene_prompt in enumerate(scene_prompts):
                        progress.progress((scene_index + 1) / (scene_count + 1), text=f"Generating scene {scene_index + 1}/{scene_count}...")
                        scene_bytes = cloudflare_generate_image(scene_prompt)
                        scene_uploads.append(CloudImageUpload(f"scene_{scene_index + 1}.png", scene_bytes))
                    progress.progress(0.9, text="Assembling video...")
                    final_video = create_slideshow(scene_uploads, story_duration, resolution, music_file=soundtrack, motion_effect=story_motion)
                progress.progress(1.0, text="Video finished!")
                st.session_state["clipnova_prompt_video"] = final_video
                st.session_state["clipnova_prompt_video_scenes"] = [x.getvalue() for x in scene_uploads]
                save_project("AI Prompt Video", final_video, "Cloud AI Prompt Video")
                st.success("Your video was generated successfully!")
            except Exception as error:
                st.error("Video generation failed. Check your Cloudflare API limit, network, or FFmpeg.")
                st.code(str(error))
            finally:
                progress.empty()
    if st.session_state.get("clipnova_prompt_video"):
        st.subheader("🎉 Your Generated Video")
        st.video(st.session_state["clipnova_prompt_video"])
        st.download_button("⬇️ Download Final MP4", data=st.session_state["clipnova_prompt_video"], file_name="clipnova_ai_story_video.mp4", mime="video/mp4", use_container_width=True, key="download_cloud_story_video")
        with st.expander("View generated scene images"):
            for scene_number, scene_bytes in enumerate(st.session_state.get("clipnova_prompt_video_scenes", []), start=1):
                st.image(scene_bytes, caption=f"Scene {scene_number}", use_container_width=True)

# ============================================================
# IMAGE TO VIDEO SLIDESHOW
# ============================================================

elif selected_page == "Image to Video":
    st.title("🖼️ Image to Video")
    st.markdown("Create a cinematic slideshow from your images.")
    uploaded_images = st.file_uploader(
        "Upload images", type=["jpg", "jpeg", "png"],
        accept_multiple_files=True, key="slideshow_images"
    )
    if uploaded_images:
        st.subheader("Image Preview")
        preview_columns = st.columns(3)
        for index, image_file in enumerate(uploaded_images):
            with preview_columns[index % 3]:
                st.image(image_file, caption=image_file.name, use_container_width=True)
    st.divider()
    col1, col2 = st.columns(2)
    with col1:
        duration_option = st.selectbox("Total Video Duration", ["15 seconds", "30 seconds", "60 seconds", "Custom"])
    with col2:
        resolution_option = st.selectbox("Resolution", ["720p", "1080p"])
    if duration_option == "Custom":
        total_duration = st.number_input("Enter duration in seconds", min_value=5, max_value=600, value=30)
    elif duration_option == "15 seconds":
        total_duration = 15
    elif duration_option == "30 seconds":
        total_duration = 30
    else:
        total_duration = 60
    resolution = (1280, 720) if resolution_option == "720p" else (1920, 1080)
    motion_effect = st.selectbox("🎥 Image Motion Effect", ["Zoom In", "Zoom Out", "Pan Left", "Pan Right", "Random", "None"])
    music_file = st.file_uploader("🎵 Upload background music (optional)", type=["mp3", "wav", "aac", "m4a", "ogg"], key="slideshow_music")
    if music_file:
        st.audio(music_file)
    if st.button("🎬 Create Slideshow Video", use_container_width=True):
        if not uploaded_images:
            st.warning("Please upload at least one image.")
        else:
            try:
                with st.spinner("Creating your slideshow... Please wait."):
                    video_bytes = create_slideshow(uploaded_images, total_duration, resolution, music_file, motion_effect)
                st.success("Slideshow created successfully!")
                st.video(video_bytes)
                st.download_button("⬇️ Download Slideshow", data=video_bytes, file_name="clipnova_slideshow.mp4", mime="video/mp4", use_container_width=True)
                save_project("Image Slideshow", video_bytes, "Image to Video")
            except Exception as error:
                st.error("Slideshow generation failed.")
                st.code(str(error))

# ============================================================
# VIDEO EDITOR
# ============================================================

elif selected_page == "Video Editor":
    st.title("✂️ Video Editor")
    st.markdown("Combine multiple video clips into a single video.")
    uploaded_videos = st.file_uploader("Upload video clips", type=["mp4", "mov", "avi", "mkv"], accept_multiple_files=True, key="merge_videos")
    if uploaded_videos:
        st.subheader("Uploaded Videos")
        for index, video in enumerate(uploaded_videos):
            st.write(f"{index + 1}. {video.name}")
    col1, col2 = st.columns(2)
    with col1:
        output_duration = st.selectbox("Final Video Duration", [15, 30, 60, 120], format_func=lambda x: f"{x} seconds")
    with col2:
        resolution_option = st.selectbox("Output Resolution", ["720p", "1080p"], key="merge_resolution")
    resolution = (1280, 720) if resolution_option == "720p" else (1920, 1080)
    if st.button("🎬 Merge Videos", use_container_width=True):
        if not uploaded_videos:
            st.warning("Upload at least one video.")
        else:
            try:
                with st.spinner("Merging videos... Please wait."):
                    video_bytes = merge_videos(uploaded_videos, output_duration, resolution)
                st.success("Videos merged successfully!")
                st.video(video_bytes)
                st.download_button("⬇️ Download Merged Video", data=video_bytes, file_name="clipnova_merged_video.mp4", mime="video/mp4", use_container_width=True)
                save_project("Merged Video", video_bytes, "Video Editor")
            except Exception as error:
                st.error("Video merging failed.")
                st.code(str(error))

# ============================================================
# WAN 2.2 AI VIDEO PAGE
# ============================================================

elif selected_page == "Wan 2.2 AI Video":
    st.title("🎬 Wan 2.2 AI Video Generator")
    st.markdown("Animate a still image into a short video using cloud-hosted Wan 2.2.")
    st.info("Cloud GPU processing is used. Your computer does not need an NVIDIA GPU. The public Space may have a queue or temporary outages.")
    uploaded_wan_image = st.file_uploader("Upload an image to animate", type=["png", "jpg", "jpeg", "webp"], key="wan22_image_upload")
    if uploaded_wan_image:
        st.subheader("Input Image")
        st.image(uploaded_wan_image, use_container_width=True)
    wan_prompt = st.text_area(
        "Describe how the image should move",
        placeholder="Example: The camera slowly moves forward. Hair and clothing move gently in the breeze, with natural realistic motion.",
        height=130, key="wan22_prompt"
    )
    c1, c2 = st.columns(2)
    with c1:
        wan_duration = st.slider("Video duration (seconds)", 0.5, 5.0, 2.0, 0.5, key="wan22_duration")
    with c2:
        wan_steps = st.slider("Generation steps", 4, 12, 6, 1, key="wan22_steps")
    wan_negative_prompt = st.text_input("Negative prompt", value="blurry, distorted, flickering, text, watermark", key="wan22_negative_prompt")
    wan_random_seed = st.checkbox("Randomize seed", value=True, key="wan22_random_seed")
    wan_seed = st.number_input("Seed", min_value=0, max_value=2147483647, value=42, step=1, disabled=wan_random_seed, key="wan22_seed")
    if st.button("🚀 Generate Wan 2.2 Video", use_container_width=True, key="wan22_generate_button"):
        if uploaded_wan_image is None:
            st.warning("Please upload an image first.")
        elif not wan_prompt.strip():
            st.warning("Please describe the movement you want.")
        else:
            try:
                with st.spinner("Connecting to Wan 2.2 cloud GPU and generating your video. This may take several minutes..."):
                    video_bytes, returned_seed = wan22_generate_video(
                        uploaded_image=uploaded_wan_image,
                        prompt=wan_prompt.strip(),
                        steps=wan_steps,
                        duration_seconds=wan_duration,
                        negative_prompt=wan_negative_prompt,
                        seed=int(wan_seed),
                        randomize_seed=wan_random_seed
                    )
                st.session_state["wan22_generated_video"] = video_bytes
                st.session_state["wan22_generated_seed"] = returned_seed
                save_project("Wan 2.2 AI Video", video_bytes, "Wan 2.2 Image to Video")
                st.success("Your Wan 2.2 video was generated successfully!")
            except Exception as error:
                st.error("Wan 2.2 video generation failed. The cloud Space may be busy or temporarily unavailable.")
                st.code(str(error))
    if st.session_state.get("wan22_generated_video"):
        st.divider()
        st.subheader("🎉 Generated Video")
        st.video(st.session_state["wan22_generated_video"])
        st.caption(f"Generation seed: {st.session_state.get('wan22_generated_seed', 'Unknown')}")
        st.download_button("⬇️ Download Wan 2.2 Video", data=st.session_state["wan22_generated_video"], file_name="clipnova_wan22_video.mp4", mime="video/mp4", use_container_width=True, key="wan22_download_button")

# ============================================================
# BACKGROUND MUSIC PAGE
# ============================================================

elif selected_page == "Background Music":
    st.title("🎵 Background Music & Audio Control")
    st.markdown("Add music, balance audio, or fade music in and out.")
    audio_video = st.file_uploader("Upload a video", type=["mp4", "mov", "avi", "mkv"], key="background_music_video_upload")
    if audio_video:
        st.subheader("Video Preview")
        st.video(audio_video)
        background_track = st.file_uploader("Upload background music", type=["mp3", "wav", "aac", "m4a", "ogg"], key="background_music_audio_upload")
        if background_track:
            col_music, col_original = st.columns(2)
            with col_music:
                music_volume = st.slider("Background music volume", 0, 100, 35, 5, key="music_volume_slider")
            with col_original:
                original_volume = st.slider("Original video volume", 0, 100, 100, 5, key="original_volume_slider")
            mute_original = st.checkbox("Mute original video audio", value=False, key="mute_original_audio_checkbox")
            col_fade_in, col_fade_out = st.columns(2)
            with col_fade_in:
                fade_in_seconds = st.slider("Music fade-in (seconds)", 0.0, 10.0, 1.0, 0.5, key="music_fade_in_slider")
            with col_fade_out:
                fade_out_seconds = st.slider("Music fade-out (seconds)", 0.0, 10.0, 2.0, 0.5, key="music_fade_out_slider")
            st.caption("Music loops if shorter than the video and is cut to the video duration.")
            if st.button("🎵 Add Music to Video", use_container_width=True):
                try:
                    with st.spinner("Mixing audio with your video..."):
                        music_video_bytes = add_background_music(audio_video, background_track, music_volume, original_volume, mute_original, fade_in_seconds, fade_out_seconds)
                    st.success("Background music added successfully!")
                    st.video(music_video_bytes)
                    st.download_button("⬇️ Download Video with Music", data=music_video_bytes, file_name="clipnova_background_music.mp4", mime="video/mp4", use_container_width=True)
                    save_project("Video with Background Music", music_video_bytes, "Background Music")
                except Exception as error:
                    st.error("Could not add background music to this video.")
                    st.code(str(error))
        else:
            st.info("Upload an audio track above to configure music and audio levels.")
    else:
        st.info("Upload a video to get started.")

# ============================================================
# TEXT OVERLAY PAGE
# ============================================================

elif selected_page == "Text Overlay":
    st.title("📝 Text Overlay")
    st.markdown("Add a title, caption, or custom text directly onto your video.")
    overlay_video = st.file_uploader("Upload a video", type=["mp4", "mov", "avi", "mkv"], key="text_overlay_upload")
    if overlay_video:
        st.subheader("Original Video")
        st.video(overlay_video)
        overlay_text = st.text_input("Text to display", placeholder="Enter your title or caption")
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            overlay_size = st.slider("Text size", 18, 96, 42)
        with col_b:
            overlay_color = st.selectbox("Text color", ["white", "yellow", "red", "blue", "green", "cyan"])
        with col_c:
            overlay_position = st.selectbox("Position", ["Top", "Center", "Bottom"], index=2)
        if st.button("📝 Add Text to Video", use_container_width=True):
            if not overlay_text.strip():
                st.warning("Please enter the text you want to add.")
            else:
                try:
                    with st.spinner("Adding text to your video..."):
                        overlay_bytes = add_text_overlay(overlay_video, overlay_text, overlay_size, overlay_color, overlay_position)
                    st.success("Text added successfully!")
                    st.video(overlay_bytes)
                    st.download_button("⬇️ Download Video with Text", data=overlay_bytes, file_name="clipnova_text_overlay.mp4", mime="video/mp4", use_container_width=True)
                    save_project("Text Overlay Video", overlay_bytes, "Text Overlay")
                except Exception as error:
                    st.error("Could not add text to this video.")
                    st.code(str(error))
    else:
        st.info("Upload a video to start adding text.")

# ============================================================
# VIDEO TRIMMER
# ============================================================

elif selected_page == "Video Trimmer":
    st.title("✂️ Video Trimmer")
    st.markdown("Cut unwanted parts from a video and export the selected section.")
    uploaded_trim_video = st.file_uploader("Upload a video to trim", type=["mp4", "mov", "avi", "mkv"], key="trim_video_upload")
    if uploaded_trim_video:
        st.subheader("Video Preview")
        st.video(uploaded_trim_video)
        with tempfile.TemporaryDirectory() as temp_dir:
            trim_input_path = os.path.join(temp_dir, "trim_info_video")
            save_uploaded_file(uploaded_trim_video, trim_input_path)
            original_duration = get_video_duration(trim_input_path)
        if original_duration <= 0:
            st.error("Could not read the video's duration. Please try another video.")
        else:
            st.metric("Original Video Duration", f"{original_duration:.2f} seconds")
            st.markdown("### Choose the portion to keep")
            col_start, col_end = st.columns(2)
            with col_start:
                start_time = st.number_input("Start time (seconds)", min_value=0.0, max_value=float(original_duration), value=0.0, step=0.1, key="trim_start_time")
            with col_end:
                end_time = st.number_input("End time (seconds)", min_value=0.0, max_value=float(original_duration), value=float(original_duration), step=0.1, key="trim_end_time")
            if end_time > start_time:
                st.info(f"Selected duration: {end_time - start_time:.2f} seconds")
            else:
                st.warning("End time must be greater than start time.")
            if st.button("✂️ Trim Video", use_container_width=True):
                if end_time <= start_time:
                    st.error("Please set an end time greater than the start time.")
                else:
                    try:
                        with st.spinner("Trimming your video..."):
                            trimmed_video_bytes = trim_video(uploaded_trim_video, start_time, end_time)
                        st.success("Video trimmed successfully!")
                        st.video(trimmed_video_bytes)
                        st.download_button("⬇️ Download Trimmed Video", data=trimmed_video_bytes, file_name="clipnova_trimmed_video.mp4", mime="video/mp4", use_container_width=True)
                        save_project("Trimmed Video", trimmed_video_bytes, "Video Trimmer")
                    except Exception as error:
                        st.error("Video trimming failed.")
                        st.code(str(error))
    else:
        st.info("Upload a video above to preview it and choose the section to trim.")

# ============================================================
# MY PROJECTS
# ============================================================

elif selected_page == "My Projects":
    st.title("📁 My Projects")
    projects = st.session_state.projects
    if not projects:
        st.info("You haven't created any videos yet.")
    else:
        st.metric("Total Projects", len(projects))
        for index, project in enumerate(projects):
            with st.expander(f"🎬 {project['name']} — {project['type']}"):
                st.video(project["video"])
                st.download_button(
                    "⬇️ Download Project",
                    data=project["video"],
                    file_name=f"clipnova_project_{index + 1}.mp4",
                    mime="video/mp4",
                    key=f"project_download_{index}"
                )

# ============================================================
# FOOTER
# ============================================================

st.divider()
st.markdown("""
<div style="text-align:center; color:#929bb8;">
🎬 ClipNova AI Video Studio<br>
Built with Streamlit, Python, FFmpeg and Ollama
</div>
""", unsafe_allow_html=True)
