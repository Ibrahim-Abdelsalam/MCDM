"""Validation test for Manoj Mathew's Fuzzy TOPSIS tutorial video.

Verifies the candidate interview selection worked example:
- 4 Candidates (Candidate 1, Candidate 2, Candidate 3, Candidate 4)
- 3 Criteria:
    - Communication Skill (Beneficial)
    - Knowledge (Beneficial)
    - Time to solve problem (Cost / Non-beneficial)
- 3 Interviewers (Decision-makers: DM1, DM2, DM3)
- 5-point linguistic conversion scale:
    - VL = (1, 1, 3)
    - L  = (1, 3, 5)
    - A  = (3, 5, 7)
    - H  = (5, 7, 9)
    - VH = (7, 9, 9)
"""

from __future__ import annotations

import numpy as np
import pytest

from app.core.fuzzy_topsis import FuzzyTOPSISSolver

CANDIDATES = ["Candidate 1", "Candidate 2", "Candidate 3", "Candidate 4"]
CRITERIA = ["Communication Skill", "Knowledge", "Time to Solve"]
CRITERIA_TYPES = {
    "Communication Skill": "benefit",
    "Knowledge": "benefit",
    "Time to Solve": "cost",
}

# Linguistic ratings: [Candidate][Criterion][DM1, DM2, DM3]
INTERVIEW_RATINGS = [
    # Candidate 1:
    # C1 (Comm): A, H, A
    # C2 (Know): H, VH, H
    # C3 (Time): H, H, H
    [["A", "H", "A"], ["H", "VH", "H"], ["H", "H", "H"]],
    # Candidate 2:
    # C1 (Comm): H, H, H
    # C2 (Know): H, VH, H
    # C3 (Time): A, H, A
    [["H", "H", "H"], ["H", "VH", "H"], ["A", "H", "A"]],
    # Candidate 3:
    # C1 (Comm): H, VH, VH
    # C2 (Know): A, A, A
    # C3 (Time): L, L, L
    [["H", "VH", "VH"], ["A", "A", "A"], ["L", "L", "L"]],
    # Candidate 4:
    # C1 (Comm): VL, L, L
    # C2 (Know): L, A, A
    # C3 (Time): VL, VL, VL
    [["VL", "L", "L"], ["L", "A", "A"], ["VL", "VL", "VL"]],
]

# Criteria weights from video:
# High to Communication -> (5, 7, 9)
# Very High to Knowledge -> (7, 9, 9)
# Average to Time to solve -> (3, 5, 7)
WEIGHTS = {
    "Communication Skill": (5.0, 7.0, 9.0),
    "Knowledge": (7.0, 9.0, 9.0),
    "Time to Solve": (3.0, 5.0, 7.0),
}


def test_manoj_mathew_video_example():
    """Verify all steps and calculations from Manoj Mathew's video tutorial."""
    solver = FuzzyTOPSISSolver()
    res = solver.analyze(
        fuzzy_matrix=INTERVIEW_RATINGS,
        weights=WEIGHTS,
        criteria_types=CRITERIA_TYPES,
        alternative_ids=CANDIDATES,
        criteria_names=CRITERIA,
    )

    # 1. Combined Decision Matrix X~
    # C11 = min(3,5,3)=3, mean(5,7,5)=5.667, max(7,9,7)=9
    np.testing.assert_allclose(
        res.fuzzy_decision_matrix[0, 0], [3.0, 17.0 / 3.0, 9.0], atol=1e-3
    )
    # C12 = min(5,7,5)=5, mean(7,9,7)=7.667, max(9,9,9)=9
    np.testing.assert_allclose(
        res.fuzzy_decision_matrix[0, 1], [5.0, 23.0 / 3.0, 9.0], atol=1e-3
    )
    # C13 = min(5,5,5)=5, mean(7,7,7)=7.0, max(9,9,9)=9
    np.testing.assert_allclose(
        res.fuzzy_decision_matrix[0, 2], [5.0, 7.0, 9.0], atol=1e-3
    )

    # 2. Normalization Parameters:
    # Cj* for Communication = max(9, 9, 9, 5) = 9
    # Cj* for Knowledge = max(9, 9, 7, 7) = 9
    # Aj- for Time to Solve = min(5, 3, 1, 1) = 1
    # Check normalized values R~ for Candidate 1:
    # C1: (3/9, 5.667/9, 9/9) = (0.333, 0.630, 1.000)
    np.testing.assert_allclose(
        res.normalized_fuzzy_matrix[0, 0], [1.0 / 3.0, 17.0 / 27.0, 1.0], atol=1e-3
    )
    # C3 (Cost): (1/9, 1/7, 1/5) = (0.111, 0.143, 0.200)
    np.testing.assert_allclose(
        res.normalized_fuzzy_matrix[0, 2], [1.0 / 9.0, 1.0 / 7.0, 1.0 / 5.0], atol=1e-3
    )

    # 3. Weighted Normalized Matrix V~ for Candidate 1:
    # C1: (0.333*5, 0.630*7, 1.0*9) = (1.667, 4.407, 9.000)
    np.testing.assert_allclose(
        res.weighted_normalized_matrix[0, 0], [5.0 / 3.0, 119.0 / 27.0, 9.0], atol=1e-3
    )

    # 4. FPIS (A*) and FNIS (A-):
    # As explicitly highlighted in the video:
    # "Candidate 3 have the maximum value that is 6.481. So this is the value of A* or FPIS for communication skill."
    assert res.fpis[0][1] == pytest.approx(6.481, abs=1e-3)
    # For A- (FNIS): Candidate 4 has minimum lower bound in C1 and C2
    assert res.fnis[0][0] == pytest.approx(res.weighted_normalized_matrix[3, 0, 0], abs=1e-3)
    assert res.fnis[1][0] == pytest.approx(res.weighted_normalized_matrix[3, 1, 0], abs=1e-3)

    # 5. Final Ranking and Closeness Coefficients:
    # Every alternative gets a valid CC_i in (0, 1)
    for cc in res.closeness_coefficients:
        assert 0.0 <= cc <= 1.0

    # Ranks are a valid permutation 1..4
    assert sorted(res.ranks) == [1, 2, 3, 4]
    # Candidate 4 (having lowest ratings in all criteria) is ranked lowest
    assert res.ranks[3] == 4
