"""Demo data router providing curated MCDM datasets for one-click testing."""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter

router = APIRouter(prefix="/api/demo-data", tags=["Demo"])

DEMO_SUPPLIER_CRITERIA = [
    {"name": "Quality and Defect Rate", "type": "cost"},
    {"name": "Delivery Reliability", "type": "benefit"},
    {"name": "Cost / Price Competitiveness", "type": "cost"},
    {"name": "Technical Capability", "type": "benefit"},
    {"name": "Financial Stability", "type": "benefit"},
    {"name": "Compliance and Sustainability", "type": "benefit"},
    {"name": "Flexibility and Responsiveness", "type": "benefit"},
    {"name": "Experience and Track Record", "type": "benefit"},
    {"name": "Geographic Proximity", "type": "benefit"},
]

DEMO_SUPPLIER_WEIGHTS = {
    "Quality and Defect Rate": 0.20,
    "Delivery Reliability": 0.18,
    "Cost / Price Competitiveness": 0.16,
    "Technical Capability": 0.12,
    "Financial Stability": 0.10,
    "Compliance and Sustainability": 0.08,
    "Flexibility and Responsiveness": 0.06,
    "Experience and Track Record": 0.05,
    "Geographic Proximity": 0.05,
}

DEMO_SUPPLIER_ALTERNATIVES = [
    {
        "id": "Supplier 1 (Apex Logistics)",
        "scores": {
            "Quality and Defect Rate": 1.2,
            "Delivery Reliability": 96.5,
            "Cost / Price Competitiveness": 85.0,
            "Technical Capability": 8.8,
            "Financial Stability": 9.0,
            "Compliance and Sustainability": 8.5,
            "Flexibility and Responsiveness": 8.0,
            "Experience and Track Record": 9.5,
            "Geographic Proximity": 7.0,
        },
    },
    {
        "id": "Supplier 2 (Global Components)",
        "scores": {
            "Quality and Defect Rate": 2.5,
            "Delivery Reliability": 91.0,
            "Cost / Price Competitiveness": 72.0,
            "Technical Capability": 9.2,
            "Financial Stability": 8.5,
            "Compliance and Sustainability": 7.8,
            "Flexibility and Responsiveness": 8.8,
            "Experience and Track Record": 8.0,
            "Geographic Proximity": 9.0,
        },
    },
    {
        "id": "Supplier 3 (Nexus Manufacturing)",
        "scores": {
            "Quality and Defect Rate": 0.8,
            "Delivery Reliability": 98.2,
            "Cost / Price Competitiveness": 94.0,
            "Technical Capability": 9.5,
            "Financial Stability": 9.2,
            "Compliance and Sustainability": 9.0,
            "Flexibility and Responsiveness": 7.5,
            "Experience and Track Record": 9.0,
            "Geographic Proximity": 6.5,
        },
    },
    {
        "id": "Supplier 4 (Vanguard Industrial)",
        "scores": {
            "Quality and Defect Rate": 3.1,
            "Delivery Reliability": 88.5,
            "Cost / Price Competitiveness": 65.0,
            "Technical Capability": 7.5,
            "Financial Stability": 7.8,
            "Compliance and Sustainability": 7.0,
            "Flexibility and Responsiveness": 9.2,
            "Experience and Track Record": 6.5,
            "Geographic Proximity": 8.5,
        },
    },
    {
        "id": "Supplier 5 (Precision Dynamics)",
        "scores": {
            "Quality and Defect Rate": 1.5,
            "Delivery Reliability": 94.0,
            "Cost / Price Competitiveness": 80.0,
            "Technical Capability": 8.4,
            "Financial Stability": 8.1,
            "Compliance and Sustainability": 8.2,
            "Flexibility and Responsiveness": 8.4,
            "Experience and Track Record": 8.2,
            "Geographic Proximity": 8.0,
        },
    },
]

# 4-Criterion Mobile Phone Worked Example (from Methods.tex)
DEMO_METHODS_TEX_EXAMPLE = {
    "criteria": [
        {"name": "Price", "type": "cost"},
        {"name": "Storage", "type": "benefit"},
        {"name": "Camera", "type": "benefit"},
        {"name": "Looks", "type": "benefit"},
    ],
    "weights": {
        "Price": 0.6038,
        "Storage": 0.1365,
        "Camera": 0.1958,
        "Looks": 0.0646,
    },
    "pairwise_matrix": [
        [1.0, 5.0, 4.0, 7.0],
        [0.2, 1.0, 0.5, 3.0],
        [0.25, 2.0, 1.0, 3.0],
        [0.1429, 0.3333, 0.3333, 1.0],
    ],
    "fuzzy_pairwise_matrix": [
        [[1.0, 1.0, 1.0], [4.0, 5.0, 6.0], [3.0, 4.0, 5.0], [6.0, 7.0, 8.0]],
        [[0.1667, 0.2, 0.25], [1.0, 1.0, 1.0], [0.3333, 0.5, 1.0], [2.0, 3.0, 4.0]],
        [[0.2, 0.25, 0.3333], [1.0, 2.0, 3.0], [1.0, 1.0, 1.0], [2.0, 3.0, 4.0]],
        [[0.125, 0.1429, 0.1667], [0.25, 0.3333, 0.5], [0.25, 0.3333, 0.5], [1.0, 1.0, 1.0]],
    ],
    "alternatives": [
        {
            "id": "Mobile 1",
            "scores": {"Price": 250.0, "Storage": 16.0, "Camera": 12.0, "Looks": 5.0},
        },
        {
            "id": "Mobile 2",
            "scores": {"Price": 200.0, "Storage": 16.0, "Camera": 8.0, "Looks": 3.0},
        },
        {
            "id": "Mobile 3",
            "scores": {"Price": 300.0, "Storage": 32.0, "Camera": 16.0, "Looks": 4.0},
        },
    ],
    "dematel_direct_matrix": [
        [0.0, 1.0, 1.0, 2.0],
        [3.0, 0.0, 2.0, 1.0],
        [2.0, 1.0, 0.0, 1.0],
        [4.0, 3.0, 2.0, 0.0],
    ],
}


@router.get("")
def get_demo_data() -> dict[str, Any]:
    """Return ready-to-run demo datasets for supplier evaluation and textbook verification."""
    return {
        "supplier_scenario": {
            "criteria": DEMO_SUPPLIER_CRITERIA,
            "weights": DEMO_SUPPLIER_WEIGHTS,
            "alternatives": DEMO_SUPPLIER_ALTERNATIVES,
        },
        "textbook_scenario": DEMO_METHODS_TEX_EXAMPLE,
    }
