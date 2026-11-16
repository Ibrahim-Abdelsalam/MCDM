"""Demo data router providing curated MCDM datasets for one-click testing."""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter

router = APIRouter(prefix="/api/demo-data", tags=["Demo"])

DEMO_SUPPLIER_CRITERIA = [
    {"name": "Quality Performance", "type": "benefit"},
    {"name": "Delivery Performance", "type": "benefit"},
    {"name": "Cost / Price Competitiveness", "type": "cost"},
    {"name": "Technical Capability / Process Capability", "type": "benefit"},
    {"name": "Financial Stability", "type": "benefit"},
    {"name": "Compliance and Sustainability", "type": "benefit"},
    {"name": "Flexibility", "type": "benefit"},
    {"name": "Experience and Track Record", "type": "benefit"},
    {"name": "Systems Integration", "type": "benefit"},
]

DEMO_SUPPLIER_WEIGHTS = {
    "Quality Performance": 0.22,
    "Delivery Performance": 0.18,
    "Cost / Price Competitiveness": 0.16,
    "Technical Capability / Process Capability": 0.12,
    "Financial Stability": 0.10,
    "Compliance and Sustainability": 0.08,
    "Flexibility": 0.05,
    "Experience and Track Record": 0.05,
    "Systems Integration": 0.04,
}

DEMO_SUPPLIER_ALTERNATIVES = [
    {
        "id": "Supplier 1 (Apex Logistics)",
        "scores": {
            "Quality Performance": 9.2,
            "Delivery Performance": 8.5,
            "Cost / Price Competitiveness": 7.0,
            "Technical Capability / Process Capability": 8.8,
            "Financial Stability": 9.0,
            "Compliance and Sustainability": 8.5,
            "Flexibility": 8.0,
            "Experience and Track Record": 9.5,
            "Systems Integration": 7.5,
        },
    },
    {
        "id": "Supplier 2 (Global Components)",
        "scores": {
            "Quality Performance": 8.0,
            "Delivery Performance": 7.5,
            "Cost / Price Competitiveness": 5.5,
            "Technical Capability / Process Capability": 9.2,
            "Financial Stability": 8.5,
            "Compliance and Sustainability": 7.8,
            "Flexibility": 8.8,
            "Experience and Track Record": 8.0,
            "Systems Integration": 9.0,
        },
    },
    {
        "id": "Supplier 3 (Nexus Manufacturing)",
        "scores": {
            "Quality Performance": 9.6,
            "Delivery Performance": 9.4,
            "Cost / Price Competitiveness": 8.5,
            "Technical Capability / Process Capability": 9.5,
            "Financial Stability": 9.2,
            "Compliance and Sustainability": 9.0,
            "Flexibility": 7.5,
            "Experience and Track Record": 9.0,
            "Systems Integration": 8.0,
        },
    },
    {
        "id": "Supplier 4 (Vanguard Industrial)",
        "scores": {
            "Quality Performance": 7.4,
            "Delivery Performance": 7.0,
            "Cost / Price Competitiveness": 4.5,
            "Technical Capability / Process Capability": 7.5,
            "Financial Stability": 7.8,
            "Compliance and Sustainability": 7.0,
            "Flexibility": 9.2,
            "Experience and Track Record": 6.5,
            "Systems Integration": 6.8,
        },
    },
    {
        "id": "Supplier 5 (Precision Dynamics)",
        "scores": {
            "Quality Performance": 8.8,
            "Delivery Performance": 8.9,
            "Cost / Price Competitiveness": 6.5,
            "Technical Capability / Process Capability": 8.4,
            "Financial Stability": 8.1,
            "Compliance and Sustainability": 8.2,
            "Flexibility": 8.4,
            "Experience and Track Record": 8.2,
            "Systems Integration": 8.5,
        },
    },
]

# Buyer Evaluation Scenario (Evaluating Buyers from a Supplier's Perspective)
DEMO_BUYER_CRITERIA = [
    {"name": "Order Volume & Growth Potential", "type": "benefit"},
    {"name": "Payment Performance", "type": "benefit"},
    {"name": "Financial Stability & Creditworthiness", "type": "benefit"},
    {"name": "Demand Stability & Predictability", "type": "benefit"},
    {"name": "Long-Term Strategic Value", "type": "benefit"},
    {"name": "Responsiveness & Collaboration", "type": "benefit"},
    {"name": "Technical Sophistication (Systems)", "type": "benefit"},
    {"name": "Market Reputation & Brand Impact", "type": "benefit"},
    {"name": "Compliance & Regulatory Standards", "type": "benefit"},
]

DEMO_BUYER_WEIGHTS = {
    "Order Volume & Growth Potential": 0.20,
    "Payment Performance": 0.20,
    "Financial Stability & Creditworthiness": 0.15,
    "Demand Stability & Predictability": 0.12,
    "Long-Term Strategic Value": 0.10,
    "Responsiveness & Collaboration": 0.08,
    "Technical Sophistication (Systems)": 0.06,
    "Market Reputation & Brand Impact": 0.05,
    "Compliance & Regulatory Standards": 0.04,
}

DEMO_BUYER_ALTERNATIVES = [
    {
        "id": "Buyer 1 (Alpha Retail Corp)",
        "scores": {
            "Order Volume & Growth Potential": 9.5,
            "Payment Performance": 9.0,
            "Financial Stability & Creditworthiness": 9.2,
            "Demand Stability & Predictability": 8.4,
            "Long-Term Strategic Value": 9.0,
            "Responsiveness & Collaboration": 8.5,
            "Technical Sophistication (Systems)": 8.8,
            "Market Reputation & Brand Impact": 9.4,
            "Compliance & Regulatory Standards": 8.9,
        },
    },
    {
        "id": "Buyer 2 (Zenith Automotive)",
        "scores": {
            "Order Volume & Growth Potential": 8.8,
            "Payment Performance": 8.5,
            "Financial Stability & Creditworthiness": 8.7,
            "Demand Stability & Predictability": 9.1,
            "Long-Term Strategic Value": 8.8,
            "Responsiveness & Collaboration": 7.9,
            "Technical Sophistication (Systems)": 9.2,
            "Market Reputation & Brand Impact": 8.6,
            "Compliance & Regulatory Standards": 9.4,
        },
    },
    {
        "id": "Buyer 3 (Titan Aerospace)",
        "scores": {
            "Order Volume & Growth Potential": 7.8,
            "Payment Performance": 9.8,
            "Financial Stability & Creditworthiness": 9.6,
            "Demand Stability & Predictability": 7.5,
            "Long-Term Strategic Value": 9.5,
            "Responsiveness & Collaboration": 9.0,
            "Technical Sophistication (Systems)": 9.7,
            "Market Reputation & Brand Impact": 9.6,
            "Compliance & Regulatory Standards": 9.9,
        },
    },
    {
        "id": "Buyer 4 (Omega Consumer Goods)",
        "scores": {
            "Order Volume & Growth Potential": 9.2,
            "Payment Performance": 7.6,
            "Financial Stability & Creditworthiness": 8.0,
            "Demand Stability & Predictability": 8.2,
            "Long-Term Strategic Value": 7.8,
            "Responsiveness & Collaboration": 8.2,
            "Technical Sophistication (Systems)": 7.5,
            "Market Reputation & Brand Impact": 8.8,
            "Compliance & Regulatory Standards": 8.2,
        },
    },
    {
        "id": "Buyer 5 (Pinnacle Energy)",
        "scores": {
            "Order Volume & Growth Potential": 8.4,
            "Payment Performance": 8.9,
            "Financial Stability & Creditworthiness": 8.5,
            "Demand Stability & Predictability": 8.6,
            "Long-Term Strategic Value": 8.4,
            "Responsiveness & Collaboration": 8.0,
            "Technical Sophistication (Systems)": 8.1,
            "Market Reputation & Brand Impact": 8.3,
            "Compliance & Regulatory Standards": 8.7,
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


# Crisp Saaty judgments: whole numbers 1-9 and their exact reciprocals
DEMO_SUPPLIER_PAIRWISE = [
    [1.0, 1.0, 1.0, 2.0, 2.0, 3.0, 4.0, 4.0, 6.0],
    [1.0, 1.0, 1.0, 2.0, 2.0, 2.0, 4.0, 4.0, 5.0],
    [1.0, 1.0, 1.0, 1.0, 2.0, 2.0, 3.0, 3.0, 4.0],
    [1 / 2, 1 / 2, 1.0, 1.0, 1.0, 2.0, 2.0, 2.0, 3.0],
    [1 / 2, 1 / 2, 1 / 2, 1.0, 1.0, 1.0, 2.0, 2.0, 3.0],
    [1 / 3, 1 / 2, 1 / 2, 1 / 2, 1.0, 1.0, 2.0, 2.0, 2.0],
    [1 / 4, 1 / 4, 1 / 3, 1 / 2, 1 / 2, 1 / 2, 1.0, 1.0, 1.0],
    [1 / 4, 1 / 4, 1 / 3, 1 / 2, 1 / 2, 1 / 2, 1.0, 1.0, 1.0],
    [1 / 6, 1 / 5, 1 / 4, 1 / 3, 1 / 3, 1 / 2, 1.0, 1.0, 1.0],
]

DEMO_SUPPLIER_DEMATEL = [
    [0.0, 3.0, 2.0, 3.0, 2.0, 1.0, 2.0, 2.0, 1.0],
    [2.0, 0.0, 1.0, 2.0, 2.0, 1.0, 3.0, 2.0, 2.0],
    [3.0, 2.0, 0.0, 1.0, 3.0, 2.0, 1.0, 2.0, 1.0],
    [3.0, 2.0, 2.0, 0.0, 2.0, 1.0, 2.0, 3.0, 3.0],
    [2.0, 2.0, 3.0, 1.0, 0.0, 2.0, 1.0, 2.0, 1.0],
    [1.0, 1.0, 2.0, 2.0, 1.0, 0.0, 1.0, 2.0, 2.0],
    [2.0, 3.0, 1.0, 1.0, 1.0, 1.0, 0.0, 2.0, 1.0],
    [2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 1.0, 0.0, 1.0],
    [1.0, 2.0, 1.0, 2.0, 1.0, 2.0, 1.0, 1.0, 0.0],
]

# Crisp Saaty judgments: whole numbers 1-9 and their exact reciprocals
DEMO_BUYER_PAIRWISE = [
    [1.0, 1.0, 1.0, 2.0, 2.0, 3.0, 3.0, 4.0, 5.0],
    [1.0, 1.0, 1.0, 2.0, 2.0, 3.0, 3.0, 4.0, 5.0],
    [1.0, 1.0, 1.0, 1.0, 2.0, 2.0, 3.0, 3.0, 4.0],
    [1 / 2, 1 / 2, 1.0, 1.0, 1.0, 2.0, 2.0, 2.0, 3.0],
    [1 / 2, 1 / 2, 1 / 2, 1.0, 1.0, 1.0, 2.0, 2.0, 3.0],
    [1 / 3, 1 / 3, 1 / 2, 1 / 2, 1.0, 1.0, 1.0, 2.0, 2.0],
    [1 / 3, 1 / 3, 1 / 3, 1 / 2, 1 / 2, 1.0, 1.0, 1.0, 2.0],
    [1 / 4, 1 / 4, 1 / 3, 1 / 2, 1 / 2, 1 / 2, 1.0, 1.0, 1.0],
    [1 / 5, 1 / 5, 1 / 4, 1 / 3, 1 / 3, 1 / 2, 1 / 2, 1.0, 1.0],
]

DEMO_BUYER_DEMATEL = [
    [0.0, 3.0, 3.0, 2.0, 3.0, 2.0, 1.0, 2.0, 1.0],
    [2.0, 0.0, 3.0, 2.0, 2.0, 3.0, 1.0, 2.0, 2.0],
    [3.0, 3.0, 0.0, 2.0, 3.0, 1.0, 2.0, 2.0, 2.0],
    [2.0, 2.0, 2.0, 0.0, 2.0, 2.0, 1.0, 1.0, 1.0],
    [3.0, 2.0, 2.0, 2.0, 0.0, 2.0, 2.0, 3.0, 2.0],
    [2.0, 3.0, 1.0, 2.0, 2.0, 0.0, 2.0, 2.0, 1.0],
    [1.0, 1.0, 2.0, 1.0, 2.0, 2.0, 0.0, 1.0, 2.0],
    [2.0, 2.0, 2.0, 1.0, 3.0, 2.0, 1.0, 0.0, 2.0],
    [1.0, 2.0, 2.0, 1.0, 2.0, 1.0, 2.0, 2.0, 0.0],
]


@router.get("")
def get_demo_data() -> dict[str, Any]:
    """Return ready-to-run demo datasets for supplier, buyer, and textbook verification."""
    return {
        "supplier_scenario": {
            "criteria": DEMO_SUPPLIER_CRITERIA,
            "weights": DEMO_SUPPLIER_WEIGHTS,
            "alternatives": DEMO_SUPPLIER_ALTERNATIVES,
            "pairwise_matrix": DEMO_SUPPLIER_PAIRWISE,
            "dematel_direct_matrix": DEMO_SUPPLIER_DEMATEL,
        },
        "buyer_scenario": {
            "criteria": DEMO_BUYER_CRITERIA,
            "weights": DEMO_BUYER_WEIGHTS,
            "alternatives": DEMO_BUYER_ALTERNATIVES,
            "pairwise_matrix": DEMO_BUYER_PAIRWISE,
            "dematel_direct_matrix": DEMO_BUYER_DEMATEL,
        },
        "textbook_scenario": DEMO_METHODS_TEX_EXAMPLE,
    }
