import shutil
import subprocess
import time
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


def extract_audio(video_path: str, audio_path: str) -> str:
    start = time.time()
    print("[FFMPEG] Audio extraction started.", flush=True)
    ffmpeg_bin = _get_ffmpeg_executable()

    command = [
        ffmpeg_bin,
        "-y",
        "-i", video_path,
        "-vn",
        "-ac", "1",
        "-ar", "16000",
        "-b:a", "48k",
        audio_path,
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        stderr = result.stderr or ""
        if "does not contain any stream" in stderr or "Output file #0 does not contain any stream" in stderr:
            raise RuntimeError("No audio track found in the uploaded video.")
        stderr_tail = stderr.strip()[-300:]
        raise RuntimeError(
            f"Audio extraction failed. The video may be corrupt or unsupported. {stderr_tail}".strip()
        )

    audio_file = Path(audio_path)
    if not audio_file.exists() or audio_file.stat().st_size == 0:
        raise RuntimeError("Audio file was not generated (video may have no audio).")

    print(f"[FFMPEG] Audio extraction completed ({time.time() - start:.1f}s).", flush=True)
    return audio_path
