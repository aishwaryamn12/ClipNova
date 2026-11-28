import os
import json
import random
import tempfile
import subprocess
import urllib.request

import streamlit as st
import imageio_ffmpeg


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


# ============================================================
# CSS
# ============================================================

st.markdown("""
<style>

.stApp {
    background: linear-gradient(135deg, #0b1020, #15172b);
    color: white;
}

[data-testid="stSidebar"] {
    background-color: #101426;
}

h1, h2, h3 {
    color: white;
}

div.stButton > button {
    border-radius: 12px;
    background: linear-gradient(90deg, #7158ff, #a855f7);
    color: white;
    border: none;
    min-height: 45px;
    font-weight: bold;
}

div.stButton > button:hover {
    border: 1px solid #a78bfa;
    color: white;
}

div[data-testid="stMetric"] {
    background: #1c2138;
    padding: 18px;
    border-radius: 12px;
}

.card {
    background: #1b2036;
    padding: 22px;
    border-radius: 16px;
    border: 1px solid #303653;
    margin-bottom: 15px;
}

.hero {
    padding: 35px;
    border-radius: 20px;
    background: linear-gradient(120deg, #5b4bdb, #9333ea);
    margin-bottom: 20px;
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


# ============================================================
# NAVIGATION CALLBACK
# ============================================================

def navigate(page):
    st.session_state.sidebar_page = page


# ============================================================
# OLLAMA FUNCTIONS
# ============================================================

def check_ollama():

    try:

        response = urllib.request.urlopen(
            OLLAMA_URL,
            timeout=3
        )

        return response.status == 200

    except Exception:

        return False


def get_ollama_models():

    try:

        response = urllib.request.urlopen(
            OLLAMA_URL + "/api/tags",
            timeout=5
        )

        data = json.loads(
            response.read().decode("utf-8")
        )

        return [
            model["name"]
            for model in data.get("models", [])
        ]

    except Exception:

        return []


def ollama_generate(model, prompt):

    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        OLLAMA_URL + "/api/generate",
        data=data,
        headers={
            "Content-Type": "application/json"
        }
    )

    response = urllib.request.urlopen(
        request,
        timeout=300
    )

    result = json.loads(
        response.read().decode("utf-8")
    )

    return result.get("response", "")


# ============================================================
# FILE FUNCTIONS
# ============================================================

def save_uploaded_file(uploaded_file, path):

    with open(path, "wb") as file:

        file.write(
            uploaded_file.getbuffer()
        )


# ============================================================
# FFMPEG
# ============================================================

def run_ffmpeg(command):

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

    if result.returncode != 0:

        raise RuntimeError(
            result.stderr[-4000:]
        )

    return result


# ============================================================
# VIDEO INFORMATION
# ============================================================

def get_video_duration(video_path):

    command = [
        FFMPEG,
        "-i",
        video_path
    ]

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

    import re

    match = re.search(
        r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)",
        result.stderr
    )

    if match:

        hours = int(match.group(1))
        minutes = int(match.group(2))
        seconds = float(match.group(3))

        return (
            hours * 3600
            + minutes * 60
            + seconds
        )

    return 0


def video_has_audio(video_path):

    command = [
        FFMPEG,
        "-i",
        video_path
    ]

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

    return "Audio:" in result.stderr




# ============================================================
# VIDEO TRIMMING
# ============================================================

def trim_video(uploaded_video, start_time, end_time):
    """Trim a video between start_time and end_time (seconds)."""
    if end_time <= start_time:
        raise ValueError("End time must be greater than start time.")

    with tempfile.TemporaryDirectory() as temp_dir:
        input_path = os.path.join(temp_dir, "trim_input.mp4")
        output_path = os.path.join(temp_dir, "trimmed_output.mp4")
        save_uploaded_file(uploaded_video, input_path)

        has_audio = video_has_audio(input_path)
        trim_duration = end_time - start_time

        command = [
            FFMPEG, "-y",
            "-ss", str(start_time),
            "-i", input_path,
            "-t", str(trim_duration),
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
        ]

        if has_audio:
            command += [
                "-c:a", "aac",
                "-b:a", "128k",
                "-ar", "48000",
                "-ac", "2",
            ]
        else:
            command += ["-an"]

        command.append(output_path)
        run_ffmpeg(command)

        with open(output_path, "rb") as file:
            trimmed_bytes = file.read()

    return trimmed_bytes


# ============================================================
# TEXT OVERLAY
# ============================================================

def add_text_overlay(uploaded_video, overlay_text, font_size, font_color, position):
    """Add text to the full video using FFmpeg drawtext (Windows-safe)."""
    with tempfile.TemporaryDirectory() as temp_dir:
        input_path = os.path.join(temp_dir, "overlay_input.mp4")
        output_path = os.path.join(temp_dir, "overlay_output.mp4")
        text_path = os.path.join(temp_dir, "overlay_text.txt")
        save_uploaded_file(uploaded_video, input_path)
        has_audio = video_has_audio(input_path)

        # Use a text file so quotes, colons, commas, percent signs, and Unicode
        # in the user's caption don't need complicated drawtext escaping.
        with open(text_path, "w", encoding="utf-8") as text_file:
            text_file.write(overlay_text)

        # FFmpeg filter paths must escape Windows drive-letter colons.
        def escape_filter_path(path):
            return os.path.abspath(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")

        font_path = escape_filter_path(r"C:\Windows\Fonts\arial.ttf")
        text_file_path = escape_filter_path(text_path)

        positions = {
            "Top": "x=(w-text_w)/2:y=40",
            "Center": "x=(w-text_w)/2:y=(h-text_h)/2",
            "Bottom": "x=(w-text_w)/2:y=h-text_h-40",
        }
        draw_filter = (
            f"drawtext=fontfile='{font_path}':textfile='{text_file_path}':"
            f"fontsize={int(font_size)}:fontcolor={font_color}:"
            f"borderw=2:bordercolor=black:{positions[position]}"
        )

        command = [
            FFMPEG, "-y", "-i", input_path,
            "-vf", draw_filter,
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        ]
        if has_audio:
            command += ["-c:a", "aac", "-b:a", "128k"]
        else:
            command += ["-an"]
        command.append(output_path)
        run_ffmpeg(command)
        with open(output_path, "rb") as file:
            result_bytes = file.read()
    return result_bytes


# ============================================================
# VIDEO MERGER
# ============================================================

def merge_videos(
    uploaded_videos,
    output_duration,
    resolution
):

    width, height = resolution

    if not uploaded_videos:

        raise ValueError(
            "Upload at least one video."
        )

    segment_duration = (
        output_duration / len(uploaded_videos)
    )

    with tempfile.TemporaryDirectory() as temp_dir:

        normalized_files = []

        # Process videos
        for index, uploaded_video in enumerate(
            uploaded_videos
        ):

            input_path = os.path.join(
                temp_dir,
                f"input_{index}.mp4"
            )

            output_path = os.path.join(
                temp_dir,
                f"segment_{index}.mp4"
            )

            save_uploaded_file(
                uploaded_video,
                input_path
            )

            has_audio = video_has_audio(
                input_path
            )

            command = [
                FFMPEG,
                "-y",
                "-stream_loop",
                "-1",
                "-i",
                input_path
            ]

            # Add silence for videos without audio
            if not has_audio:

                command += [
                    "-f",
                    "lavfi",
                    "-i",
                    "anullsrc=channel_layout=stereo:sample_rate=48000"
                ]

            video_filter = (
                f"scale={width}:{height}:"
                "force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
                "fps=30,"
                "format=yuv420p"
            )

            command += [
                "-vf",
                video_filter,
                "-t",
                str(segment_duration),
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-movflags",
                "+faststart",
                output_path
            ]

            run_ffmpeg(command)

            normalized_files.append(
                output_path
            )

        # Create concat list
        concat_path = os.path.join(
            temp_dir,
            "concat.txt"
        )

        with open(
            concat_path,
            "w",
            encoding="utf-8"
        ) as concat_file:

            for video_path in normalized_files:

                safe_path = video_path.replace(
                    "\\",
                    "/"
                )

                concat_file.write(
                    f"file '{safe_path}'\n"
                )

        # Combine all videos
        final_path = os.path.join(
            temp_dir,
            "final_video.mp4"
        )

        command = [
            FFMPEG,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            concat_path,
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            final_path
        ]

        run_ffmpeg(command)

        # Read final video
        with open(
            final_path,
            "rb"
        ) as file:

            final_bytes = file.read()

    return final_bytes


# ============================================================
# IMAGE TO VIDEO SLIDESHOW
# ============================================================

def create_slideshow(
    uploaded_images,
    total_duration,
    resolution,
    music_file=None,
    motion_effect="Zoom In"
):

    width, height = resolution

    fps = 30

    image_duration = (
        total_duration / len(uploaded_images)
    )

    frames = max(
        1,
        int(image_duration * fps)
    )

    fade_duration = min(
        0.5,
        image_duration / 2
    )

    fade_out_start = max(
        0,
        image_duration - fade_duration
    )

    effects = [
        "Zoom In",
        "Zoom Out",
        "Pan Left",
        "Pan Right"
    ]

    with tempfile.TemporaryDirectory() as temp_dir:

        segment_files = []

        # Create video from every image
        for index, image_file in enumerate(
            uploaded_images
        ):

            image_extension = os.path.splitext(
                image_file.name
            )[1].lower()

            if not image_extension:

                image_extension = ".jpg"

            image_path = os.path.join(
                temp_dir,
                f"image_{index}{image_extension}"
            )

            segment_path = os.path.join(
                temp_dir,
                f"segment_{index}.mp4"
            )

            save_uploaded_file(
                image_file,
                image_path
            )

            # Select effect
            if motion_effect == "Random":

                effect = random.choice(
                    effects
                )

            else:

                effect = motion_effect

            # ZOOM IN
            if effect == "Zoom In":

                zoom_filter = (
                    "zoompan="
                    "z='min(1+on/1800,1.15)':"
                    "x='iw/2-(iw/zoom/2)':"
                    "y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:"
                    f"s={width}x{height}:"
                    "fps=30"
                )

            # ZOOM OUT
            elif effect == "Zoom Out":

                zoom_filter = (
                    "zoompan="
                    "z='max(1.15-on/1800,1.0)':"
                    "x='iw/2-(iw/zoom/2)':"
                    "y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:"
                    f"s={width}x{height}:"
                    "fps=30"
                )

            # PAN LEFT
            elif effect == "Pan Left":

                denominator = max(
                    frames - 1,
                    1
                )

                zoom_filter = (
                    "zoompan="
                    "z='1.10':"
                    "x='(iw-iw/zoom)*(1-on/"
                    f"{denominator})':"
                    "y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:"
                    f"s={width}x{height}:"
                    "fps=30"
                )

            # PAN RIGHT
            elif effect == "Pan Right":

                denominator = max(
                    frames - 1,
                    1
                )

                zoom_filter = (
                    "zoompan="
                    "z='1.10':"
                    "x='(iw-iw/zoom)*on/"
                    f"{denominator}':"
                    "y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:"
                    f"s={width}x{height}:"
                    "fps=30"
                )

            # NO MOTION
            else:

                zoom_filter = (
                    "zoompan="
                    "z='1.0':"
                    "x='iw/2-(iw/zoom/2)':"
                    "y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:"
                    f"s={width}x{height}:"
                    "fps=30"
                )

            # Video filter
            video_filter = (
                f"scale={width * 2}:{height * 2}:"
                "force_original_aspect_ratio=increase,"
                f"crop={width * 2}:{height * 2},"
                f"{zoom_filter},"
                f"fade=t=in:st=0:d={fade_duration},"
                f"fade=t=out:st={fade_out_start}:d={fade_duration},"
                "format=yuv420p"
            )

            # FFmpeg command
            command = [
                FFMPEG,
                "-y",
                "-loop",
                "1",
                "-i",
                image_path,
                "-vf",
                video_filter,
                "-t",
                str(image_duration),
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-r",
                "30",
                "-movflags",
                "+faststart",
                segment_path
            ]

            run_ffmpeg(command)

            segment_files.append(
                segment_path
            )

        # Create concat file
        concat_path = os.path.join(
            temp_dir,
            "concat.txt"
        )

        with open(
            concat_path,
            "w",
            encoding="utf-8"
        ) as concat_file:

            for segment in segment_files:

                safe_path = segment.replace(
                    "\\",
                    "/"
                )

                concat_file.write(
                    f"file '{safe_path}'\n"
                )

        # Combine slideshow segments
        slideshow_path = os.path.join(
            temp_dir,
            "slideshow.mp4"
        )

        concat_command = [
            FFMPEG,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            concat_path,
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-movflags",
            "+faststart",
            slideshow_path
        ]

        run_ffmpeg(
            concat_command
        )

        # Add background music
        final_path = os.path.join(
            temp_dir,
            "final_slideshow.mp4"
        )

        if music_file is not None:

            # Preserve music extension
            music_extension = os.path.splitext(
                music_file.name
            )[1]

            music_path = os.path.join(
                temp_dir,
                "background_music" + music_extension
            )

            save_uploaded_file(
                music_file,
                music_path
            )

            music_command = [
                FFMPEG,
                "-y",
                "-i",
                slideshow_path,
                "-stream_loop",
                "-1",
                "-i",
                music_path,
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-t",
                str(total_duration),
                "-shortest",
                "-movflags",
                "+faststart",
                final_path
            ]

            run_ffmpeg(
                music_command
            )

        else:

            final_command = [
                FFMPEG,
                "-y",
                "-i",
                slideshow_path,
                "-t",
                str(total_duration),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                final_path
            ]

            run_ffmpeg(
                final_command
            )

        # Read final video
        with open(
            final_path,
            "rb"
        ) as file:

            final_bytes = file.read()

    return final_bytes


# ============================================================
# SAVE PROJECT
# ============================================================

def save_project(
    name,
    video_bytes,
    project_type
):

    st.session_state.projects.append({
        "name": name,
        "type": project_type,
        "video": video_bytes
    })


# ============================================================
# SIDEBAR NAVIGATION
# ============================================================

pages = [
    "Dashboard",
    "AI Video Generator",
    "Image to Video",
    "Video Editor",
    "Video Trimmer",
    "Text Overlay",
    "My Projects"
]

st.sidebar.title("🎬 ClipNova")

st.sidebar.markdown(
    "### AI Video Studio"
)

selected_page = st.sidebar.radio(
    "Navigation",
    pages,
    key="sidebar_page"
)


# ============================================================
# OLLAMA STATUS
# ============================================================

ollama_connected = check_ollama()

if ollama_connected:

    st.sidebar.success(
        "🟢 Ollama Connected"
    )

    models = get_ollama_models()

    st.session_state.ollama_models = models

    if models:

        st.sidebar.markdown(
            "**Installed Models**"
        )

        for model in models:

            st.sidebar.write(
                "• " + model
            )

    else:

        st.sidebar.info(
            "Ollama is running. No models installed."
        )

else:

    st.sidebar.error(
        "🔴 Ollama is not running"
    )

    st.sidebar.caption(
        "Open Ollama on your computer to connect."
    )

st.sidebar.divider()

st.sidebar.caption(
    "ClipNova AI Video Studio"
)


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

        st.markdown("""
        <div class="card">
            <h2>🎥 AI Video</h2>
            <p>Generate creative video concepts using AI.</p>
        </div>
        """, unsafe_allow_html=True)

    with col2:

        st.markdown("""
        <div class="card">
            <h2>🖼️ Image to Video</h2>
            <p>Turn your photos into animated slideshows.</p>
        </div>
        """, unsafe_allow_html=True)

    with col3:

        st.markdown("""
        <div class="card">
            <h2>✂️ Video Editor</h2>
            <p>Combine multiple video clips into one.</p>
        </div>
        """, unsafe_allow_html=True)

    st.subheader("Quick Start")

    col1, col2, col3 = st.columns(3)

    # ----------------------------------------------
    # NAVIGATION BUTTON 1
    # ----------------------------------------------

    with col1:

        st.button(
            "🎥 AI Video Generator",
            use_container_width=True,
            on_click=navigate,
            args=("AI Video Generator",)
        )

    # ----------------------------------------------
    # NAVIGATION BUTTON 2
    # ----------------------------------------------

    with col2:

        st.button(
            "🖼️ Create Slideshow",
            use_container_width=True,
            on_click=navigate,
            args=("Image to Video",)
        )

    # ----------------------------------------------
    # NAVIGATION BUTTON 3
    # ----------------------------------------------

    with col3:

        st.button(
            "✂️ Merge Videos",
            use_container_width=True,
            on_click=navigate,
            args=("Video Editor",)
        )

    # ----------------------------------------------
    # SYSTEM STATUS
    # ----------------------------------------------

    st.subheader("System Status")

    col1, col2 = st.columns(2)

    with col1:

        if ollama_connected:

            st.success(
                "Ollama is connected"
            )

        else:

            st.warning(
                "Ollama is not running"
            )

    with col2:

        st.success(
            "FFmpeg is ready"
        )

    st.metric(
        "Created Projects",
        len(st.session_state.projects)
    )


# ============================================================
# AI VIDEO GENERATOR
# ============================================================

elif selected_page == "AI Video Generator":

    st.title("🎥 AI Video Generator")

    st.markdown(
        "Write a prompt and use Ollama to improve your video idea."
    )

    prompt = st.text_area(
        "Describe your video",
        placeholder=(
            "Example: A cinematic sunset over the mountains "
            "with flying birds..."
        ),
        height=150
    )

    duration = st.selectbox(
        "Video Duration",
        [5, 10, 15, 30, 60]
    )

    available_models = (
        st.session_state.ollama_models
    )

    if ollama_connected and available_models:

        selected_model = st.selectbox(
            "Select Ollama Model",
            available_models
        )

        if st.button(
            "✨ Improve Video Prompt",
            use_container_width=True
        ):

            if not prompt.strip():

                st.warning(
                    "Enter a video prompt first."
                )

            else:

                enhanced_request = f"""
You are a professional cinematic video prompt writer.

Improve this video idea into a detailed video-generation prompt.

Include:
- Scene description
- Camera movement
- Lighting
- Atmosphere
- Visual style
- Subject movement

Keep the output focused on the video prompt.

Original idea:
{prompt}
"""

                try:

                    with st.spinner(
                        "Ollama is improving your prompt..."
                    ):

                        improved_prompt = ollama_generate(
                            selected_model,
                            enhanced_request
                        )

                    st.subheader(
                        "✨ Improved Prompt"
                    )

                    st.text_area(
                        "Your enhanced prompt",
                        value=improved_prompt,
                        height=220,
                        key="enhanced_prompt_result"
                    )

                except Exception as error:

                    st.error(
                        "Ollama prompt generation failed."
                    )

                    st.code(
                        str(error)
                    )

    elif not ollama_connected:

        st.warning(
            "Start Ollama to use local AI prompt enhancement."
        )

    else:

        st.warning(
            "Ollama is connected, but you haven't installed a model."
        )

    st.divider()

    st.subheader(
        "Video Rendering"
    )

    st.info(
        "Actual prompt-to-video rendering engine is not yet integrated. "
        "This page currently supports AI prompt enhancement "
        "when an Ollama model is available."
    )


# ============================================================
# IMAGE TO VIDEO
# ============================================================

elif selected_page == "Image to Video":

    st.title("🖼️ Image to Video")

    st.markdown(
        "Create a cinematic slideshow from your images."
    )

    uploaded_images = st.file_uploader(
        "Upload images",
        type=[
            "jpg",
            "jpeg",
            "png"
        ],
        accept_multiple_files=True,
        key="slideshow_images"
    )

    # IMAGE PREVIEW
    if uploaded_images:

        st.subheader(
            "Image Preview"
        )

        preview_columns = st.columns(3)

        for index, image_file in enumerate(
            uploaded_images
        ):

            with preview_columns[
                index % 3
            ]:

                st.image(
                    image_file,
                    caption=image_file.name,
                    use_container_width=True
                )

    st.divider()

    # VIDEO SETTINGS
    col1, col2 = st.columns(2)

    with col1:

        duration_option = st.selectbox(
            "Total Video Duration",
            [
                "15 seconds",
                "30 seconds",
                "60 seconds",
                "Custom"
            ]
        )

    with col2:

        resolution_option = st.selectbox(
            "Resolution",
            [
                "720p",
                "1080p"
            ]
        )

    # DURATION
    if duration_option == "Custom":

        total_duration = st.number_input(
            "Enter duration in seconds",
            min_value=5,
            max_value=600,
            value=30
        )

    elif duration_option == "15 seconds":

        total_duration = 15

    elif duration_option == "30 seconds":

        total_duration = 30

    else:

        total_duration = 60

    # RESOLUTION
    if resolution_option == "720p":

        resolution = (
            1280,
            720
        )

    else:

        resolution = (
            1920,
            1080
        )

    # MOTION EFFECT
    motion_effect = st.selectbox(
        "🎥 Image Motion Effect",
        [
            "Zoom In",
            "Zoom Out",
            "Pan Left",
            "Pan Right",
            "Random",
            "None"
        ]
    )

    # MUSIC
    music_file = st.file_uploader(
        "🎵 Upload background music (optional)",
        type=[
            "mp3",
            "wav",
            "aac",
            "m4a",
            "ogg"
        ],
        key="slideshow_music"
    )

    if music_file:

        st.audio(
            music_file
        )

    st.divider()

    # GENERATE SLIDESHOW
    if st.button(
        "🎬 Create Slideshow Video",
        use_container_width=True
    ):

        if not uploaded_images:

            st.warning(
                "Please upload at least one image."
            )

        else:

            try:

                with st.spinner(
                    "Creating your slideshow... Please wait."
                ):

                    video_bytes = create_slideshow(
                        uploaded_images,
                        total_duration,
                        resolution,
                        music_file,
                        motion_effect
                    )

                st.success(
                    "Slideshow created successfully!"
                )

                st.subheader(
                    "Video Preview"
                )

                st.video(
                    video_bytes
                )

                st.download_button(
                    label="⬇️ Download Slideshow",
                    data=video_bytes,
                    file_name="clipnova_slideshow.mp4",
                    mime="video/mp4",
                    use_container_width=True
                )

                save_project(
                    "Image Slideshow",
                    video_bytes,
                    "Image to Video"
                )

            except Exception as error:

                st.error(
                    "Slideshow generation failed."
                )

                st.code(
                    str(error)
                )


# ============================================================
# VIDEO EDITOR
# ============================================================

elif selected_page == "Video Editor":

    st.title("✂️ Video Editor")

    st.markdown(
        "Combine multiple video clips into a single video."
    )

    uploaded_videos = st.file_uploader(
        "Upload video clips",
        type=[
            "mp4",
            "mov",
            "avi",
            "mkv"
        ],
        accept_multiple_files=True,
        key="merge_videos"
    )

    # UPLOADED VIDEO LIST
    if uploaded_videos:

        st.subheader(
            "Uploaded Videos"
        )

        for index, video in enumerate(
            uploaded_videos
        ):

            st.write(
                f"{index + 1}. {video.name}"
            )

    # SETTINGS
    col1, col2 = st.columns(2)

    with col1:

        output_duration = st.selectbox(
            "Final Video Duration",
            [15, 30, 60, 120],
            format_func=lambda x: f"{x} seconds"
        )

    with col2:

        resolution_option = st.selectbox(
            "Output Resolution",
            [
                "720p",
                "1080p"
            ],
            key="merge_resolution"
        )

    if resolution_option == "720p":

        resolution = (
            1280,
            720
        )

    else:

        resolution = (
            1920,
            1080
        )

    st.divider()

    # MERGE VIDEOS
    if st.button(
        "🎬 Merge Videos",
        use_container_width=True
    ):

        if not uploaded_videos:

            st.warning(
                "Upload at least one video."
            )

        else:

            try:

                with st.spinner(
                    "Merging videos... Please wait."
                ):

                    video_bytes = merge_videos(
                        uploaded_videos,
                        output_duration,
                        resolution
                    )

                st.success(
                    "Videos merged successfully!"
                )

                st.subheader(
                    "Video Preview"
                )

                st.video(
                    video_bytes
                )

                st.download_button(
                    label="⬇️ Download Merged Video",
                    data=video_bytes,
                    file_name="clipnova_merged_video.mp4",
                    mime="video/mp4",
                    use_container_width=True
                )

                save_project(
                    "Merged Video",
                    video_bytes,
                    "Video Editor"
                )

            except Exception as error:

                st.error(
                    "Video merging failed."
                )

                st.code(
                    str(error)
                )




# ============================================================
# TEXT OVERLAY PAGE
# ============================================================

elif selected_page == "Text Overlay":

    st.title("📝 Text Overlay")
    st.markdown("Add a title, caption, or custom text directly onto your video.")

    overlay_video = st.file_uploader(
        "Upload a video",
        type=["mp4", "mov", "avi", "mkv"],
        key="text_overlay_upload"
    )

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
                        overlay_bytes = add_text_overlay(
                            overlay_video, overlay_text, overlay_size, overlay_color, overlay_position
                        )
                    st.success("Text added successfully!")
                    st.subheader("Preview")
                    st.video(overlay_bytes)
                    st.download_button(
                        "⬇️ Download Video with Text",
                        data=overlay_bytes,
                        file_name="clipnova_text_overlay.mp4",
                        mime="video/mp4",
                        use_container_width=True
                    )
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

    uploaded_trim_video = st.file_uploader(
        "Upload a video to trim",
        type=["mp4", "mov", "avi", "mkv"],
        key="trim_video_upload"
    )

    if uploaded_trim_video:
        st.subheader("Video Preview")
        st.video(uploaded_trim_video)

        # Determine the duration from a temporary file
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
                start_time = st.number_input(
                    "Start time (seconds)",
                    min_value=0.0,
                    max_value=float(original_duration),
                    value=0.0,
                    step=0.1,
                    key="trim_start_time"
                )

            with col_end:
                end_time = st.number_input(
                    "End time (seconds)",
                    min_value=0.0,
                    max_value=float(original_duration),
                    value=float(original_duration),
                    step=0.1,
                    key="trim_end_time"
                )

            if end_time > start_time:
                st.info(f"Selected duration: {end_time - start_time:.2f} seconds")
            else:
                st.warning("End time must be greater than start time.")

            if st.button("✂️ Trim Video", use_container_width=True):
                if end_time <= start_time:
                    st.error("Please set an end time greater than the start time.")
                else:
                    try:
                        with st.spinner("Trimming your video... Please wait."):
                            trimmed_video_bytes = trim_video(
                                uploaded_trim_video,
                                start_time,
                                end_time
                            )

                        st.success("Video trimmed successfully!")
                        st.subheader("Trimmed Video Preview")
                        st.video(trimmed_video_bytes)

                        st.download_button(
                            label="⬇️ Download Trimmed Video",
                            data=trimmed_video_bytes,
                            file_name="clipnova_trimmed_video.mp4",
                            mime="video/mp4",
                            use_container_width=True
                        )

                        save_project(
                            "Trimmed Video",
                            trimmed_video_bytes,
                            "Video Trimmer"
                        )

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

        st.info(
            "You haven't created any videos yet."
        )

    else:

        st.metric(
            "Total Projects",
            len(projects)
        )

        for index, project in enumerate(
            projects
        ):

            with st.expander(
                f"🎬 {project['name']} — {project['type']}"
            ):

                st.video(
                    project["video"]
                )

                st.download_button(
                    label="⬇️ Download Project",
                    data=project["video"],
                    file_name=(
                        f"clipnova_project_{index + 1}.mp4"
                    ),
                    mime="video/mp4",
                    key=f"project_download_{index}"
                )


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.markdown("""
<div style="text-align:center; color:#929bb8;">

🎬 ClipNova AI Video Studio

<br>

Built with Streamlit, Python, FFmpeg and Ollama

</div>
""", unsafe_allow_html=True)