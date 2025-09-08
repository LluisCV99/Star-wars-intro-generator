import os
import sys
import numpy as np
import cv2
import unicodedata
import subprocess

from moviepy import (
    ImageClip,
    TextClip,
    CompositeVideoClip,
    AudioFileClip,
    vfx,
    afx,
    concatenate_videoclips,
    CompositeAudioClip,
)

# ==============================================================================
#  1. CUSTOMIZE YOUR TEXT HERE
# ==============================================================================

INTRO_BLUE_TEXT = "A long time ago in a galaxy far,\nfar away...."
LOGO_TEXT = "STAR WARS"
EPISODE_TITLE = "  EPISODE III"
CRAWL_TITLE   = "\n   REVENGE OF THE SITH"
CRAWL_TEXT = """\n\nWar! The Republic is crumbling under attack by the ruthless Sith Lord, Count Dooku.
There are heroes on both sides. Evil is everywhere.
 
In a stunning move, the fiendish droid leader, General Grievous, has swept into the Republic capital and kidnapped Chancellor Palpatine, leader of the Galactic Senate.

As the Separatist Droid Army attempts to flee the besieged capital with their valuable hostage, two Jedi Knights lead a desperate mission to rescue the captive Chancellor...."""

# ==============================================================================
#  2. SCRIPT CONFIGURATION
# ==============================================================================
gpu_codec = "h264_nvenc"
W, H = 1920, 1080
FONT_LOGO = "Starjhol.ttf"
FONT_CRAWL = "NewsGothicStd-Bold.ttf"
INTRO_FONT = "ARIAL.ttf"
MUSIC_FILE = "theme.mp3"
BACKGROUND_IMAGE = "stars.jpg"
OUTPUT_FILE = "star_wars_intro.mp4"

INTRO_BLUE_TEXT_DURATION = 5.0
LOGO_APPEAR_DURATION = 2.0
LOGO_ZOOM_AWAY_DURATION = 3.0
CRAWL_DELAY = 0.0
CRAWL_OVERLAP = 3.0
CRAWL_PIXELS_PER_SECOND = 45
SANITIZE_CRAWL_TEXT = False

# ==============================================================================
#  3. FILE VALIDATION
# ==============================================================================

def check_files():
    assets = {
        "Background Image": BACKGROUND_IMAGE,
        "Music File": MUSIC_FILE,
        "Logo Font": FONT_LOGO,
        "Crawl Font": FONT_CRAWL,
        "Intro Font": INTRO_FONT,
    }
    missing = [f"'{p}' ({n})" for n, p in assets.items() if not os.path.exists(p)]
    if missing:
        print("❌ Critical Error: The following files are missing:")
        for m in missing: print(f"  - {m}")
        print("\nPlease ensure all required files are in the same folder as this script.")
        sys.exit(1)

# ==============================================================================
#  4. VIDEO GENERATION LOGIC
# ==============================================================================

def is_codec_available(codec_name: str) -> bool:
    try:
        result = subprocess.run(
            ['ffmpeg', '-codecs'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='ignore'
        )
        if result.returncode != 0:
            return False
        return f" (encoders: {codec_name} " in result.stdout
    except FileNotFoundError:
        print("⚠️ Warning: 'ffmpeg' not found. Cannot check codec availability.")
        return False

def _perspective_M(w, h):
    top_w = 0.60 * w
    x_top = (w - top_w) / 2.0
    y_top = 0.22 * h
    src = np.float32(np.array([[0,0],[w,0],[w,h],[0,h]]))
    dst = np.float32(np.array([[x_top, y_top], [w - x_top, y_top], [w, h], [0, h]]))
    return cv2.getPerspectiveTransform(src, dst)

def apply_perspective_rgb(frame: np.ndarray) -> np.ndarray:
    if frame.ndim == 2:
        frame = np.stack([frame]*3, axis=-1)
    if frame.shape[2] == 4:
        frame = cv2.cvtColor(frame, cv2.COLOR_RGBA2RGB)
    h, w, _ = frame.shape
    M = _perspective_M(w, h)
    return cv2.warpPerspective(frame, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

def apply_perspective_mask(frame: np.ndarray) -> np.ndarray:
    if frame.ndim == 3:
        frame = frame[:, :, 0]
    h, w = frame.shape[:2]
    M = _perspective_M(w, h)
    warped = cv2.warpPerspective(frame.astype(np.float32), M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return np.clip(warped, 0.0, 1.0)

def warp_clip_with_mask(clip):
    warped = clip.image_transform(apply_perspective_rgb)
    if getattr(clip, "mask", None) is not None:
        warped_mask = clip.mask.image_transform(apply_perspective_mask)
        warped = warped.with_mask(warped_mask)
    return warped

def sanitize_for_starwars(text: str) -> str:
    t = text.replace("…", "...")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return t

def create_star_wars_intro():
    check_files()
    print("\n🎬 Starting Star Wars intro generation...")

    print("📸 Loading background...")
    bg_img = ImageClip(BACKGROUND_IMAGE).resized(height=H)
    background = CompositeVideoClip([bg_img.with_position(("center","center"))], size=(W, H))
    theme = AudioFileClip(MUSIC_FILE)
    
    print("✏️  Creating intro text...")
    intro_clip = (
        TextClip(text=INTRO_BLUE_TEXT, color="#4ee4fa", font=INTRO_FONT, font_size=70, method="caption", text_align="center", size=(W, H), bg_color=None)
        .with_duration(INTRO_BLUE_TEXT_DURATION)
        .with_effects([vfx.FadeIn(0.8), vfx.FadeOut(0.6)])
    )

    print("⭐ Creating logo...")
    logo_clip_text = TextClip(
        text=LOGO_TEXT,
        color="yellow",
        font=FONT_LOGO,
        font_size=320,
        method="caption",
        size=(int(W*0.9), int(H*0.8)),
        text_align="center",
        bg_color=None,
    )
    logo_static = logo_clip_text.with_duration(LOGO_APPEAR_DURATION).with_effects([vfx.FadeIn(0.5)])
    
    logo_zoom = (logo_clip_text.resized(lambda t: max(1.0 - (t/LOGO_ZOOM_AWAY_DURATION)*0.9, 0.05))
                 .with_duration(LOGO_ZOOM_AWAY_DURATION)
                 .with_effects([vfx.FadeOut(1.2)]))
    
    logo_part1 = CompositeVideoClip([logo_static.with_position("center")], size=(W, H)).with_duration(LOGO_APPEAR_DURATION)
    logo_part2 = CompositeVideoClip([logo_zoom.with_position("center")], size=(W, H)).with_duration(LOGO_ZOOM_AWAY_DURATION)
    logo_clip = concatenate_videoclips([logo_part1, logo_part2]).with_start(INTRO_BLUE_TEXT_DURATION)

    print("📜 Creating crawl text...")
    if SANITIZE_CRAWL_TEXT:
        ep = sanitize_for_starwars(EPISODE_TITLE).upper()
        ct = sanitize_for_starwars(CRAWL_TITLE).upper()
        cx = sanitize_for_starwars(CRAWL_TEXT).upper()
    else:
        ep, ct, cx = EPISODE_TITLE.upper(), CRAWL_TITLE.upper(), CRAWL_TEXT

    full_crawl_text = f"{ep}\n{ct}\n\n{cx}"

    crawl_text_clip = TextClip(
        text=full_crawl_text,
        color="yellow",
        font=FONT_CRAWL,
        font_size=70,
        method="caption",
        text_align="center",
        interline=18,
        size=(W, None),
        bg_color=None
    )

    crawl_text_h = crawl_text_clip.h
    
    total_travel_distance = H + crawl_text_h
    CRAWL_DURATION = total_travel_distance / CRAWL_PIXELS_PER_SECOND
    print(f"ℹ️  Calculated crawl duration: {CRAWL_DURATION:.2f} seconds.")

    total_duration = INTRO_BLUE_TEXT_DURATION + LOGO_APPEAR_DURATION + LOGO_ZOOM_AWAY_DURATION - CRAWL_OVERLAP + CRAWL_DELAY + CRAWL_DURATION
    
    background = background.with_duration(total_duration)
    audio = CompositeAudioClip([theme.with_start(5)]).with_duration(total_duration)

    def crawl_y(t):
        return H - (H + crawl_text_h + 220) * (t / CRAWL_DURATION)

    scrolling_canvas = CompositeVideoClip(
        [crawl_text_clip.with_position(lambda t: ("center", crawl_y(t)))],
        size=(W, H),
        bg_color=None
    ).with_duration(CRAWL_DURATION)

    print("🎨 Applying 3D perspective effect...")
    crawl_with_perspective = warp_clip_with_mask(scrolling_canvas)

    crawl_start_time = intro_clip.duration + LOGO_APPEAR_DURATION + LOGO_ZOOM_AWAY_DURATION - CRAWL_OVERLAP + CRAWL_DELAY
    if crawl_start_time < intro_clip.duration:
        crawl_start_time = intro_clip.duration

    final_crawl = crawl_with_perspective.with_start(crawl_start_time).with_duration(CRAWL_DURATION).with_effects([vfx.FadeOut(3)])

    print("🎬 Compositing video...")
    final_video = CompositeVideoClip([background, intro_clip, logo_clip, final_crawl], size=(W, H)).with_audio(audio)

    print(f"🎥 Rendering video to '{OUTPUT_FILE}'...")
    
    if is_codec_available(gpu_codec):
        print(f"✅ GPU codec found: '{gpu_codec}'. Using it.")
        final_video.write_videofile(
            OUTPUT_FILE,
            fps=24,
            codec=gpu_codec,
            audio_codec="aac",
            preset="fast",
            logger="bar"
        )
    else:
        print(f"⚠️ GPU codec '{gpu_codec}' not available. Using CPU codec 'libx264' (may be slower).")
        final_video.write_videofile(
            OUTPUT_FILE,
            fps=24,
            codec="libx264",
            audio_codec="aac",
            preset="medium",
            threads=os.cpu_count() or 8,
            logger="bar"
        )

    print(f"\n✅ Success! Video saved as '{OUTPUT_FILE}'")

# ==============================================================================
#  5. MAIN EXECUTION
# ==============================================================================

if __name__ == "__main__":
    create_star_wars_intro()
