from tools.pr_review.schemas import normalize_finding


def test_normalize_finding_accepts_valid_finding():
    finding = normalize_finding({
        "title": "Missing transaction boundary",
        "file": "services/ingestion/consumer.py",
        "line": 24,
        "severity": "HIGH",
        "category": "Data Integrity",
        "confidence": "HIGH",
        "problem": "A partial write can occur.",
        "recommendation": "Wrap writes in a transaction.",
    }, source="Gemini")
    assert finding is not None
    assert finding["severity"] == "HIGH"
    assert finding["line"] == 24


def test_normalize_finding_rejects_path_traversal():
    assert normalize_finding({"title": "bad", "file": "../secrets.txt"}) is None


def test_normalize_finding_normalizes_unknown_severity():
    finding = normalize_finding({"title": "Issue", "file": "a.py", "severity": "urgent"})
    assert finding["severity"] == "MEDIUM"
