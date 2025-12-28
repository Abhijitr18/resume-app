# Resume & Job Description Matcher

This is a Streamlit app that compares a resume and a job description to give a match percentage, list of matching and missing skills, and short actionable advice.

Features
- Paste resume text and job description text
- Optional Groq (llama-3.1-8b-instant) model integration (provide API key at runtime)
- Local fallback matching using a seeded skill list

Getting started
1. Create a virtual environment (recommended):
   python -m venv .venv
   .venv\Scripts\activate
2. Install dependencies:
   pip install -r requirements.txt
3. Run the app:
   streamlit run app.py

Notes
- The Groq API call is a scaffold — check Groq API docs for exact payloads and endpoints and update `call_groq` if needed.
- API key must be provided at runtime in the UI and is not stored.

Future improvements
- Add robust skill extraction and parsing
- Parse model output (structured JSON) for reliable display
- Add resume file upload (PDF/DOCX) and parsing
- Add tests and CI

Project based on the provided PRD for Resume & Job Description Matcher.