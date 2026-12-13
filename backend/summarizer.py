import os
import time
import av

_original_av_open = av.open


def _compatible_av_open(*args, **kwargs):
    kwargs.pop("metadata_errors", None)
    return _original_av_open(*args, **kwargs)


av.open = _compatible_av_open

from faster_whisper import WhisperModel
from ai_providers import generate_text_with_fallback

_whisper_model = None
MAX_CHUNK_CHARS = 24000


def get_whisper_model() -> WhisperModel:
    global _whisper_model
    if _whisper_model is None:
        model_name = os.getenv("WHISPER_MODEL", "tiny").strip() or "tiny"
        compute_type = os.getenv("WHISPER_COMPUTE_TYPE", "int8").strip() or "int8"
        cpu_threads = int(os.getenv("WHISPER_CPU_THREADS", "2"))

        print(
            f"[WHISPER] Model loading (model={model_name}, compute_type={compute_type}, cpu_threads={cpu_threads})...",
            flush=True,
        )
        _whisper_model = WhisperModel(
            model_name,
            device="cpu",
            compute_type=compute_type,
            cpu_threads=cpu_threads,
        )
    return _whisper_model


def transcribe_audio(audio_path: str) -> str:
    start = time.time()
    model = get_whisper_model()
    print("[WHISPER] Transcription started.", flush=True)

    segments, _ = model.transcribe(audio_path, beam_size=1)
    transcript = " ".join(segment.text.strip() for segment in segments if segment.text).strip()

    print(
        f"[WHISPER] Transcription completed ({time.time() - start:.1f}s, {len(transcript)} chars).",
        flush=True,
    )
    return transcript


def _chunk_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            split_at = text.rfind(" ", start, end)
            if split_at > start:
                end = split_at
        chunks.append(text[start:end].strip())
        start = end
    return [c for c in chunks if c]


def generate_summary(transcript: str) -> str:
    cleaned = (transcript or "").strip()
    if not cleaned:
        raise ValueError("Transcript is empty; cannot generate summary.")

    start = time.time()
    print("[GEMINI] Summary generation started.", flush=True)

    chunks = _chunk_text(cleaned)

    if len(chunks) == 1:
        prompt = f"""You are VideoMind, an accurate AI video summarization assistant.

Summarize the ENTIRE transcript below from beginning to end without inventing facts.
Make sure to cover EVERY major topic and section discussed in the video (beginning, middle, and end), without omitting any distinct subject.

Return your answer in this exact structure:

VIDEO OVERVIEW:
A concise overview covering all major topics discussed in the video.

MAIN KEY POINTS:
- Key point 1 (cover all major topics)
- Key point 2
- Key point 3
- Add additional bullet points if needed to cover every topic

IMPORTANT CONCEPTS:
- Concept 1: brief explanation
- Concept 2: brief explanation

DETAILED EXPLANATION:
A clear, well-organized explanation covering each major topic from the transcript in order.

IMPORTANT TAKEAWAYS:
- Practical takeaway 1
- Practical takeaway 2

CONCLUSION:
Brief concluding summary tying all topics together.

TRANSCRIPT:
{chunks[0]}"""
        result = generate_text_with_fallback(prompt)
        print(f"[GEMINI] Summary generation completed ({time.time() - start:.1f}s).", flush=True)
        return result

    partial_summaries: list[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        chunk_prompt = (
            f"Summarize part {idx} of {len(chunks)} of this video transcript "
            f"concisely and accurately without inventing facts:\n\n{chunk}"
        )
        partial_summaries.append(generate_text_with_fallback(chunk_prompt))

    combined = "\n\n".join(partial_summaries)
    final_prompt = f"""You are VideoMind, an accurate AI video summarization assistant.

Combine these section summaries into one cohesive final summary without inventing facts.
Make sure to cover EVERY major topic from all sections (beginning, middle, and end), without omitting any distinct subject.

Return your answer in this exact structure:

VIDEO OVERVIEW:
A concise overview covering all major topics discussed in the video.

MAIN KEY POINTS:
- Key point 1 (cover all major topics)
- Key point 2
- Key point 3
- Add additional bullet points if needed to cover every topic

IMPORTANT CONCEPTS:
- Concept 1: brief explanation
- Concept 2: brief explanation

DETAILED EXPLANATION:
A clear, well-organized explanation covering each major topic from the transcript in order.

IMPORTANT TAKEAWAYS:
- Practical takeaway 1
- Practical takeaway 2

CONCLUSION:
Brief concluding summary tying all topics together.

SECTION SUMMARIES:
{combined}"""
    result = generate_text_with_fallback(final_prompt)
    print(f"[GEMINI] Summary generation completed ({time.time() - start:.1f}s).", flush=True)
    return result
