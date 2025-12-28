import json
from utils import parse_model_text


def test_parse_strict_json():
    text = json.dumps({
        "match_percentage": 80,
        "matching_skills": ["python", "sql"],
        "missing_skills": ["aws"],
        "improvement_advice": ["Learn AWS basics."]
    })

    out = parse_model_text(text)
    assert out["match_percentage"] == 80
    assert "python" in out["matched_skills"]
    assert "aws" in out["missing_skills"]
    assert out["advice"] == ["Learn AWS basics."]


def test_parse_embedded_json_with_text():
    text = "Here is the summary:\n" + json.dumps({
        "match_percentage": 60,
        "matching_skills": ["python"],
        "missing_skills": ["docker", "aws"],
        "improvement_advice": ["Add Docker project.", "Try a cloud tutorial."]
    }) + "\nEnd."

    out = parse_model_text(text)
    assert out["match_percentage"] == 60
    assert "docker" in out["missing_skills"]
    assert len(out["advice"]) == 2


def test_parse_plain_text_bullets():
    text = (
        "Match Percentage:\n70%\n\n"
        "Matching Skills:\n- Python\n- SQL\n\n"
        "Missing Skills:\n- AWS\n- Docker\n\n"
        "Improvement Advice:\n- Add cloud projects\n- Mention deployments\n"
    )

    out = parse_model_text(text)
    assert out["match_percentage"] == 70
    assert "Python" in out["matched_skills"] or "python" in [s.lower() for s in out["matched_skills"]]
    assert "AWS" in out["missing_skills"] or "aws" in [s.lower() for s in out["missing_skills"]]
    assert len(out["advice"]) >= 1


def test_parse_no_content():
    text = ""
    out = parse_model_text(text)
    assert out["match_percentage"] == 0
    assert out["matched_skills"] == []
    assert out["missing_skills"] == []
    assert isinstance(out["advice"], list)