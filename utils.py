import requests
import json
import re

# Small helper module for Groq calls and any future utilities.
# Currently called from app.py via import if needed.


def parse_model_text(text: str) -> dict:
    """Parse model output text (JSON, embedded JSON, or plain text sections) into normalized dict.

    Returns dict with keys: match_percentage (int), matched_skills (list), missing_skills (list), advice (list), raw_text (str)
    """
    if text is None:
        text = ""

    # Try to find a JSON object and parse
    m = re.search(r'(\{(?:.|\s)*\})', text)
    if m:
        raw_json = m.group(1)
        try:
            parsed = json.loads(raw_json)
            return {
                "match_percentage": int(parsed.get("match_percentage", 0)),
                "matched_skills": [s for s in parsed.get("matching_skills", [])],
                "missing_skills": [s for s in parsed.get("missing_skills", [])],
                "advice": [s for s in parsed.get("improvement_advice", [])],
                "raw_text": text,
            }
        except Exception:
            pass

    # Fallback: simple text parsing
    def extract_section_list(section_name: str) -> list:
        pattern = rf'{section_name}[:\n]\s*([\s\S]*?)(?=\n\w|\Z)'
        m = re.search(pattern, text, re.IGNORECASE)
        if not m:
            return []
        sec = m.group(1)
        items = re.findall(r'[-•]\s*(.+)', sec)
        if items:
            return [it.strip() for it in items]
        parts = re.split(r'[\n,]', sec)
        return [p.strip() for p in parts if p.strip()]

    perc_m = re.search(r'(\d{1,3})\s*%', text)
    match_percentage = int(perc_m.group(1)) if perc_m else None

    matching = extract_section_list("Matching Skills")
    missing = extract_section_list("Missing Skills")
    advice = extract_section_list("Improvement Advice")

    if match_percentage is None:
        denom = len(matching) + len(missing)
        match_percentage = int((len(matching) / denom) * 100) if denom else 0

    out = {
        "match_percentage": match_percentage,
        "matched_skills": matching,
        "missing_skills": missing,
        "advice": advice or ["No advice parsed from model output."],
        "raw_text": text,
    }

    # Normalizer helper for reuse
    def ensure_result_schema(result: dict) -> dict:
        out2 = {}
        out2["match_percentage"] = int(result.get("match_percentage") or 0)
        matched = result.get("matched_skills") or result.get("matching_skills") or []
        missing = result.get("missing_skills") or []
        advice = result.get("advice") or result.get("improvement_advice") or []
        out2["matched_skills"] = [str(s).strip() for s in matched] if isinstance(matched, (list, tuple)) else []
        out2["missing_skills"] = [str(s).strip() for s in missing] if isinstance(missing, (list, tuple)) else []
        out2["advice"] = [str(s).strip() for s in advice] if isinstance(advice, (list, tuple)) else [str(advice)]
        out2["raw_text"] = result.get("raw_text")
        return out2

    return ensure_result_schema(out)


def call_groq_simple(api_key: str, prompt: str, model: str = "llama-3.1-8b-instant") -> dict:
    """Call Groq and return a parsed dict with keys:
    - match_percentage (int)
    - matched_skills (list)
    - missing_skills (list)
    - advice (list of strings)

    This mirrors the parsing behavior implemented in `app.py` so utilities can call it directly.
    """
    url = f"https://api.groq.ai/v1/models/{model}/outputs"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = {"input": prompt, "max_output_tokens": 512, "temperature": 0.0}
    resp = requests.post(url, headers=headers, json=body, timeout=20)
    resp.raise_for_status()
    j = resp.json()

    # Build a text blob from common response shapes
    text = None
    if isinstance(j, dict):
        if "output" in j and isinstance(j["output"], str):
            text = j["output"]
        elif "outputs" in j and isinstance(j["outputs"], list) and j["outputs"]:
            first = j["outputs"][0]
            if isinstance(first, dict):
                for k in ("output", "text", "content"):
                    if k in first and isinstance(first[k], str):
                        text = first[k]
                        break
                if text is None:
                    text = json.dumps(first)
            else:
                text = str(first)
        else:
            text = json.dumps(j)
    else:
        text = str(j)

    return parse_model_text(text)
