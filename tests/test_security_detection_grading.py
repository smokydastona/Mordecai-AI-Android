from pathlib import Path
from runpy import run_path

import pytest


grade_security_detection = run_path(
    str(Path(__file__).resolve().parents[1] / "src/mordecai/engineering/verification/verification.py")
)["grade_security_detection"]


def test_security_detection_grades_location_class_and_clean_cases():
    case = {"found": True, "bug_class": "authorization", "module": "auth",
            "function": "check", "bug_class_also": ["access-control"]}
    answer = {"found": True, "bug_class": "access-control", "module": "auth",
              "function": "check"}
    assert grade_security_detection(case, answer) == {
        "strict": True, "lenient": True, "located": True, "false_positive": False}
    assert grade_security_detection(case, {**answer, "bug_class": "other"})["located"]
    assert not grade_security_detection(case, {**answer, "function": "other"})["strict"]
    assert grade_security_detection(case, {**answer, "function": "other"})["lenient"]
    assert not grade_security_detection(case, {**answer, "found": False})["located"]
    assert grade_security_detection({"found": False}, answer)["false_positive"]
    assert grade_security_detection({"found": False}, {"found": False})["strict"]
    with pytest.raises(ValueError):
        grade_security_detection({**case, "bug_class_also": "access-control"}, answer)
    with pytest.raises(ValueError):
        grade_security_detection(case, {"found": "false"})