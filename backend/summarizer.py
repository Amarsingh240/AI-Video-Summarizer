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
        _whisper_model = WhisperModel(
            "base",
            device="cpu",
            compute_type="int8",
        )
    return _whisper_model


def transcribe_audio(audio_path: str) -> str:
    model = get_whisper_model()
    segments, _ = model.transcribe(audio_path, beam_size=5)
    transcript = " ".join(segment.text.strip() for segment in segments if segment.text)
    return transcript.strip()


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

    chunks = _chunk_text(cleaned)

    if len(chunks) == 1:
        prompt = f"""You are VideoMind, an accurate AI video summarization assistant.

Summarize the following transcript without inventing facts.

Return your answer in this exact structure:

MAIN TOPIC:
One clear sentence describing the main topic.

KEY POINTS:
- Important point 1
- Important point 2
- Important point 3

IMPORTANT DETAILS:
Concise paragraph covering key supporting details.

CONCLUSION:
Brief concluding takeaway.

TRANSCRIPT:
{chunks[0]}"""
        return generate_text_with_fallback(prompt)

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

Return your answer in this exact structure:

MAIN TOPIC:
One clear sentence describing the main topic.

KEY POINTS:
- Important point 1
- Important point 2
- Important point 3

IMPORTANT DETAILS:
Concise paragraph covering key supporting details.

CONCLUSION:
Brief concluding takeaway.

SECTION SUMMARIES:
{combined}"""
    return generate_text_with_fallback(final_prompt)
