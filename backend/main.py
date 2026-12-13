import os
import tempfile
import threading
import time
import traceback
import uuid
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
    allow_origins=list(dict.fromkeys(_default_origins + _extra_origins)),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
MAX_VIDEO_SIZE_BYTES = int(os.getenv("MAX_VIDEO_SIZE_MB", "100")) * 1024 * 1024

_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()


def _update_job(job_id: str, **fields) -> None:
    with _jobs_lock:
        if job_id in _jobs:
            _jobs[job_id].update(fields)


def _process_video_job(job_id: str, video_path: str, filename: str) -> None:
    start = time.time()
    audio_path = f"{video_path}.mp3"

    try:
        _update_job(
            job_id,
            status="processing",
            stage="extracting_audio",
            message="Extracting audio from video...",
        )
        extract_audio(video_path, audio_path)

        _update_job(
            job_id,
            status="processing",
            stage="transcribing",
            message="Transcribing audio with Faster-Whisper...",
        )
        transcript = transcribe_audio(audio_path)

        if not transcript.strip():
            raise RuntimeError("No speech detected in the uploaded video.")

        _update_job(
            job_id,
            status="processing",
            stage="summarizing",
            message="Generating AI summary with Gemini...",
        )
        summary = generate_summary(transcript)

        print(f"[RESULT] Summary returned successfully (total={time.time() - start:.1f}s).", flush=True)
        _update_job(
            job_id,
            status="completed",
            stage="completed",
            message="Summary completed.",
            result={
                "success": True,
                "filename": filename,
                "transcript": transcript,
                "summary": summary,
            },
        )
    except Exception as exc:
        traceback.print_exc()
        _update_job(
            job_id,
            status="failed",
            stage="failed",
            message="Video processing failed.",
            error=str(exc),
        )
    finally:
        for path in (video_path, audio_path):
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass


@app.get("/")
def home():
    return {"message": "VideoMind AI backend is running!"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/summarize")
async def summarize_video(file: UploadFile = File(...)):
    print("[UPLOAD] Video upload started.", flush=True)
    filename = file.filename or "video.mp4"
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported video format. Allowed: MP4, MOV, AVI, MKV, WEBM.",
        )

    video_path = None
    total_bytes = 0

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp:
            video_path = temp.name
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_VIDEO_SIZE_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Video must be smaller than {MAX_VIDEO_SIZE_BYTES // (1024 * 1024)} MB.",
                    )
                temp.write(chunk)

        if total_bytes == 0:
            raise HTTPException(status_code=400, detail="Uploaded video is empty.")

        print(
            f"[UPLOAD] Video saved successfully ({filename}, {total_bytes / (1024 * 1024):.2f} MB).",
            flush=True,
        )

        job_id = str(uuid.uuid4())
        with _jobs_lock:
            _jobs[job_id] = {
                "job_id": job_id,
                "status": "queued",
                "stage": "queued",
                "message": "Video uploaded. Queued for processing...",
                "error": None,
                "result": None,
            }

        thread = threading.Thread(
            target=_process_video_job,
            args=(job_id, video_path, filename),
            daemon=True,
        )
        thread.start()

        return {"job_id": job_id, "status": "queued", "stage": "queued"}

    except HTTPException:
        if video_path and os.path.exists(video_path):
            try:
                os.remove(video_path)
            except OSError:
                pass
        raise
    except Exception as exc:
        if video_path and os.path.exists(video_path):
            try:
                os.remove(video_path)
            except OSError:
                pass
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    finally:
        await file.close()


@app.get("/status/{job_id}")
def get_job_status(job_id: str):
    with _jobs_lock:
        job = _jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        return {
            "job_id": job["job_id"],
            "status": job["status"],
            "stage": job["stage"],
            "message": job["message"],
            "error": job["error"],
        }


@app.get("/result/{job_id}")
def get_job_result(job_id: str):
    with _jobs_lock:
        job = _jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        if job["status"] == "failed":
            raise HTTPException(status_code=500, detail=job["error"] or "Processing failed.")
        if job["status"] != "completed" or not job["result"]:
            raise HTTPException(status_code=409, detail="Job is still processing.")
        return job["result"]
