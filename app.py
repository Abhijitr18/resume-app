import streamlit as st
import requests
import re
import json
from typing import List, Set
from utils import parse_model_text

# Basic skills list for local extraction (extend as needed)
COMMON_SKILLS = {
    "python", "sql", "docker", "aws", "ci/cd", "git", "linux", "excel",
    "tableau", "power bi", "react", "javascript", "node.js", "java",
    "tensorflow", "pytorch", "nlp", "spark", "hadoop", "kubernetes",
    "html", "css", "rest", "graphql", "typescript", "c++", "c#"
}


def extract_skills(text: str, skill_set: Set[str] = COMMON_SKILLS) -> Set[str]:
    """Simple skill extraction using a seeded skill set."""
    text_l = text.lower()
    found = set()
    for s in skill_set:
        if s in text_l:
            found.add(s)
    return found


def local_match(resume: str, jd: str) -> dict:
    resume_skills = extract_skills(resume)
    jd_skills = extract_skills(jd)
    matched = sorted(list(resume_skills.intersection(jd_skills)))
    missing = sorted(list(jd_skills.difference(resume_skills)))
    score = int((len(matched) / (len(jd_skills) if jd_skills else 1)) * 100)

    advice = []
    if missing:
        advice.append(f"Consider learning or adding experience with: {', '.join(missing[:5])}.")
        advice.append("Add small, demonstrable projects mentionable on your resume.")
    else:
        advice.append("Good coverage of JD skills — highlight measurable impact in projects.")

    if "docker" in missing and "aws" in missing:
        advice.append("Try a small deployment project (Docker + AWS) to showcase deployment skills.")

    return {
        "match_percentage": score,
        "matched_skills": matched,
        "missing_skills": missing,
        "advice": advice,
    }


def build_groq_prompt(resume: str, jd: str) -> str:
    """Build a prompt that asks the model to return a single JSON object with a strict schema.

    This includes few-shot examples demonstrating the exact expected JSON output.
    The model should NOT return any additional explanatory text — only the JSON object.
    """
    example_jd = """We are hiring a Data Engineer who knows Python, SQL, Spark, and AWS. Experience with Docker is nice-to-have."""
    example_resume = """Experienced with Python and SQL; built ETL pipelines with Spark; some exposure to Docker."""
    example_output = {
        "match_percentage": 75,
        "matching_skills": ["python", "sql", "spark"],
        "missing_skills": ["aws", "docker"],
        "improvement_advice": [
            "Add AWS experience (e.g., simple S3 + EC2 sample) to show cloud skills.",
            "Add a small Dockerized ETL project to demonstrate deployment skills."
        ]
    }

    return (
        "You are an assistant that compares a job description and a resume. "
        "Analyze the inputs and RETURN ONLY A SINGLE JSON OBJECT (no additional text) with the exact schema below:\n\n"
        "{\n"
        "  \"match_percentage\": <integer 0-100>,\n"
        "  \"matching_skills\": [<string>, ...],\n"
        "  \"missing_skills\": [<string>, ...],\n"
        "  \"improvement_advice\": [<string>, ...]  // 2-4 short, actionable suggestions\n"
        "}\n\n"
        "Return the object in compact JSON form (no surrounding markdown or commentary).\n"
        "If you cannot be sure, return an empty but valid JSON object with defaults:"
        " {\"match_percentage\":0,\"matching_skills\":[],\"missing_skills\":[],\"improvement_advice\":[]}\n\n"
        "Here is a few-shot example (INPUT -> OUTPUT) to follow exactly (OUTPUT is a single JSON object):\n\n"
        "JOB DESCRIPTION:\n" + example_jd + "\n\nRESUME:\n" + example_resume + "\n\nOUTPUT:\n" + json.dumps(example_output) + "\n\n"
        f"Now analyze and produce the JSON object for the following inputs:\n\nJob Description:\n{jd}\n\nResume:\n{resume}\n"
    )


def call_groq(api_key: str, prompt: str, model: str = "llama-3.1-8b-instant") -> dict:
    """Call Groq and attempt to return a parsed dict with keys:
    - match_percentage (int)
    - matched_skills (list)
    - missing_skills (list)
    - advice (list of strings)

    If the model returns a JSON object inside its text, this function extracts and parses it. Otherwise it will attempt heuristic text parsing.
    """
    url = f"https://api.groq.ai/v1/models/{model}/outputs"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = {"input": prompt, "max_output_tokens": 512, "temperature": 0.0}

    resp = requests.post(url, headers=headers, json=body, timeout=20)
    resp.raise_for_status()
    j = resp.json()

    # build a plain text representation from common shapes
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

    # Delegate parsing to shared utility
    return parse_model_text(text)


def ensure_result_schema(result: dict) -> dict:
    """Normalize and validate result dicts returned from model parsing.

    Returns a dict with keys: match_percentage (int), matched_skills (list), missing_skills (list), advice (list)
    """
    out = {}
    out["match_percentage"] = int(result.get("match_percentage") or result.get("match", 0) or 0)

    # Some code paths use different key names — normalize them
    matched = result.get("matched_skills") or result.get("matching_skills") or result.get("matched") or []
    missing = result.get("missing_skills") or result.get("missing") or []
    advice = result.get("advice") or result.get("improvement_advice") or []

    # Ensure lists and lowercase skills for consistent matching display
    out["matched_skills"] = [str(s).strip() for s in matched] if isinstance(matched, (list, tuple)) else []
    out["missing_skills"] = [str(s).strip() for s in missing] if isinstance(missing, (list, tuple)) else []
    out["advice"] = [str(s).strip() for s in advice] if isinstance(advice, (list, tuple)) else [str(advice)]

    return out


def display_results(result: dict):
    st.markdown("---")
    st.header("📊 Match Percentage")
    st.metric(label="Match", value=f"{result['match_percentage']}%")

    st.subheader("✅ Skills That Match")
    if result["matched_skills"]:
        for s in result["matched_skills"]:
            st.write(f"- {s}")
    else:
        st.write("No matching skills found.")

    st.subheader("❌ Skills That Are Missing")
    if result["missing_skills"]:
        for s in result["missing_skills"]:
            st.write(f"- {s}")
    else:
        st.write("No missing skills detected — good job!")

    st.subheader("💡 Improvement Advice")
    for advice in result["advice"]:
        st.write(f"- {advice}")


def main():
    st.title("Resume & Job Description Matcher")
    st.write("Enter your Groq API key (optional) and paste your resume and job description, then click Analyze.")

    api_key = st.text_input("Groq API Key", type="password")
    resume_input = st.text_area("Paste your resume text here", height=200)
    jd_input = st.text_area("Paste the job description here", height=200)

    if st.button("Analyze Match"):
        if not resume_input.strip() or not jd_input.strip():
            st.error("Please provide both resume text and job description text.")
            return

        with st.spinner("Analyzing…"):
            # If API key provided, try Groq, otherwise use local fallback
            if api_key:
                prompt = build_groq_prompt(resume_input, jd_input)
                try:
                    parsed = call_groq(api_key, prompt)
                    if isinstance(parsed, dict) and "match_percentage" in parsed:
                        display_results(parsed)
                    else:
                        st.subheader("Model output")
                        st.text(parsed if isinstance(parsed, str) else str(parsed))
                        st.info("Model returned unexpected format; falling back to local matching for reliable display.")
                        result = local_match(resume_input, jd_input)
                        display_results(result)
                except Exception as e:
                    st.warning(f"Groq API call failed: {e}. Falling back to local matching.")
                    result = local_match(resume_input, jd_input)
                    display_results(result)
            else:
                result = local_match(resume_input, jd_input)
                display_results(result)


if __name__ == "__main__":
    main()
