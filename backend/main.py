
import os
import tempfile
import time
import traceback
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from video_processor import extract_audio
from summarizer import transcribe_audio, generate_summary

load_dotenv()

app = FastAPI(title="VideoMind AI")

_default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://ai-video-summarizer-1-7t0b.onrender.com",
]
_env_origins = os.getenv("ALLOWED_ORIGINS", "")
_extra_origins = [o.strip() for o in _env_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_default_origins + _extra_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {"message": "VideoMind AI backend is running!"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/summarize")
async def summarize_video(file: UploadFile = File(...)):
    start = time.time()

    filename = file.filename or "video.mp4"
    extension = Path(filename).suffix.lower()

    allowed_extensions = {".mp4", ".mov", ".avi", ".mkv", ".webm"}

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Unsupported video format."
        )

    video_path = None
    audio_path = None

    try:
        print("\n========== VIDEOMIND PROCESS START ==========", flush=True)
        print(f"Video: {filename}", flush=True)

        content = await file.read()

        print(
            f"Upload received: {len(content) / (1024 * 1024):.2f} MB",
            flush=True
        )

        if not content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded video is empty."
            )

        if len(content) > 100 * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail="Video must be smaller than 100 MB."
            )

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=extension
        ) as temp:
            video_path = temp.name
            temp.write(content)

        audio_path = video_path + ".mp3"

        stage = time.time()
        print("[1/3] Extracting audio with FFmpeg...", flush=True)

        extract_audio(video_path, audio_path)

        if os.path.getsize(audio_path) > 25 * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail="Extracted audio exceeds 25 MB limit. Try a shorter video."
            )

        print(
            f"[1/3] Audio extraction complete: {time.time() - stage:.1f}s",
            flush=True
        )

        stage = time.time()
        print("[2/3] Starting faster-whisper transcription...", flush=True)

        transcript = transcribe_audio(audio_path)

        print(
            f"[2/3] Transcription complete: {time.time() - stage:.1f}s",
            flush=True
        )

        print(f"Transcript length: {len(transcript)} characters", flush=True)

        if not transcript.strip():
            raise HTTPException(
                status_code=422,
                detail="No speech detected in the video."
            )

        stage = time.time()
        print("[3/3] Generating summary with Gemini...", flush=True)

        summary = generate_summary(transcript)

        print(
            f"[3/3] Summary complete: {time.time() - stage:.1f}s",
            flush=True
        )

        print(
            f"TOTAL PROCESSING TIME: {time.time() - start:.1f}s",
            flush=True
        )

        print("========== VIDEOMIND PROCESS COMPLETE ==========\n", flush=True)

        return {
            "success": True,
            "filename": filename,
            "transcript": transcript,
            "summary": summary
        }

    except HTTPException:
        raise

    except Exception as e:
        print("\n========== VIDEOMIND ERROR ==========", flush=True)
        traceback.print_exc()
        print("=====================================\n", flush=True)

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        for path in [video_path, audio_path]:
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

        await file.close()
