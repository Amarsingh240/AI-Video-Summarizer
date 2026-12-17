# AI VIDEO SUMMARIZATION

**VideoMind AI** is a web application that summarizes uploaded videos by
extracting their audio, converting speech into text, and generating an
AI-powered summary.

## Project Overview

The user uploads a video through the web interface. The backend extracts
audio using FFmpeg, transcribes speech with Faster-Whisper, and sends
the transcript to the Google Gemini API to generate a summary.

## Features

-   Upload videos through a React-based interface.
-   Display upload progress.
-   Extract audio using FFmpeg through `imageio-ffmpeg`.
-   Transcribe speech using Faster-Whisper.
-   Generate an AI summary from the transcript using Google Gemini.
-   Track processing through background jobs and status polling.
-   Display the transcript and generated summary.

## Technology Stack

**Frontend:** React, Vite, JavaScript, CSS, Lucide icons.

**Backend:** Python, FastAPI, Uvicorn, FFmpeg (`imageio-ffmpeg`),
Faster-Whisper, Google Gemini API (`google-genai`), and `python-dotenv`.

## Application Workflow

1.  The user selects and uploads a video.
2.  The frontend sends the video to the FastAPI backend.
3.  The backend creates a processing job and temporarily saves the
    uploaded video.
4.  FFmpeg extracts audio from the video.
5.  Faster-Whisper transcribes the speech into text.
6.  The transcript is sent to Google Gemini to generate a summary.
7.  The frontend polls the job status while processing continues.
8.  The frontend retrieves and displays the transcript and summary.

## Project Structure

``` text
AI-Video-Summarizer/
├── backend/
│   ├── main.py
│   ├── ai_providers.py
│   ├── summarizer.py
│   ├── video_processor.py
│   ├── requirements.txt
│   └── .env                 # Local only; do not commit
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   └── App.css
│   ├── package.json
│   └── .env.local           # Optional local configuration
├── .gitignore
└── README.md
```

The exact filenames and additional configuration files may vary with the
current project version.

## Requirements

-   Python (a version compatible with the installed dependencies).
-   Node.js and npm.
-   A Google Gemini API key.
-   Internet access for dependency installation and Gemini API requests.

## Run Locally

Use two separate terminals from the project directory.

### 1. Backend Setup

``` powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `backend/.env`:

``` env
GEMINI_API_KEY=YOUR_GEMINI_API_KEY
GEMINI_MODEL=gemini-3.5-flash-lite
```

Replace the placeholder with your own Gemini API key. Never share or
commit this file.

Start the backend:

``` powershell
python -m uvicorn main:app --reload --port 8002
```

Backend local address: `http://127.0.0.1:8002`

### 2. Frontend Setup

Open a second terminal:

``` powershell
cd frontend
npm install
```

For local development, create `frontend/.env.local`:

``` env
VITE_API_URL=http://127.0.0.1:8002
```

Start the frontend:

``` powershell
npm run dev
```

Open the local URL printed by Vite, usually `http://localhost:5173`.

Restart the Vite server after changing frontend environment variables.

## Backend API Flow

The frontend communicates with the backend using these processing
endpoints:

  -----------------------------------------------------------------------
  Endpoint                            Purpose
  ----------------------------------- -----------------------------------
  `POST /summarize`                   Accepts a video upload and starts a
                                      summarization job.

  `GET /status/{job_id}`              Returns the processing status for a
                                      job.

  `GET /result/{job_id}`              Returns the transcript and summary
                                      when available.
  -----------------------------------------------------------------------

A root route is also available to check whether the backend service is
responding. Refer to `backend/main.py` for the exact route definitions
and response formats.

## Configuration

### Backend environment variables

  -----------------------------------------------------------------------
  Variable                            Purpose
  ----------------------------------- -----------------------------------
  `GEMINI_API_KEY`                    API key used to access Google
                                      Gemini.

  `GEMINI_MODEL`                      Gemini model used for summary
                                      generation.

  `WHISPER_MODEL`                     Optional Faster-Whisper model
                                      setting.

  `WHISPER_COMPUTE_TYPE`              Optional Whisper compute type.

  `WHISPER_CPU_THREADS`               Optional CPU thread setting for
                                      transcription.

  `ALLOWED_ORIGINS`                   Optional allowed frontend origins
                                      for CORS.
  -----------------------------------------------------------------------

### Frontend environment variable

  Variable         Purpose
  ---------------- ----------------------------------
  `VITE_API_URL`   Base URL of the FastAPI backend.

Only settings read by the current source code take effect. Check the
source files if configuration names have changed.

## Deployment

The project has been configured for deployment using Render:

-   **Frontend:** Render Static Site
-   **Backend:** Render Web Service

For the deployed frontend, configure `VITE_API_URL` with the deployed
backend base URL in the frontend service settings, then rebuild/redeploy
the frontend. Configure backend secrets and settings in the backend
hosting service.

Previously used deployment addresses:

-   Frontend: https://ai-video-summarizer-1-7t0b.onrender.com
-   Backend: https://ai-video-summarizer-l1ti.onrender.com

Deployment availability and settings can change; verify the current
services in Render before relying on these addresses.

## Security and Project Hygiene

-   Keep `backend/.env` and all API keys private.
-   Do not upload `.env` or `.env.local` files containing secrets.
-   Do not include `backend/.venv/`, `frontend/node_modules/`, or
    `__pycache__/` in the source ZIP.
-   Never put API keys in frontend code, public repositories, or
    screenshots.

## Current Implementation Notes and Limitations

-   Videos with no detectable speech may not produce a transcript.
-   Transcription speed depends on video duration and available
    computer/server resources.
-   The current job tracking implementation uses an in-memory job store;
    job information may be lost if the backend process restarts.
-   Summary generation requires a valid Gemini API key and access to the
    configured model.
-   Supported video formats and upload-size limits depend on the current
    backend implementation. Check `backend/main.py` and
    `backend/video_processor.py` for exact settings.

## Future Enhancements

-   Persistent storage for jobs and results.
-   More detailed processing and error messages.
-   Additional AI summarization providers.
-   Performance improvements for long videos.
-   User accounts and saved summaries.

## Repository

GitHub: https://github.com/Amarsingh240/AI-Video-Summarizer

------------------------------------------------------------------------

**Project Title:** AI VIDEO SUMMARIZATION\
**Application Name:** VideoMind AI
