import shutil
import subprocess
from pathlib import Path


def _get_ffmpeg_executable() -> str:
    """Return system ffmpeg path or fall back to imageio-ffmpeg bundled binary."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def extract_audio(video_path: str, audio_path: str):
    ffmpeg_bin = _get_ffmpeg_executable()

    command = [
        ffmpeg_bin,
        "-y",
        "-i", video_path,
        "-vn",
        "-ac", "1",
        "-ar", "16000",
        "-b:a", "64k",
        audio_path,
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        stderr_tail = (result.stderr or "").strip()[-300:]
        raise RuntimeError(
            f"Audio extraction failed. Check FFmpeg installation. {stderr_tail}".strip()
        )

    if not Path(audio_path).exists():
        raise RuntimeError("Audio file was not generated.")

    return audio_path
