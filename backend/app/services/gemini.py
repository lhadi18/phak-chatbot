import json
import logging
from app.config import settings

logger = logging.getLogger(__name__)
SYSTEM = """You are an FAA Pilot's Handbook of Aeronautical Knowledge study assistant.
Answer using supplied retrieved handbook passages. Never invent facts, chapters, pages, quotations, or citations.
Reference supporting passages only using their temporary identifiers (S1, S2...). State when the passages are insufficient.
Explain aviation concepts clearly and distinguish the handbook's wording from your interpretation.
Do not treat older material as more authoritative than an applicable newer addendum.
The PHAK is a study reference, not a replacement for current regulations, aircraft flight manuals, FAA publications, or qualified flight instruction. For real-world flight decisions, direct the user to current authoritative operational sources."""


def generate_json(prompt: str) -> dict:
    if not settings.gemini_api_key:
        raise RuntimeError("Gemini is not configured. Add GEMINI_API_KEY to the backend .env file.")
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=settings.gemini_api_key)
    try:
        response = client.models.generate_content(
            model=settings.gemini_model, contents=prompt,
            config=types.GenerateContentConfig(system_instruction=SYSTEM, response_mime_type="application/json", temperature=0.2))
    except Exception as exc:
        logger.exception("Gemini request failed")
        raise RuntimeError("The AI service could not complete the request. Check your model and API quota, then try again.") from exc
    try:
        parsed = json.loads(response.text or "{}")
        if not isinstance(parsed, dict):
            raise ValueError("Expected a JSON object.")
        return parsed
    except (ValueError, TypeError) as exc:
        logger.exception("Gemini returned malformed JSON")
        raise RuntimeError("The AI returned an unreadable response. Please try again.") from exc


def answer(question: str, history: list[dict], chunks: list[dict]) -> tuple[str, list[dict]]:
    if not chunks:
        return ("I could not find enough supporting information in the indexed handbook to answer that. Add the extracted PHAK text to data/source and rebuild the index.", [])
    numbered = [{"id": f"S{i+1}", "text": c["content"]} for i, c in enumerate(chunks)]
    context = "\n\n".join(
        f"[{item['id']}] Document: {chunks[i].get('document_id')} | Edition: {chunks[i].get('edition')} | "
        f"Chapter: {chunks[i].get('chapter_number')} {chunks[i].get('chapter_title')} | "
        f"Section: {chunks[i].get('section_title')} | Printed page: {chunks[i].get('printed_page_start')}\n{item['text']}"
        for i, item in enumerate(numbered))
    prompt = f"""Conversation so far: {json.dumps(history[-8:])}
Retrieved handbook passages:
{context}
User question: {question}
Return JSON with keys answer (string) and source_ids (array containing only cited IDs)."""
    data = generate_json(prompt)
    answer_text = str(data.get("answer", "")).strip()
    if not answer_text:
        raise RuntimeError("The AI did not return an answer. Please try again.")
    from app.services.citations import validate_source_ids
    raw_ids = data.get("source_ids", [])
    if not isinstance(raw_ids, list):
        raw_ids = []
    cited = validate_source_ids([str(x) for x in raw_ids], chunks)
    return answer_text, cited
