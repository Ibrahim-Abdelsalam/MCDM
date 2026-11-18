"""Seeded synthetic data generator for the MCDM platform.

Only the inputs are drawn at random: entities, raw values, events, AHP judgments, DEMATEL influences
and expert noise. Every other column is computed from those inputs. The same seed gives a byte-identical
workbook. Each part of the data has its own random stream, so changing one part leaves the others as they are.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

YEARS = list(range(2018, 2024))
SCORE_MIN, SCORE_MAX = 1.0, 10.0
GATE_THRESHOLD = 4.0
MAX_YEAR_CHANGE = 3.0
MAX_CR = 0.10
RI_9 = 1.45
DRIFT_SCALE = 0.6
# Experts differ in how noisy their judgments are, so some matrices reach the CR limit and get redrawn
JUDGMENT_NOISE_RANGE = (0.25, 0.50)
FACTOR_SCALE = 1.3
PANEL_SIZE = 5
DEFAULT_TFN_DELTA = 1
# The label, event and relationship counts below are written for this many companies and scaled for any other number
DEFAULT_SUPPLIERS, DEFAULT_BUYERS = 100, 25
MIN_ENTITIES = 5
MAX_SUPPLIERS, MAX_BUYERS = 500, 200

SHEET_ORDER = [
    "Criteria", "Suppliers", "Buyers", "Supplier_Ratings", "Buyer_Ratings", "Qualification", "Events_Log", "Experts",
    "AHP_Pairwise", "AHP_Pairwise_Fuzzy", "AHP_Weights", "AHP_Weights_Avg", "AHP_Consistency", "Supplier_Business_Vars",
    "Buyer_Business_Vars", "Relationships", "Config", "DEMATEL_Direct", "Fuzzy_TOPSIS_Scale", "Fuzzy_TOPSIS_Ratings",
]
FUZZY_TOPSIS_SCALE = [("Very Low", 1, 1, 3), ("Low", 1, 3, 5), ("Average", 3, 5, 7), ("High", 5, 7, 9), ("Very High", 7, 9, 9)]
SAATY_TERMS = {
    1: "Equal", 2: "Intermediate (2)", 3: "Moderate", 4: "Intermediate (4)", 5: "Strong",
    6: "Intermediate (6)", 7: "Very strong", 8: "Intermediate (8)", 9: "Extreme",
}
INFLUENCE_TERMS = {0: "No influence", 1: "Low", 2: "Medium", 3: "High", 4: "Very high"}
HARM_EVENTS = ("financial_downturn", "quality_incident", "regulatory_penalty", "supply_disruption")
BENEFIT_EVENTS = ("capacity_expansion", "market_expansion", "new_certification", "technology_upgrade")
AGE_BY_SIZE = {"Small": 5, "Medium": 15, "Large": 30, "Enterprise": 50}
EMPLOYEES_BY_SIZE = {"Small": (10, 49), "Medium": (50, 249), "Large": (250, 999), "Enterprise": (1000, 50000)}
REVENUE_M_BY_SIZE = {"Small": (2.2, 7.0), "Medium": (16.0, 35.0), "Large": (70.0, 220.0), "Enterprise": (700.0, 1800.0)}
LEAD_TIME_DAYS = {"FMCG": 14, "Automotive": 30, "Industrial Manufacturing": 35, "Pharmaceutical": 40, "Food & Beverage": 12, "Consumer Goods": 21, "Packaging": 18}
CAPACITY_UNITS = {"FMCG": 90000, "Automotive": 20000, "Industrial Manufacturing": 12000, "Pharmaceutical": 60000, "Food & Beverage": 150000, "Consumer Goods": 70000, "Packaging": 120000}
PAYMENT_TERM_DAYS = {"FMCG": 45, "Automotive": 60, "Industrial Manufacturing": 60, "Pharmaceutical": 60, "Food & Beverage": 30, "Consumer Goods": 45, "Packaging": 45}
ORDER_FREQUENCY_BY_SIZE = {"Small": 24, "Medium": 52, "Large": 104, "Enterprise": 156}
RELATIONSHIPS_PER_BUYER = {"Small": (3, 8), "Medium": (5, 12), "Large": (10, 22), "Enterprise": (27, 41)}
CONTRACT_VALUE_BY_SIZE = {"Small": 50000, "Medium": 250000, "Large": 1000000, "Enterprise": 5000000}
LEAD_TIME_CHOICES = [7, 14, 30, 45, 60, 90]
COLLABORATION_BANDS = {"Excellent": (8.5, 10.0), "Acceptable": (6.5, 8.5), "Weak": (5.0, 6.5), "Failed": (4.0, 5.0), "Terminated": (2.3, 8.9)}
DISPUTE_RATE = {"Excellent": 0.5, "Acceptable": 1.0, "Weak": 2.0, "Failed": 4.0, "Terminated": 2.0}
STATUS_BY_QUALITY = {"Excellent": "Active", "Acceptable": "Active", "Weak": "Under Review", "Failed": "Terminated", "Terminated": "Terminated"}
TERMINATED_RISK_COUNTS = {"High": 15, "Medium": 16, "Low": 11}
ACCEPTABLE_LOW_RISK = 83
STREAMS = {"entities": 1, "events": 2, "raw": 3, "experts": 4, "ahp": 5, "dematel": 6, "ratings": 7, "business": 8, "relationships": 9, "matrix": 10}

CRITERIA_ROWS = [['supplier', 'Compliance and Sustainability', 'benefit (higher raw is better)', 'yes (fail if raw < 4.0)'],
 ['supplier', 'Cost / Price Competitiveness', 'cost (lower raw is better)', 'no'],
 ['supplier', 'Delivery Performance', 'benefit (higher raw is better)', 'no'],
 ['supplier', 'Experience and Track Record', 'benefit (higher raw is better)', 'no'],
 ['supplier', 'Financial Stability', 'benefit (higher raw is better)', 'no'],
 ['supplier', 'Flexibility', 'benefit (higher raw is better)', 'yes (fail if raw < 4.0)'],
 ['supplier', 'Quality Performance', 'benefit (higher raw is better)', 'yes (fail if raw < 4.0)'],
 ['supplier', 'Systems Integration', 'benefit (higher raw is better)', 'no'],
 ['supplier', 'Technical Capability / Process Capability', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Compliance & Regulatory Standards', 'benefit (higher raw is better)', 'yes (fail if raw < 4.0)'],
 ['buyer', 'Demand Stability & Predictability', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Financial Stability & Creditworthiness', 'benefit (higher raw is better)', 'yes (fail if raw < 4.0)'],
 ['buyer', 'Long-Term Strategic Value', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Market Reputation & Brand Impact', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Order Volume & Growth Potential', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Payment Performance', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Responsiveness & Collaboration', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Technical Sophistication (Systems)', 'benefit (higher raw is better)', 'no']]

# Order of the criteria in every pairwise and DEMATEL matrix
AHP_ORDER = {'supplier': ['Quality Performance', 'Compliance and Sustainability', 'Cost / Price Competitiveness', 'Delivery Performance',
              'Experience and Track Record', 'Financial Stability', 'Flexibility', 'Systems Integration',
              'Technical Capability / Process Capability'],
 'buyer': ['Compliance & Regulatory Standards', 'Demand Stability & Predictability', 'Financial Stability & Creditworthiness',
           'Long-Term Strategic Value', 'Market Reputation & Brand Impact', 'Order Volume & Growth Potential', 'Payment Performance',
           'Responsiveness & Collaboration', 'Technical Sophistication (Systems)']}

EXPERT_INDUSTRIES = ['FMCG', 'Automotive', 'Industrial Manufacturing', 'Pharmaceutical', 'Food & Beverage', 'Consumer Goods', 'Packaging']

EXPERT_ROLES = {'supplier': ['Procurement', 'Quality', 'Supply Chain', 'Operations', 'Finance'],
 'buyer': ['Sales', 'Customer Management', 'Finance', 'Commercial', 'Account Management']}

# How many companies carry each label; the seed only decides which company gets which
ENTITY_COUNTS = {'supplier': {'industry': {'Automotive': 14,
                           'Consumer Goods': 15,
                           'FMCG': 14,
                           'Food & Beverage': 16,
                           'Industrial Manufacturing': 14,
                           'Packaging': 13,
                           'Pharmaceutical': 14},
              'country': {'Brazil': 1,
                          'Canada': 11,
                          'Chile': 1,
                          'China': 2,
                          'Egypt': 2,
                          'France': 1,
                          'Germany': 6,
                          'India': 2,
                          'Italy': 1,
                          'Japan': 5,
                          'Jordan': 2,
                          'Kenya': 1,
                          'Mexico': 8,
                          'Netherlands': 1,
                          'Nigeria': 2,
                          'Poland': 2,
                          'Saudi Arabia': 1,
                          'Singapore': 3,
                          'South Africa': 1,
                          'South Korea': 4,
                          'Spain': 3,
                          'Sweden': 3,
                          'Switzerland': 4,
                          'Taiwan': 9,
                          'Thailand': 3,
                          'Turkey': 2,
                          'UAE': 4,
                          'UK': 1,
                          'USA': 9,
                          'Vietnam': 5},
              'company_size': {'Enterprise': 15, 'Large': 33, 'Medium': 31, 'Small': 21},
              'strategic_segment': {'Bottleneck': 19, 'Leverage': 17, 'Routine': 27, 'Strategic': 37},
              'risk_segment': {'Critical': 18, 'High': 26, 'Low': 22, 'Medium': 34}},
 'buyer': {'industry': {'Automotive': 4,
                        'Consumer Goods': 2,
                        'FMCG': 4,
                        'Food & Beverage': 4,
                        'Industrial Manufacturing': 3,
                        'Packaging': 3,
                        'Pharmaceutical': 5},
           'country': {'Brazil': 1,
                       'Canada': 2,
                       'Chile': 2,
                       'France': 1,
                       'India': 1,
                       'Jordan': 2,
                       'Mexico': 1,
                       'Netherlands': 1,
                       'Nigeria': 1,
                       'Poland': 1,
                       'Singapore': 1,
                       'Switzerland': 2,
                       'Thailand': 1,
                       'Turkey': 1,
                       'UK': 3,
                       'USA': 2,
                       'Vietnam': 2},
           'company_size': {'Enterprise': 4, 'Large': 7, 'Medium': 5, 'Small': 9},
           'strategic_segment': {'Bottleneck': 7, 'Leverage': 7, 'Routine': 8, 'Strategic': 3},
           'risk_segment': {'Critical': 6, 'High': 3, 'Low': 7, 'Medium': 9}}}

EVENT_COUNTS = {'buyer': {'capacity_expansion': 7,
           'financial_downturn': 3,
           'management_change': 3,
           'market_expansion': 7,
           'merger_acquisition': 8,
           'new_certification': 3,
           'quality_incident': 7,
           'regulatory_penalty': 8,
           'supply_disruption': 8,
           'technology_upgrade': 6},
 'supplier': {'capacity_expansion': 20,
              'financial_downturn': 19,
              'management_change': 18,
              'market_expansion': 20,
              'merger_acquisition': 19,
              'new_certification': 19,
              'quality_incident': 22,
              'regulatory_penalty': 18,
              'supply_disruption': 22,
              'technology_upgrade': 19}}

# Criteria each event type can affect
EVENT_CRITERIA = {'buyer': {'capacity_expansion': ['Demand Stability & Predictability', 'Long-Term Strategic Value', 'Order Volume & Growth Potential'],
           'financial_downturn': ['Order Volume & Growth Potential', 'Payment Performance'],
           'management_change': ['Long-Term Strategic Value', 'Responsiveness & Collaboration'],
           'market_expansion': ['Long-Term Strategic Value', 'Market Reputation & Brand Impact', 'Order Volume & Growth Potential'],
           'merger_acquisition': ['Financial Stability & Creditworthiness', 'Long-Term Strategic Value', 'Market Reputation & Brand Impact',
                                  'Technical Sophistication (Systems)'],
           'new_certification': ['Compliance & Regulatory Standards', 'Technical Sophistication (Systems)'],
           'quality_incident': ['Compliance & Regulatory Standards', 'Market Reputation & Brand Impact'],
           'regulatory_penalty': ['Financial Stability & Creditworthiness', 'Market Reputation & Brand Impact'],
           'supply_disruption': ['Demand Stability & Predictability', 'Order Volume & Growth Potential', 'Responsiveness & Collaboration'],
           'technology_upgrade': ['Responsiveness & Collaboration', 'Technical Sophistication (Systems)']},
 'supplier': {'capacity_expansion': ['Cost / Price Competitiveness', 'Delivery Performance', 'Flexibility'],
              'financial_downturn': ['Cost / Price Competitiveness', 'Financial Stability', 'Flexibility'],
              'management_change': ['Compliance and Sustainability', 'Flexibility', 'Systems Integration'],
              'market_expansion': ['Cost / Price Competitiveness', 'Experience and Track Record', 'Financial Stability', 'Flexibility'],
              'merger_acquisition': ['Cost / Price Competitiveness', 'Experience and Track Record', 'Financial Stability', 'Systems Integration'],
              'new_certification': ['Compliance and Sustainability', 'Quality Performance'],
              'quality_incident': ['Compliance and Sustainability', 'Quality Performance', 'Technical Capability / Process Capability'],
              'regulatory_penalty': ['Compliance and Sustainability', 'Financial Stability'],
              'supply_disruption': ['Cost / Price Competitiveness', 'Delivery Performance', 'Flexibility'],
              'technology_upgrade': ['Quality Performance', 'Systems Integration', 'Technical Capability / Process Capability']}}

RELATIONSHIP_COUNTS = {'relationship_quality': {'Acceptable': 117, 'Excellent': 32, 'Failed': 37, 'Terminated': 42, 'Weak': 117},
 'contract_type': {'Annual': 80, 'Framework': 84, 'Multi-Year': 97, 'Spot': 84},
 'order_frequency': {'Bi-Weekly': 84, 'Monthly': 83, 'Quarterly': 88, 'Weekly': 90},
 'payment_terms': {'Net 15': 66, 'Net 30': 72, 'Net 45': 61, 'Net 60': 71, 'Net 90': 75},
 'start_year': {'2018': 121, '2019': 52, '2020': 39, '2021': 60, '2022': 45, '2023': 28}}

# Supplier sizes a buyer of each size prefers
SIZE_COMPATIBILITY = {'Small': ['Small', 'Medium'],
 'Medium': ['Small', 'Medium', 'Large'],
 'Large': ['Medium', 'Large', 'Enterprise'],
 'Enterprise': ['Large', 'Enterprise']}

# Typical importance of each criterion per industry, which experts' judgments vary around
AHP_BASE_WEIGHTS = {'supplier': {'Automotive': {'Quality Performance': 0.1511,
                             'Compliance and Sustainability': 0.0899,
                             'Cost / Price Competitiveness': 0.0887,
                             'Delivery Performance': 0.1426,
                             'Experience and Track Record': 0.0794,
                             'Financial Stability': 0.121,
                             'Flexibility': 0.0762,
                             'Systems Integration': 0.1002,
                             'Technical Capability / Process Capability': 0.1508},
              'Consumer Goods': {'Quality Performance': 0.1186,
                                 'Compliance and Sustainability': 0.0942,
                                 'Cost / Price Competitiveness': 0.1683,
                                 'Delivery Performance': 0.1673,
                                 'Experience and Track Record': 0.0641,
                                 'Financial Stability': 0.0809,
                                 'Flexibility': 0.1568,
                                 'Systems Integration': 0.0708,
                                 'Technical Capability / Process Capability': 0.079},
              'FMCG': {'Quality Performance': 0.123,
                       'Compliance and Sustainability': 0.0868,
                       'Cost / Price Competitiveness': 0.1293,
                       'Delivery Performance': 0.1663,
                       'Experience and Track Record': 0.0706,
                       'Financial Stability': 0.1055,
                       'Flexibility': 0.1457,
                       'Systems Integration': 0.0986,
                       'Technical Capability / Process Capability': 0.0742},
              'Food & Beverage': {'Quality Performance': 0.1471,
                                  'Compliance and Sustainability': 0.1506,
                                  'Cost / Price Competitiveness': 0.093,
                                  'Delivery Performance': 0.1669,
                                  'Experience and Track Record': 0.0831,
                                  'Financial Stability': 0.0809,
                                  'Flexibility': 0.1268,
                                  'Systems Integration': 0.0758,
                                  'Technical Capability / Process Capability': 0.0759},
              'Industrial Manufacturing': {'Quality Performance': 0.1387,
                                           'Compliance and Sustainability': 0.0776,
                                           'Cost / Price Competitiveness': 0.0914,
                                           'Delivery Performance': 0.1001,
                                           'Experience and Track Record': 0.1345,
                                           'Financial Stability': 0.121,
                                           'Flexibility': 0.0855,
                                           'Systems Integration': 0.0958,
                                           'Technical Capability / Process Capability': 0.1554},
              'Packaging': {'Quality Performance': 0.1514,
                            'Compliance and Sustainability': 0.0686,
                            'Cost / Price Competitiveness': 0.1517,
                            'Delivery Performance': 0.1542,
                            'Experience and Track Record': 0.0763,
                            'Financial Stability': 0.0872,
                            'Flexibility': 0.1706,
                            'Systems Integration': 0.0502,
                            'Technical Capability / Process Capability': 0.0898},
              'Pharmaceutical': {'Quality Performance': 0.1363,
                                 'Compliance and Sustainability': 0.1567,
                                 'Cost / Price Competitiveness': 0.0598,
                                 'Delivery Performance': 0.1127,
                                 'Experience and Track Record': 0.1188,
                                 'Financial Stability': 0.0974,
                                 'Flexibility': 0.061,
                                 'Systems Integration': 0.1226,
                                 'Technical Capability / Process Capability': 0.1346}},
 'buyer': {'Automotive': {'Compliance & Regulatory Standards': 0.0859,
                          'Demand Stability & Predictability': 0.1597,
                          'Financial Stability & Creditworthiness': 0.1524,
                          'Long-Term Strategic Value': 0.1362,
                          'Market Reputation & Brand Impact': 0.08,
                          'Order Volume & Growth Potential': 0.1174,
                          'Payment Performance': 0.0892,
                          'Responsiveness & Collaboration': 0.0753,
                          'Technical Sophistication (Systems)': 0.1038},
           'Consumer Goods': {'Compliance & Regulatory Standards': 0.0871,
                              'Demand Stability & Predictability': 0.1134,
                              'Financial Stability & Creditworthiness': 0.0939,
                              'Long-Term Strategic Value': 0.0952,
                              'Market Reputation & Brand Impact': 0.1354,
                              'Order Volume & Growth Potential': 0.1357,
                              'Payment Performance': 0.1293,
                              'Responsiveness & Collaboration': 0.1387,
                              'Technical Sophistication (Systems)': 0.0712},
           'FMCG': {'Compliance & Regulatory Standards': 0.0869,
                    'Demand Stability & Predictability': 0.1062,
                    'Financial Stability & Creditworthiness': 0.1185,
                    'Long-Term Strategic Value': 0.0843,
                    'Market Reputation & Brand Impact': 0.085,
                    'Order Volume & Growth Potential': 0.1598,
                    'Payment Performance': 0.1319,
                    'Responsiveness & Collaboration': 0.1708,
                    'Technical Sophistication (Systems)': 0.0565},
           'Food & Beverage': {'Compliance & Regulatory Standards': 0.1188,
                               'Demand Stability & Predictability': 0.1311,
                               'Financial Stability & Creditworthiness': 0.1151,
                               'Long-Term Strategic Value': 0.0926,
                               'Market Reputation & Brand Impact': 0.1077,
                               'Order Volume & Growth Potential': 0.1341,
                               'Payment Performance': 0.127,
                               'Responsiveness & Collaboration': 0.1012,
                               'Technical Sophistication (Systems)': 0.0724},
           'Industrial Manufacturing': {'Compliance & Regulatory Standards': 0.1014,
                                        'Demand Stability & Predictability': 0.1272,
                                        'Financial Stability & Creditworthiness': 0.1311,
                                        'Long-Term Strategic Value': 0.1145,
                                        'Market Reputation & Brand Impact': 0.0671,
                                        'Order Volume & Growth Potential': 0.1356,
                                        'Payment Performance': 0.1343,
                                        'Responsiveness & Collaboration': 0.0848,
                                        'Technical Sophistication (Systems)': 0.1039},
           'Packaging': {'Compliance & Regulatory Standards': 0.063,
                         'Demand Stability & Predictability': 0.1151,
                         'Financial Stability & Creditworthiness': 0.123,
                         'Long-Term Strategic Value': 0.0953,
                         'Market Reputation & Brand Impact': 0.0506,
                         'Order Volume & Growth Potential': 0.1758,
                         'Payment Performance': 0.1509,
                         'Responsiveness & Collaboration': 0.1546,
                         'Technical Sophistication (Systems)': 0.0718},
           'Pharmaceutical': {'Compliance & Regulatory Standards': 0.1452,
                              'Demand Stability & Predictability': 0.1114,
                              'Financial Stability & Creditworthiness': 0.1304,
                              'Long-Term Strategic Value': 0.1079,
                              'Market Reputation & Brand Impact': 0.1133,
                              'Order Volume & Growth Potential': 0.0957,
                              'Payment Performance': 0.1045,
                              'Responsiveness & Collaboration': 0.0926,
                              'Technical Sophistication (Systems)': 0.0991}}}

# Typical raw value per industry and criterion
INDUSTRY_BASE = {'FMCG': {'supplier': {'Compliance and Sustainability': 5.5,
                       'Cost / Price Competitiveness': 8.3,
                       'Delivery Performance': 9.0,
                       'Experience and Track Record': 5.5,
                       'Financial Stability': 6.0,
                       'Flexibility': 8.5,
                       'Quality Performance': 7.0,
                       'Systems Integration': 6.0,
                       'Technical Capability / Process Capability': 5.5},
          'buyer': {'Compliance & Regulatory Standards': 5.5,
                    'Demand Stability & Predictability': 6.5,
                    'Financial Stability & Creditworthiness': 7.0,
                    'Long-Term Strategic Value': 5.5,
                    'Market Reputation & Brand Impact': 7.5,
                    'Order Volume & Growth Potential': 8.5,
                    'Payment Performance': 8.0,
                    'Responsiveness & Collaboration': 7.5,
                    'Technical Sophistication (Systems)': 5.0}},
 'Food & Beverage': {'supplier': {'Compliance and Sustainability': 9.5,
                                  'Cost / Price Competitiveness': 6.5,
                                  'Delivery Performance': 8.5,
                                  'Experience and Track Record': 6.5,
                                  'Financial Stability': 7.0,
                                  'Flexibility': 6.0,
                                  'Quality Performance': 10.0,
                                  'Systems Integration': 5.5,
                                  'Technical Capability / Process Capability': 6.5},
                     'buyer': {'Compliance & Regulatory Standards': 8.5,
                               'Demand Stability & Predictability': 7.0,
                               'Financial Stability & Creditworthiness': 7.0,
                               'Long-Term Strategic Value': 5.5,
                               'Market Reputation & Brand Impact': 6.5,
                               'Order Volume & Growth Potential': 7.5,
                               'Payment Performance': 7.0,
                               'Responsiveness & Collaboration': 6.5,
                               'Technical Sophistication (Systems)': 5.0}},
 'Automotive': {'supplier': {'Compliance and Sustainability': 7.0,
                             'Cost / Price Competitiveness': 7.0,
                             'Delivery Performance': 9.5,
                             'Experience and Track Record': 7.5,
                             'Financial Stability': 8.0,
                             'Flexibility': 5.5,
                             'Quality Performance': 10.5,
                             'Systems Integration': 8.0,
                             'Technical Capability / Process Capability': 10.0},
                'buyer': {'Compliance & Regulatory Standards': 7.0,
                          'Demand Stability & Predictability': 9.0,
                          'Financial Stability & Creditworthiness': 8.0,
                          'Long-Term Strategic Value': 7.5,
                          'Market Reputation & Brand Impact': 6.5,
                          'Order Volume & Growth Potential': 7.5,
                          'Payment Performance': 7.0,
                          'Responsiveness & Collaboration': 6.5,
                          'Technical Sophistication (Systems)': 8.0}},
 'Industrial Manufacturing': {'supplier': {'Compliance and Sustainability': 6.0,
                                           'Cost / Price Competitiveness': 8.0,
                                           'Delivery Performance': 7.5,
                                           'Experience and Track Record': 8.5,
                                           'Financial Stability': 7.0,
                                           'Flexibility': 6.0,
                                           'Quality Performance': 7.5,
                                           'Systems Integration': 7.0,
                                           'Technical Capability / Process Capability': 9.3},
                              'buyer': {'Compliance & Regulatory Standards': 6.0,
                                        'Demand Stability & Predictability': 7.5,
                                        'Financial Stability & Creditworthiness': 7.0,
                                        'Long-Term Strategic Value': 6.5,
                                        'Market Reputation & Brand Impact': 5.5,
                                        'Order Volume & Growth Potential': 8.0,
                                        'Payment Performance': 7.5,
                                        'Responsiveness & Collaboration': 6.0,
                                        'Technical Sophistication (Systems)': 7.0}},
 'Packaging': {'supplier': {'Compliance and Sustainability': 5.5,
                            'Cost / Price Competitiveness': 9.5,
                            'Delivery Performance': 8.0,
                            'Experience and Track Record': 5.5,
                            'Financial Stability': 6.0,
                            'Flexibility': 9.8,
                            'Quality Performance': 8.0,
                            'Systems Integration': 5.0,
                            'Technical Capability / Process Capability': 6.5},
               'buyer': {'Compliance & Regulatory Standards': 5.0,
                         'Demand Stability & Predictability': 7.0,
                         'Financial Stability & Creditworthiness': 6.0,
                         'Long-Term Strategic Value': 5.0,
                         'Market Reputation & Brand Impact': 5.0,
                         'Order Volume & Growth Potential': 8.5,
                         'Payment Performance': 7.5,
                         'Responsiveness & Collaboration': 7.0,
                         'Technical Sophistication (Systems)': 5.0}},
 'Pharmaceutical': {'supplier': {'Compliance and Sustainability': 11.0,
                                 'Cost / Price Competitiveness': 4.5,
                                 'Delivery Performance': 8.0,
                                 'Experience and Track Record': 9.0,
                                 'Financial Stability': 8.0,
                                 'Flexibility': 5.0,
                                 'Quality Performance': 11.0,
                                 'Systems Integration': 7.5,
                                 'Technical Capability / Process Capability': 9.3},
                    'buyer': {'Compliance & Regulatory Standards': 9.5,
                              'Demand Stability & Predictability': 7.0,
                              'Financial Stability & Creditworthiness': 8.0,
                              'Long-Term Strategic Value': 7.0,
                              'Market Reputation & Brand Impact': 7.0,
                              'Order Volume & Growth Potential': 6.5,
                              'Payment Performance': 8.0,
                              'Responsiveness & Collaboration': 6.0,
                              'Technical Sophistication (Systems)': 7.0}},
 'Consumer Goods': {'supplier': {'Compliance and Sustainability': 6.0,
                                 'Cost / Price Competitiveness': 8.0,
                                 'Delivery Performance': 8.0,
                                 'Experience and Track Record': 5.5,
                                 'Financial Stability': 6.0,
                                 'Flexibility': 7.8,
                                 'Quality Performance': 7.0,
                                 'Systems Integration': 5.5,
                                 'Technical Capability / Process Capability': 5.5},
                    'buyer': {'Compliance & Regulatory Standards': 5.5,
                              'Demand Stability & Predictability': 6.5,
                              'Financial Stability & Creditworthiness': 6.5,
                              'Long-Term Strategic Value': 6.0,
                              'Market Reputation & Brand Impact': 8.5,
                              'Order Volume & Growth Potential': 8.5,
                              'Payment Performance': 7.0,
                              'Responsiveness & Collaboration': 7.5,
                              'Technical Sophistication (Systems)': 5.5}}}

INDUSTRY_VOLATILITY = {'FMCG': 0.12,
 'Food & Beverage': 0.1,
 'Automotive': 0.08,
 'Industrial Manufacturing': 0.09,
 'Packaging': 0.11,
 'Pharmaceutical': 0.06,
 'Consumer Goods': 0.11}

# Hidden company factors and how strongly each drives a criterion
LATENT_FACTORS = {'supplier': {'operational_capability': {'Quality Performance': 0.85,
                                         'Delivery Performance': 0.8,
                                         'Technical Capability / Process Capability': 0.75,
                                         'Flexibility': 0.6,
                                         'Systems Integration': 0.25},
              'business_maturity': {'Financial Stability': 0.85,
                                    'Experience and Track Record': 0.8,
                                    'Systems Integration': 0.55,
                                    'Quality Performance': 0.2,
                                    'Compliance and Sustainability': 0.3},
              'compliance_posture': {'Compliance and Sustainability': 0.85, 'Quality Performance': 0.15},
              'commercial_competitiveness': {'Cost / Price Competitiveness': 0.9, 'Flexibility': 0.2}},
 'buyer': {'financial_health': {'Financial Stability & Creditworthiness': 0.85, 'Payment Performance': 0.8, 'Order Volume & Growth Potential': 0.55},
           'operational_maturity': {'Demand Stability & Predictability': 0.8,
                                    'Technical Sophistication (Systems)': 0.75,
                                    'Responsiveness & Collaboration': 0.65},
           'strategic_positioning': {'Long-Term Strategic Value': 0.85,
                                     'Market Reputation & Brand Impact': 0.8,
                                     'Order Volume & Growth Potential': 0.35},
           'compliance_culture': {'Compliance & Regulatory Standards': 0.9}}}

# Shift of the hidden factors by company size
SIZE_ADJUSTMENTS = {'Small': {'operational_capability': -0.3,
           'business_maturity': -0.8,
           'compliance_posture': -0.4,
           'commercial_competitiveness': 0.2,
           'financial_health': -0.6,
           'operational_maturity': -0.5,
           'strategic_positioning': -0.7,
           'compliance_culture': -0.4},
 'Medium': {'operational_capability': 0.0,
            'business_maturity': 0.0,
            'compliance_posture': 0.0,
            'commercial_competitiveness': 0.0,
            'financial_health': 0.0,
            'operational_maturity': 0.0,
            'strategic_positioning': 0.0,
            'compliance_culture': 0.0},
 'Large': {'operational_capability': 0.3,
           'business_maturity': 0.5,
           'compliance_posture': 0.3,
           'commercial_competitiveness': -0.1,
           'financial_health': 0.4,
           'operational_maturity': 0.4,
           'strategic_positioning': 0.5,
           'compliance_culture': 0.3},
 'Enterprise': {'operational_capability': 0.5,
                'business_maturity': 0.8,
                'compliance_posture': 0.6,
                'commercial_competitiveness': -0.3,
                'financial_health': 0.7,
                'operational_maturity': 0.6,
                'strategic_positioning': 0.8,
                'compliance_culture': 0.5}}

# Year-to-year behaviour of each criterion
TEMPORAL = {'Quality Performance': {'persistence': 0.92, 'drift_std': 0.25},
 'Compliance and Sustainability': {'persistence': 0.94, 'drift_std': 0.2},
 'Cost / Price Competitiveness': {'persistence': 0.88, 'drift_std': 0.35},
 'Delivery Performance': {'persistence': 0.9, 'drift_std': 0.3},
 'Experience and Track Record': {'persistence': 0.96, 'drift_std': 0.15},
 'Financial Stability': {'persistence': 0.93, 'drift_std': 0.22},
 'Flexibility': {'persistence': 0.87, 'drift_std': 0.35},
 'Systems Integration': {'persistence': 0.95, 'drift_std': 0.18},
 'Technical Capability / Process Capability': {'persistence': 0.93, 'drift_std': 0.2},
 'Compliance & Regulatory Standards': {'persistence': 0.94, 'drift_std': 0.18},
 'Demand Stability & Predictability': {'persistence': 0.88, 'drift_std': 0.32},
 'Financial Stability & Creditworthiness': {'persistence': 0.93, 'drift_std': 0.22},
 'Long-Term Strategic Value': {'persistence': 0.95, 'drift_std': 0.15},
 'Market Reputation & Brand Impact': {'persistence': 0.96, 'drift_std': 0.12},
 'Order Volume & Growth Potential': {'persistence': 0.86, 'drift_std': 0.35},
 'Payment Performance': {'persistence': 0.91, 'drift_std': 0.25},
 'Responsiveness & Collaboration': {'persistence': 0.89, 'drift_std': 0.28},
 'Technical Sophistication (Systems)': {'persistence': 0.95, 'drift_std': 0.18}}

# Range an event's impact is drawn from
SHOCK_RANGE = {'Quality Performance': (-2.0, 1.5),
 'Compliance and Sustainability': (-1.5, 2.0),
 'Cost / Price Competitiveness': (-1.5, 1.5),
 'Delivery Performance': (-2.0, 1.0),
 'Experience and Track Record': (-1.0, 1.5),
 'Financial Stability': (-2.5, 1.0),
 'Flexibility': (-1.5, 1.5),
 'Systems Integration': (-0.5, 2.0),
 'Technical Capability / Process Capability': (-1.0, 2.0),
 'Compliance & Regulatory Standards': (-1.5, 2.0),
 'Demand Stability & Predictability': (-2.0, 1.5),
 'Financial Stability & Creditworthiness': (-2.5, 1.0),
 'Long-Term Strategic Value': (-1.0, 1.5),
 'Market Reputation & Brand Impact': (-1.5, 1.0),
 'Order Volume & Growth Potential': (-2.0, 2.0),
 'Payment Performance': (-2.0, 1.0),
 'Responsiveness & Collaboration': (-1.5, 1.5),
 'Technical Sophistication (Systems)': (-0.5, 2.0)}

# Assumed typical influence of the row criterion on the column criterion; experts vary around it
DEMATEL_PRIORS = {'supplier': {'Technical Capability / Process Capability': {'Quality Performance': 4,
                                                            'Delivery Performance': 3,
                                                            'Flexibility': 3,
                                                            'Cost / Price Competitiveness': 2,
                                                            'Compliance and Sustainability': 2,
                                                            'Systems Integration': 2,
                                                            'Experience and Track Record': 1,
                                                            'Financial Stability': 1},
              'Systems Integration': {'Delivery Performance': 3,
                                      'Flexibility': 3,
                                      'Quality Performance': 2,
                                      'Cost / Price Competitiveness': 2,
                                      'Technical Capability / Process Capability': 2,
                                      'Compliance and Sustainability': 2,
                                      'Experience and Track Record': 1,
                                      'Financial Stability': 1},
              'Experience and Track Record': {'Technical Capability / Process Capability': 3,
                                              'Quality Performance': 3,
                                              'Delivery Performance': 2,
                                              'Compliance and Sustainability': 2,
                                              'Financial Stability': 2,
                                              'Systems Integration': 2,
                                              'Flexibility': 1,
                                              'Cost / Price Competitiveness': 1},
              'Financial Stability': {'Technical Capability / Process Capability': 3,
                                      'Systems Integration': 3,
                                      'Compliance and Sustainability': 2,
                                      'Cost / Price Competitiveness': 2,
                                      'Flexibility': 2,
                                      'Delivery Performance': 1,
                                      'Quality Performance': 1,
                                      'Experience and Track Record': 1},
              'Compliance and Sustainability': {'Quality Performance': 2,
                                                'Financial Stability': 1,
                                                'Cost / Price Competitiveness': 1,
                                                'Delivery Performance': 1,
                                                'Experience and Track Record': 1,
                                                'Technical Capability / Process Capability': 1,
                                                'Systems Integration': 1,
                                                'Flexibility': 1},
              'Quality Performance': {'Cost / Price Competitiveness': 2,
                                      'Delivery Performance': 2,
                                      'Financial Stability': 2,
                                      'Compliance and Sustainability': 2,
                                      'Experience and Track Record': 2,
                                      'Technical Capability / Process Capability': 1,
                                      'Flexibility': 1,
                                      'Systems Integration': 1},
              'Delivery Performance': {'Experience and Track Record': 2,
                                       'Financial Stability': 1,
                                       'Cost / Price Competitiveness': 1,
                                       'Flexibility': 1,
                                       'Quality Performance': 1,
                                       'Compliance and Sustainability': 0,
                                       'Systems Integration': 0,
                                       'Technical Capability / Process Capability': 0},
              'Flexibility': {'Delivery Performance': 3,
                              'Cost / Price Competitiveness': 1,
                              'Financial Stability': 1,
                              'Experience and Track Record': 1,
                              'Systems Integration': 1,
                              'Quality Performance': 0,
                              'Technical Capability / Process Capability': 0,
                              'Compliance and Sustainability': 0},
              'Cost / Price Competitiveness': {'Financial Stability': 3,
                                               'Quality Performance': 1,
                                               'Delivery Performance': 1,
                                               'Flexibility': 1,
                                               'Compliance and Sustainability': 1,
                                               'Technical Capability / Process Capability': 1,
                                               'Systems Integration': 1,
                                               'Experience and Track Record': 0}},
 'buyer': {'Financial Stability & Creditworthiness': {'Payment Performance': 4,
                                                      'Order Volume & Growth Potential': 3,
                                                      'Long-Term Strategic Value': 3,
                                                      'Market Reputation & Brand Impact': 2,
                                                      'Technical Sophistication (Systems)': 2,
                                                      'Compliance & Regulatory Standards': 1,
                                                      'Demand Stability & Predictability': 1,
                                                      'Responsiveness & Collaboration': 1},
           'Payment Performance': {'Market Reputation & Brand Impact': 3,
                                   'Long-Term Strategic Value': 3,
                                   'Financial Stability & Creditworthiness': 2,
                                   'Responsiveness & Collaboration': 1,
                                   'Order Volume & Growth Potential': 1,
                                   'Demand Stability & Predictability': 1,
                                   'Compliance & Regulatory Standards': 1,
                                   'Technical Sophistication (Systems)': 0},
           'Technical Sophistication (Systems)': {'Demand Stability & Predictability': 3,
                                                  'Responsiveness & Collaboration': 3,
                                                  'Payment Performance': 2,
                                                  'Compliance & Regulatory Standards': 2,
                                                  'Long-Term Strategic Value': 1,
                                                  'Order Volume & Growth Potential': 1,
                                                  'Market Reputation & Brand Impact': 1,
                                                  'Financial Stability & Creditworthiness': 1},
           'Demand Stability & Predictability': {'Order Volume & Growth Potential': 2,
                                                 'Long-Term Strategic Value': 2,
                                                 'Payment Performance': 1,
                                                 'Financial Stability & Creditworthiness': 1,
                                                 'Responsiveness & Collaboration': 1,
                                                 'Market Reputation & Brand Impact': 1,
                                                 'Technical Sophistication (Systems)': 0,
                                                 'Compliance & Regulatory Standards': 0},
           'Order Volume & Growth Potential': {'Long-Term Strategic Value': 4,
                                               'Financial Stability & Creditworthiness': 2,
                                               'Market Reputation & Brand Impact': 2,
                                               'Demand Stability & Predictability': 2,
                                               'Technical Sophistication (Systems)': 1,
                                               'Payment Performance': 1,
                                               'Responsiveness & Collaboration': 1,
                                               'Compliance & Regulatory Standards': 0},
           'Responsiveness & Collaboration': {'Long-Term Strategic Value': 2,
                                              'Market Reputation & Brand Impact': 2,
                                              'Demand Stability & Predictability': 2,
                                              'Order Volume & Growth Potential': 1,
                                              'Payment Performance': 1,
                                              'Compliance & Regulatory Standards': 1,
                                              'Technical Sophistication (Systems)': 0,
                                              'Financial Stability & Creditworthiness': 0},
           'Compliance & Regulatory Standards': {'Market Reputation & Brand Impact': 3,
                                                 'Long-Term Strategic Value': 2,
                                                 'Financial Stability & Creditworthiness': 1,
                                                 'Payment Performance': 1,
                                                 'Technical Sophistication (Systems)': 1,
                                                 'Order Volume & Growth Potential': 1,
                                                 'Responsiveness & Collaboration': 1,
                                                 'Demand Stability & Predictability': 0},
           'Market Reputation & Brand Impact': {'Order Volume & Growth Potential': 2,
                                                'Long-Term Strategic Value': 2,
                                                'Financial Stability & Creditworthiness': 1,
                                                'Demand Stability & Predictability': 1,
                                                'Compliance & Regulatory Standards': 1,
                                                'Responsiveness & Collaboration': 0,
                                                'Payment Performance': 0,
                                                'Technical Sophistication (Systems)': 0},
           'Long-Term Strategic Value': {'Order Volume & Growth Potential': 3,
                                         'Responsiveness & Collaboration': 2,
                                         'Technical Sophistication (Systems)': 2,
                                         'Demand Stability & Predictability': 2,
                                         'Market Reputation & Brand Impact': 2,
                                         'Financial Stability & Creditworthiness': 1,
                                         'Compliance & Regulatory Standards': 1,
                                         'Payment Performance': 1}}}

COLUMN_WIDTHS = {'Criteria': {'A': 13.0, 'B': 43.0, 'C': 32.0, 'D': 25.0},
 'Suppliers': {'A': 11.0, 'B': 26.0, 'C': 14.0, 'D': 20.3, 'E': 22.7, 'F': 14.0, 'G': 15.0, 'I': 19.0},
 'Buyers': {'A': 11.0, 'B': 26.0, 'C': 13.0, 'D': 14.0, 'E': 19.0, 'F': 14.0, 'G': 15.0, 'I': 19.0},
 'Supplier_Ratings': {'A': 11.0, 'B': 10.0, 'C': 43.0, 'D': 14.0, 'E': 15.0, 'F': 13.0},
 'Buyer_Ratings': {'A': 11.0, 'B': 10.0, 'C': 40.0, 'D': 14.0, 'E': 11.0, 'F': 13.0},
 'Qualification': {'A': 11.0, 'B': 10.0, 'C': 14.0},
 'Events_Log': {'A': 11.0, 'B': 10.0, 'C': 20.0, 'D': 25.5, 'E': 43.0},
 'Experts': {'A': 17.0, 'B': 26.0, 'C': 19.0, 'D': 21.0, 'E': 13.0, 'F': 21.0},
 'AHP_Pairwise': {'A': 11.0, 'B': 14.0, 'C': 10.0, 'D': 31.0, 'E': 43.0, 'F': 25.7, 'G': 32.0},
 'AHP_Pairwise_Fuzzy': {'A': 11.0, 'B': 14.0, 'C': 10.0, 'D': 31.0, 'E': 43.0, 'F': 10.0, 'G': 20.0, 'H': 10.0},
 'AHP_Weights': {'A': 11.0, 'B': 14.0, 'C': 10.0, 'D': 43.0, 'E': 12.0},
 'AHP_Weights_Avg': {'A': 14.0, 'B': 10.0, 'C': 14.0, 'D': 43.0, 'E': 18.0, 'F': 15.0},
 'AHP_Consistency': {'A': 11.0, 'B': 14.0, 'C': 10.0, 'D': 12.0, 'E': 10.0},
 'Supplier_Business_Vars': {'A': 11.0,
                            'B': 10.0,
                            'C': 13.0,
                            'D': 23.0,
                            'E': 24.0,
                            'F': 28.0,
                            'G': 27.0,
                            'H': 11.0,
                            'I': 22.0,
                            'J': 17.0,
                            'K': 18.0,
                            'L': 22.0,
                            'M': 19.0,
                            'N': 23.0,
                            'O': 26.0,
                            'P': 16.0,
                            'R': 30.0},
 'Buyer_Business_Vars': {'A': 11.0,
                         'B': 10.0,
                         'C': 25.0,
                         'D': 26.0,
                         'E': 19.0,
                         'F': 22.0,
                         'G': 20.0,
                         'H': 18.0,
                         'I': 15.0,
                         'K': 16.0,
                         'L': 22.0,
                         'M': 35.0,
                         'N': 23.0,
                         'O': 19.0,
                         'P': 18.0},
 'Relationships': {'A': 18.3,
                   'B': 17.5,
                   'C': 18.8,
                   'D': 15.0,
                   'E': 13.8,
                   'F': 24.0,
                   'G': 24.8,
                   'H': 20.5,
                   'I': 26.8,
                   'J': 19.3,
                   'K': 23.5,
                   'L': 20.2,
                   'M': 26.3,
                   'N': 30.0,
                   'O': 17.5,
                   'P': 21.0,
                   'Q': 15.0,
                   'R': 24.0,
                   'S': 21.0,
                   'T': 19.0,
                   'U': 27.0},
 'Config': {'A': 14.0, 'B': 8.0, 'C': 92.0},
 'DEMATEL_Direct': {'A': 11.0, 'B': 14.0, 'C': 10.0, 'D': 40.0, 'E': 40.0, 'F': 17.0, 'G': 14.0},
 'Fuzzy_TOPSIS_Scale': {'A': 18.0, 'B': 8.0, 'C': 8.0, 'D': 8.0},
 'Fuzzy_TOPSIS_Ratings': {'A': 11.0, 'B': 14.0, 'C': 8.0, 'D': 11.0, 'E': 41.0, 'F': 18.0, 'G': 6.0, 'H': 6.0, 'I': 6.0}}


def _rng(seed: int, stream: str) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(seed), STREAMS[stream]]))


def _expand(counts: dict[str, int]) -> list[str]:
    return [name for name, n in counts.items() for _ in range(n)]


def _scaled(counts: dict[str, int], total: int) -> dict[str, int]:
    """The same proportions summing to total: each count is rounded down, then the largest remainders get the units left."""
    base = sum(counts.values())
    out = {name: n * total // base for name, n in counts.items()}
    by_remainder = sorted(counts, key=lambda name: -(counts[name] * total % base))
    for name in by_remainder[: total - sum(out.values())]:
        out[name] += 1
    return out


def _shuffled(rng: np.random.Generator, counts: dict[str, int]) -> list[str]:
    items = np.array(_expand(counts), dtype=object)
    rng.shuffle(items)
    return list(items)


def _criteria_of(entity: str) -> list[str]:
    return [row[1] for row in CRITERIA_ROWS if row[0] == entity]


def _is_cost(criterion: str) -> bool:
    return any(row[1] == criterion and row[2].startswith("cost") for row in CRITERIA_ROWS)


def _is_gated(criterion: str) -> bool:
    return any(row[1] == criterion and row[3].startswith("yes") for row in CRITERIA_ROWS)


def _scenario(year: int, industry: str) -> str:
    return f"SCN-{year}-{industry[:3].upper()}"


def _hidden_factors(rng: np.random.Generator, entity: str, size: str) -> dict[str, float]:
    return {name: float(rng.normal(0, 1.0)) + SIZE_ADJUSTMENTS[size].get(name, 0.0) for name in LATENT_FACTORS[entity]}


def _base_score(entity: str, industry: str, criterion: str, factors: dict[str, float]) -> float:
    contribution = sum(load[criterion] * factors[name] for name, load in LATENT_FACTORS[entity].items() if criterion in load)
    if _is_cost(criterion):
        contribution = -contribution
    return float(np.clip(INDUSTRY_BASE[industry][entity][criterion] + FACTOR_SCALE * contribution, SCORE_MIN, SCORE_MAX))


def _generate_entities(seed: int, entity: str, n: int) -> tuple[pd.DataFrame, dict[str, dict]]:
    rng = _rng(seed, "entities")
    if entity == "buyer":   # a separate position in the stream, so suppliers and buyers do not share draws
        rng = rng.spawn(1)[0]
    counts = ENTITY_COUNTS[entity]
    prefix = "SUP" if entity == "supplier" else "BUY"
    columns = {name: _shuffled(rng, _scaled(counts[name], n)) for name in ("industry", "country", "company_size", "strategic_segment", "risk_segment")}
    deactivated: dict[int, int] = {}
    if entity == "supplier":   # 3 of every 100 suppliers stop operating, in 2020, 2021 and 2022 in turn
        stopped = round(3 * n / DEFAULT_SUPPLIERS)
        for i, position in enumerate(rng.choice(n, size=stopped, replace=False)):
            deactivated[int(position)] = (2020, 2021, 2022)[i % 3]

    rows, hidden = [], {}
    for i in range(n):
        entity_id = f"{prefix}-{i + 1:05d}"
        size = columns["company_size"][i]
        age = AGE_BY_SIZE[size]
        creation_year = 2018 - max(1, int(rng.normal(age, age * 0.4)))
        rows.append({
            "entity_id": entity_id, "industry": columns["industry"][i], "country": columns["country"][i], "company_size": size,
            "strategic_segment": columns["strategic_segment"][i], "risk_segment": columns["risk_segment"][i],
            "creation_year": creation_year, "active_status": "Inactive" if i in deactivated else "Active",
            "deactivation_year": deactivated.get(i),
        })
        low, high = REVENUE_M_BY_SIZE[size]
        low_e, high_e = EMPLOYEES_BY_SIZE[size]
        hidden[entity_id] = {
            "factors": _hidden_factors(rng, entity, size),
            "employees": int(rng.integers(low_e, high_e + 1)),
            "revenue_m": float(rng.choice([low, high])),
        }
    return pd.DataFrame(rows), hidden


def _company_years(entities: pd.DataFrame) -> list[tuple[str, int]]:
    out = []
    for row in entities.itertuples(index=False):
        last = 2023 if pd.isna(row.deactivation_year) else int(row.deactivation_year)
        out.extend((row.entity_id, year) for year in range(2018, last + 1))
    return out


def _generate_events(seed: int, suppliers: pd.DataFrame, buyers: pd.DataFrame) -> pd.DataFrame:
    rng = _rng(seed, "events")
    rows = []
    for entity, frame, standard in (("supplier", suppliers, DEFAULT_SUPPLIERS), ("buyer", buyers, DEFAULT_BUYERS)):
        pool = _company_years(frame)
        counts = _scaled(EVENT_COUNTS[entity], round(sum(EVENT_COUNTS[entity].values()) * len(frame) / standard))
        for event_type, targets in EVENT_CRITERIA[entity].items():
            for _ in range(counts[event_type]):
                entity_id, year = pool[int(rng.integers(len(pool)))]
                criterion = targets[int(rng.integers(len(targets)))]
                low, high = SHOCK_RANGE[criterion]
                value = float(rng.uniform(low, high))
                if event_type in HARM_EVENTS:
                    value = -abs(value)
                elif event_type in BENEFIT_EVENTS:
                    value = abs(value)
                impact = round(value, 2)
                if impact == 0:
                    impact = -0.01 if event_type in HARM_EVENTS else 0.01
                rows.append({"entity_id": entity_id, "year": year, "event_type": event_type, "impact_magnitude": impact, "affected_criterion": criterion})
    frame = pd.DataFrame(rows)
    frame["_kind"] = frame.entity_id.str.startswith("BUY")
    frame = frame.sort_values(["_kind", "entity_id", "year", "event_type", "affected_criterion"], kind="stable")
    return frame.drop(columns="_kind").reset_index(drop=True)


def _generate_ratings(seed: int, entity: str, entities: pd.DataFrame, hidden: dict[str, dict], events: pd.DataFrame) -> pd.DataFrame:
    rng = _rng(seed, "raw")
    if entity == "buyer":
        rng = rng.spawn(1)[0]
    shifts: dict[tuple[str, int, str], float] = {}
    for ev in events.itertuples(index=False):
        # impact_magnitude is the effect on performance, so a positive impact lowers a cost criterion
        shift = -ev.impact_magnitude if _is_cost(ev.affected_criterion) else ev.impact_magnitude
        key = (ev.entity_id, int(ev.year), ev.affected_criterion)
        shifts[key] = shifts.get(key, 0.0) + shift

    criteria = sorted(_criteria_of(entity))
    rows = []
    for row in entities.itertuples(index=False):
        last = 2023 if pd.isna(row.deactivation_year) else int(row.deactivation_year)
        volatility = INDUSTRY_VOLATILITY[row.industry]
        for criterion in criteria:
            base = _base_score(entity, row.industry, criterion, hidden[row.entity_id]["factors"])
            params = TEMPORAL[criterion]
            state, previous = base, None
            for year in range(2018, last + 1):
                state = state * params["persistence"] + base * (1 - params["persistence"])
                state += float(rng.normal(0, params["drift_std"] * volatility * DRIFT_SCALE))
                state += shifts.get((row.entity_id, year, criterion), 0.0)
                state = float(np.clip(state, SCORE_MIN, SCORE_MAX))
                value = round(float(np.clip(state + rng.normal(0, 0.05), SCORE_MIN, SCORE_MAX)), 2)
                if previous is not None and abs(value - previous) > MAX_YEAR_CHANGE:
                    value = round(previous + np.sign(value - previous) * MAX_YEAR_CHANGE, 2)
                previous = value
                gate = None
                if _is_gated(criterion):
                    gate = "fail" if value < GATE_THRESHOLD else "pass"
                rows.append({"entity_id": row.entity_id, "year": year, "criterion": criterion, "scenario_id": _scenario(year, row.industry), "raw_value": value, "gate_status": gate})
    return pd.DataFrame(rows).sort_values(["entity_id", "year", "criterion"], kind="stable").reset_index(drop=True)


def _qualification(*ratings: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for frame in ratings:
        failed = frame.assign(fail=frame.gate_status == "fail").groupby(["entity_id", "year"], sort=True).fail.any()
        rows.extend({"entity_id": e, "year": int(y), "is_qualified": not bool(f)} for (e, y), f in failed.items())
    return pd.DataFrame(rows)


def _generate_experts(seed: int) -> pd.DataFrame:
    rng = _rng(seed, "experts")
    rows, number = [], 1
    for entity in ("supplier", "buyer"):
        for industry in EXPERT_INDUSTRIES:
            for role in EXPERT_ROLES[entity]:
                rows.append({
                    "expert_id": f"EXP-{number:05d}", "industry": industry, "organization_type": "Buyer" if entity == "supplier" else "Supplier",
                    "role": role, "entity_type": entity, "years_of_experience": int(rng.integers(4, 26)),
                })
                number += 1
    return pd.DataFrame(rows)


def saaty_value(ratio: float) -> float | int:
    """Nearest judgment on Saaty's scale, an integer from 1 to 9 or an exact reciprocal."""
    if ratio >= 1:
        return int(np.clip(round(ratio), 1, 9))
    return 1.0 / int(np.clip(round(1.0 / ratio), 1, 9))


def linguistic_value(value: float) -> str:
    if value >= 1:
        return SAATY_TERMS[int(round(value))]
    return f"Inverse of {SAATY_TERMS[int(round(1.0 / value))]}"


def tfn_from_judgment(value: float, delta: float) -> tuple[float, float, float]:
    """1 stays (1,1,1), 9 stays (9,9,9), 2-8 become (k-delta, k, k+delta) limited to 1-9; reciprocals are inverted."""
    k = int(round(value if value >= 1 else 1.0 / value))
    low, up = (k, k) if k in (1, 9) else (max(1, k - delta), min(9, k + delta))
    return (low, k, up) if value >= 1 else (1.0 / up, 1.0 / k, 1.0 / low)


def eigen_metrics(matrix: np.ndarray) -> tuple[np.ndarray, float, float, float]:
    """Principal eigenvector weights, lambda_max, CI and CR of a positive reciprocal 9x9 matrix."""
    values, vectors = np.linalg.eig(matrix)
    index = int(np.argmax(values.real))
    weights = np.abs(vectors[:, index].real)
    weights = weights / weights.sum()
    lambda_max = float(values[index].real)
    ci = max(0.0, (lambda_max - 9) / 8)
    return weights, lambda_max, ci, ci / RI_9


def rounded_weights(weights: np.ndarray) -> list[float]:
    """Round to 4 decimals so the values still sum to exactly 1, each within 0.0001 of the exact weight."""
    units = weights * 10000
    floors = np.floor(units).astype(int)
    for i in np.argsort(floors - units, kind="stable")[: 10000 - int(floors.sum())]:
        floors[i] += 1
    return [int(v) / 10000 for v in floors]


def _generate_ahp(seed: int, experts: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rng = _rng(seed, "ahp")
    pair_rows, weight_rows, consistency_rows = [], [], []
    for expert in experts.itertuples(index=False):
        order = AHP_ORDER[expert.entity_type]
        base = np.log([AHP_BASE_WEIGHTS[expert.entity_type][expert.industry][c] for c in order])
        expert_shift = rng.normal(0, 0.22, 9)
        year_shift = rng.normal(0, 0.12, 9)
        judgment_noise = float(rng.uniform(*JUDGMENT_NOISE_RANGE))
        for year in YEARS:
            year_shift = 0.6 * year_shift + rng.normal(0, 0.12, 9)
            log_weight = base + expert_shift + year_shift
            for _ in range(10000):
                matrix = np.ones((9, 9))
                cells = {}
                for i in range(9):
                    for j in range(i + 1, 9):
                        value = saaty_value(float(np.exp(log_weight[i] - log_weight[j] + rng.normal(0, judgment_noise))))
                        cells[(i, j)] = value
                        matrix[i, j], matrix[j, i] = value, 1.0 / value
                weights, lambda_max, ci, cr = eigen_metrics(matrix)
                if cr <= MAX_CR:
                    break
            else:
                raise RuntimeError(f"No matrix with CR <= {MAX_CR} for {expert.expert_id} in {year}")
            scenario = _scenario(year, expert.industry)
            for (i, j), value in cells.items():
                pair_rows.append({"expert_id": expert.expert_id, "scenario_id": scenario, "year": year, "criterion_i": order[i], "criterion_j": order[j], "comparison_value": value, "linguistic_value": linguistic_value(value)})
            for criterion, weight in zip(order, rounded_weights(weights)):
                weight_rows.append({"expert_id": expert.expert_id, "scenario_id": scenario, "year": year, "criterion": criterion, "ahp_weight": weight})
            consistency_rows.append({"expert_id": expert.expert_id, "scenario_id": scenario, "year": year, "lambda_max": round(lambda_max, 4), "CI": round(ci, 4), "RI": RI_9, "CR": round(cr, 4)})
    return pd.DataFrame(pair_rows), pd.DataFrame(weight_rows), pd.DataFrame(consistency_rows)


def _average_weights(weights: pd.DataFrame, experts: pd.DataFrame) -> pd.DataFrame:
    """One weight per scenario, entity type and criterion: the average of the experts' weights."""
    frame = weights.merge(experts[["expert_id", "entity_type"]], on="expert_id")
    average = (
        frame.groupby(["scenario_id", "year", "entity_type", "criterion"], sort=False)
        .agg(avg_ahp_weight=("ahp_weight", "mean"), expert_count=("expert_id", "nunique"))
        .reset_index()
    )
    # 5 experts with 4-decimal weights: the average has at most 5 decimals, so each scenario still sums to 1
    average["avg_ahp_weight"] = average["avg_ahp_weight"].round(5)
    return average


def _fuzzy_pairwise(pairwise: pd.DataFrame, config: pd.DataFrame) -> pd.DataFrame:
    delta = config.loc[config.parameter == "tfn_delta", "value"].iloc[0]
    tfns = [tfn_from_judgment(float(v), delta) for v in pairwise.comparison_value]
    frame = pairwise[["expert_id", "scenario_id", "year", "criterion_i", "criterion_j"]].copy()
    frame[["l", "m", "u"]] = np.array(tfns, dtype=float)
    return frame


def _generate_dematel(seed: int, experts: pd.DataFrame) -> pd.DataFrame:
    rng = _rng(seed, "dematel")
    scenario_shift: dict[tuple[str, str], np.ndarray] = {}
    rows = []
    for expert in experts.itertuples(index=False):
        order = AHP_ORDER[expert.entity_type]
        prior = np.array([[0.0 if a == b else float(DEMATEL_PRIORS[expert.entity_type][a][b]) for b in order] for a in order])
        expert_shift = rng.normal(0, 0.40, (9, 9))
        for year in YEARS:
            scenario = _scenario(year, expert.industry)
            shift = scenario_shift.setdefault((scenario, expert.entity_type), rng.normal(0, 0.20, (9, 9)))
            while True:
                z = np.clip(np.rint(prior + expert_shift + shift + rng.normal(0, 0.25, (9, 9))), 0, 4).astype(int)
                np.fill_diagonal(z, 0)
                if not np.array_equal(z, z.T):
                    break
            for i, a in enumerate(order):
                for j, b in enumerate(order):
                    rows.append({"expert_id": expert.expert_id, "scenario_id": scenario, "year": year, "criterion_i": a, "criterion_j": b, "influence_value": int(z[i, j]), "linguistic": INFLUENCE_TERMS[int(z[i, j])]})
    return pd.DataFrame(rows)


def rating_band(raw_value: float) -> int:
    """Index in FUZZY_TOPSIS_SCALE of the TFN centre nearest to raw_value on the scale's 1-9 axis."""
    return int(np.clip(np.rint((1 + (raw_value - 1) * 8 / 9 - 1) / 2), 0, 4))


def _generate_fuzzy_ratings(seed: int, experts: pd.DataFrame, ratings: dict[str, pd.DataFrame], qualification: pd.DataFrame) -> pd.DataFrame:
    rng = _rng(seed, "ratings")
    qualified = {(q.entity_id, int(q.year)) for q in qualification.itertuples(index=False) if q.is_qualified}
    bias: dict[tuple[str, str], float] = {}
    rows = []
    for entity, frame in ratings.items():
        panels = {i: list(g.expert_id)[:PANEL_SIZE] for i, g in experts[experts.entity_type == entity].groupby("industry", sort=False)}
        by_suffix = {i[:3].upper(): p for i, p in panels.items()}
        for row in frame.itertuples(index=False):
            if (row.entity_id, int(row.year)) not in qualified:
                continue
            axis = 1 + (row.raw_value - 1) * 8 / 9
            band = rating_band(row.raw_value)
            for expert_id in by_suffix[row.scenario_id[-3:]]:
                b = bias.setdefault((expert_id, row.criterion), float(rng.normal(0, 0.15)))
                level = int(np.clip(np.rint((axis + b + rng.normal(0, 0.35) - 1) / 2), max(0, band - 1), min(4, band + 1)))
                name, l, m, u = FUZZY_TOPSIS_SCALE[level]
                rows.append({"expert_id": expert_id, "scenario_id": row.scenario_id, "year": int(row.year), "entity_id": row.entity_id, "criterion": row.criterion, "linguistic_rating": name, "l": l, "m": m, "u": u})
    return pd.DataFrame(rows).sort_values(["expert_id", "year", "entity_id", "criterion"], kind="stable").reset_index(drop=True)


def _share(raw_value: float) -> float:
    return (raw_value - 1) / 9.0


def _supplier_business_vars(rng: np.random.Generator, suppliers: pd.DataFrame, ratings: pd.DataFrame, hidden: dict[str, dict]) -> pd.DataFrame:
    meta = suppliers.set_index("entity_id")
    wide = ratings.pivot(index=["entity_id", "year"], columns="criterion", values="raw_value")
    rows = []
    for (entity_id, year), r in wide.iterrows():
        industry = meta.at[entity_id, "industry"]
        sq, sd, sf = _share(r["Quality Performance"]), _share(r["Delivery Performance"]), _share(r["Flexibility"])
        sfin, stc, scomp = _share(r["Financial Stability"]), _share(r["Technical Capability / Process Capability"]), _share(r["Compliance and Sustainability"])
        defect = float(np.clip(0.002 + 0.07 * (1 - sq) ** 2 * np.exp(rng.normal(0, 0.1)), 0.0005, 0.12))
        lead = LEAD_TIME_DAYS[industry] * (1 + 0.5 * (1 - sd)) * np.exp(rng.normal(0, 0.04))
        capacity = hidden[entity_id]["employees"] * CAPACITY_UNITS[industry] / 100 * 1.03 ** max(0, year - 2018) * np.exp(rng.normal(0, 0.03))
        quality = r["Quality Performance"]
        rows.append({
            "entity_id": entity_id, "year": int(year),
            "defect_rate": round(defect, 4),
            "on_time_delivery_rate": round(float(np.clip(0.55 + 0.44 * sd ** 0.9 + rng.normal(0, 0.01), 0.5, 0.995)), 4),
            "average_lead_time_days": round(float(lead), 1),
            "lead_time_variability_days": round(float(lead * (0.05 + 0.35 * (1 - sd)) * np.exp(rng.normal(0, 0.1))), 1),
            "production_capacity_units": int(capacity),
            "MOQ_units": int(max(1, capacity / 12 * (0.003 + 0.03 * (1 - sf)))),
            "capacity_utilization": round(float(np.clip(0.92 - 0.42 * sf + rng.normal(0, 0.02), 0.4, 0.98)), 3),
            "unit_cost_index": round(float(100 * (0.8 + 0.4 * (r["Cost / Price Competitiveness"] - 1) / 9) * np.exp(rng.normal(0, 0.01))), 1),
            "cost_variability": round(float(np.clip(0.01 + 0.06 * (1 - sfin) + 0.02 * (1 - stc), 0.005, 0.15)), 4),
            "financial_risk_score": round(float(np.clip(5 + 85 * (1 - sfin) + rng.normal(0, 2), 0, 100)), 1),
            "flexibility_score": round(float(np.clip(100 * (0.2 + 0.75 * sf) + rng.normal(0, 1.5), 0, 100)), 1),
            "ERP_integration_level": int(np.clip(round(r["Systems Integration"] / 2.5 + rng.normal(0, 0.15)), 0, 4)),
            "technical_capability_cpk": round(float(np.clip(0.6 + 1.2 * stc + rng.normal(0, 0.04), 0.5, 2.2)), 2),
            "ESG_compliance": round(float(np.clip(100 * (0.1 + 0.88 * scomp) + rng.normal(0, 1.5), 0, 100)), 1),
            "HSE_compliance": round(float(np.clip(100 * (0.55 * scomp + 0.25 * sq + 0.2 * stc) + 12, 0, 100)), 1),
            "quality_certification_status": "Not certified / lapsed" if quality < 4 else "In progress" if quality < 5.5 else "ISO 9001" if quality < 7.5 else "ISO 9001 + industry standard",
        })
    return pd.DataFrame(rows)


def _buyer_business_vars(rng: np.random.Generator, buyers: pd.DataFrame, ratings: pd.DataFrame, hidden: dict[str, dict]) -> pd.DataFrame:
    meta = buyers.set_index("entity_id")
    wide = ratings.pivot(index=["entity_id", "year"], columns="criterion", values="raw_value")
    rows = []
    for (entity_id, year), r in wide.iterrows():
        industry, size = meta.at[entity_id, "industry"], meta.at[entity_id, "company_size"]
        sdem, sfin, spay = _share(r["Demand Stability & Predictability"]), _share(r["Financial Stability & Creditworthiness"]), _share(r["Payment Performance"])
        svol, sresp = _share(r["Order Volume & Growth Potential"]), _share(r["Responsiveness & Collaboration"])
        growth = -0.04 + 0.22 * svol + (-0.03 if year == 2020 else 0.0) + rng.normal(0, 0.02)
        revenue = hidden[entity_id]["revenue_m"] * ((1 + growth) if year > 2018 else 1)
        delay = float(max(0, 2 + 35 * (1 - spay) ** 1.6 + rng.normal(0, 1.0)))
        compliance = r["Compliance & Regulatory Standards"]
        rows.append({
            "entity_id": entity_id, "year": int(year),
            "annual_order_volume_usd": int(revenue * 1e6 * (0.03 + 0.10 * svol)),
            "order_frequency_per_year": int(ORDER_FREQUENCY_BY_SIZE[size] * (0.6 + 0.8 * sdem)),
            "forecast_accuracy": round(float(np.clip(0.50 + 0.45 * sdem + rng.normal(0, 0.015), 0.4, 0.98)), 3),
            "average_payment_days": round(PAYMENT_TERM_DAYS[industry] + delay, 1),
            "payment_delay_days": round(delay, 1),
            "credit_limit_usd": int(revenue * 1e6 * (0.02 + 0.06 * sfin)),
            "overdue_ratio": round(float(np.clip(0.005 + 0.22 * (1 - spay) ** 1.5, 0, 0.5)), 4),
            "revenue_usd_m": round(float(revenue), 2),
            "revenue_growth": round(float(growth), 4),
            "financial_risk_score": round(float(np.clip(5 + 85 * (1 - sfin), 0, 100)), 1),
            "communication_response_time_hours": round(float(2 + 70 * (1 - sresp) ** 1.6), 1),
            "ERP_integration_level": int(np.clip(round(r["Technical Sophistication (Systems)"] / 2.5), 0, 4)),
            "compliance_status": "Non-compliant" if compliance < 4 else "Minor findings" if compliance < 6.5 else "Compliant",
            "reputation_score": round(float(np.clip(100 * _share(r["Market Reputation & Brand Impact"]), 0, 100)), 1),
        })
    return pd.DataFrame(rows)


def _generate_relationships(rng: np.random.Generator, suppliers: pd.DataFrame, buyers: pd.DataFrame, s_ratings: pd.DataFrame, b_ratings: pd.DataFrame, hidden: dict[str, dict]) -> pd.DataFrame:
    # A buyer cannot have more relationships than there are suppliers
    bounds = [tuple(min(v, len(suppliers)) for v in RELATIONSHIPS_PER_BUYER[s]) for s in buyers.company_size]
    total = round(sum(RELATIONSHIP_COUNTS["relationship_quality"].values()) * len(buyers) / DEFAULT_BUYERS)
    total = int(np.clip(total, sum(low for low, _ in bounds), sum(high for _, high in bounds)))
    scaled = {name: _scaled(counts, total) for name, counts in RELATIONSHIP_COUNTS.items()}
    per_buyer = [int(rng.integers(low, high + 1)) for low, high in bounds]
    while sum(per_buyer) != total:
        step = 1 if sum(per_buyer) < total else -1
        i = int(rng.integers(len(per_buyer)))
        low, high = bounds[i]
        if low <= per_buyer[i] + step <= high:
            per_buyer[i] += step

    supplier_ids = suppliers.entity_id.to_numpy()
    supplier_meta = suppliers.set_index("entity_id")
    last_year = {r.entity_id: (2023 if pd.isna(r.deactivation_year) else int(r.deactivation_year)) for r in suppliers.itertuples(index=False)}
    pairs = []
    for buyer, n in zip(buyers.itertuples(index=False), per_buyer):
        weights = np.where(suppliers.industry == buyer.industry, 4.0, 1.0)
        weights = weights * np.where(suppliers.company_size.isin(SIZE_COMPATIBILITY[buyer.company_size]), 1.5, 1.0)
        weights = weights * np.where(suppliers.active_status == "Active", 1.0, 0.5)
        chosen = rng.choice(len(supplier_ids), size=n, replace=False, p=weights / weights.sum())
        pairs.extend((buyer.entity_id, str(supplier_ids[c])) for c in chosen)

    def strength(entity_id: str) -> float:
        return float(np.mean(list(hidden[entity_id]["factors"].values())))

    scores = np.array([strength(b) + strength(s) + rng.normal(0, 0.6) for b, s in pairs])
    is_inactive = np.array([supplier_meta.at[s, "active_status"] == "Inactive" for _, s in pairs])
    quality = np.empty(total, dtype=object)
    counts = scaled["relationship_quality"]
    # Every relationship with an inactive supplier has ended, so if they outnumber the ended ones, the largest other class gives up the difference
    for _ in range(int(is_inactive.sum()) - counts["Failed"] - counts["Terminated"]):
        counts[max(("Weak", "Acceptable", "Excellent"), key=lambda name: counts[name])] -= 1
        counts["Terminated"] += 1
    forced = np.where(is_inactive)[0]
    quality[forced[: counts["Terminated"]]] = "Terminated"
    quality[forced[counts["Terminated"]:]] = "Failed"
    free = [int(i) for i in np.argsort(-scores, kind="stable") if not is_inactive[i]]
    left = {"Excellent": counts["Excellent"], "Acceptable": counts["Acceptable"], "Weak": counts["Weak"]}
    left["Failed"] = counts["Failed"] - int((quality[forced] == "Failed").sum())
    left["Terminated"] = counts["Terminated"] - int((quality[forced] == "Terminated").sum())
    position = 0
    for name in ("Excellent", "Acceptable", "Weak", "Terminated", "Failed"):   # the weakest scores end up Failed
        for i in free[position: position + left[name]]:
            quality[i] = name
        position += left[name]

    start_years = _shuffled(rng, scaled["start_year"])
    start_years = [int(y) for y in start_years]
    for i, (_, s) in enumerate(pairs):
        if start_years[i] > last_year[s]:   # a relationship cannot start after its supplier stopped operating
            for j in rng.permutation(total):
                j = int(j)
                if start_years[j] <= last_year[s] and start_years[i] <= last_year[pairs[j][1]]:
                    start_years[i], start_years[j] = start_years[j], start_years[i]
                    break
            else:   # no other relationship can swap years with it
                start_years[i] = last_year[s]

    contract_types, frequencies, terms = (_shuffled(rng, scaled[k]) for k in ("contract_type", "order_frequency", "payment_terms"))
    s_raw = {(r.entity_id, int(r.year), r.criterion): r.raw_value for r in s_ratings[s_ratings.criterion.isin(["Delivery Performance", "Quality Performance"])].itertuples(index=False)}
    b_raw = {(r.entity_id, int(r.year)): r.raw_value for r in b_ratings[b_ratings.criterion == "Payment Performance"].itertuples(index=False)}
    buyer_size = buyers.set_index("entity_id").company_size

    rows = []
    for i, (buyer_id, supplier_id) in enumerate(pairs):
        level = quality[i]
        year = start_years[i]
        terminated = STATUS_BY_QUALITY[level] == "Terminated"
        limit = pd.Timestamp(year=last_year[supplier_id], month=12, day=31)
        year_start = pd.Timestamp(year=year, month=1, day=1)
        room = min(364, (limit - year_start).days - 121) if terminated else 364
        start = year_start + pd.Timedelta(days=int(rng.integers(0, room + 1)))
        end = None
        if terminated:
            end = (start + pd.Timedelta(days=int(rng.integers(121, (limit - start).days + 1)))).strftime("%Y-%m-%d")
        base_value = CONTRACT_VALUE_BY_SIZE[buyer_size[buyer_id]]
        agreed = LEAD_TIME_CHOICES[int(rng.integers(len(LEAD_TIME_CHOICES)))]
        capability = hidden[supplier_id]["factors"]["operational_capability"]
        offset = int(np.clip(rng.normal(0, 5) - capability * 3, -20, 15))
        actual = max(1, agreed + offset)
        delivery_raw, quality_raw = s_raw[(supplier_id, year, "Delivery Performance")], s_raw[(supplier_id, year, "Quality Performance")]
        term_days = int(terms[i].split()[1])
        low, high = COLLABORATION_BANDS[level]
        collaboration = float(rng.uniform(low, high))
        rows.append({
            "relationship_id": f"REL-{i + 1:06d}", "buyer_id": buyer_id, "supplier_id": supplier_id,
            "start_date": start.strftime("%Y-%m-%d"), "end_date": end,
            "relationship_quality": level, "relationship_status": STATUS_BY_QUALITY[level],
            "contract_type": contract_types[i],
            "annual_contract_value": int(np.clip(round(rng.normal(base_value, base_value * 0.2)), base_value * 0.5, base_value * 1.6)),
            "order_frequency": frequencies[i], "agreed_lead_time": agreed, "actual_lead_time": actual,
            "delivery_performance": round(float(np.clip(0.5 * delivery_raw + 5 * (1.4 - actual / agreed) + rng.normal(0, 0.5), 1, 10)), 1),
            "quality_performance": round(float(np.clip(quality_raw + rng.normal(0, 1.5), 1, 10)), 1),
            "payment_terms": terms[i],
            "actual_payment_days": max(1, term_days + int(np.clip(rng.normal(0, 8) + (6 - b_raw[(buyer_id, year)]) * 2, -29, 39))),
            "dispute_count": int(min(2 if level == "Excellent" else 10, rng.poisson(DISPUTE_RATE[level]))),
            "order_change_frequency": int(min(29, rng.poisson(8))),
            "collaboration_score": round(collaboration, 1),
            "relationship_risk": "",
            "relationship_satisfaction": round(float(np.clip(collaboration + rng.normal(0, 0.8), 1, 10)), 1),
        })
    frame = pd.DataFrame(rows)

    risk = frame.relationship_quality.map({"Excellent": "Low", "Weak": "Medium", "Failed": "High"})
    acceptable = frame[frame.relationship_quality == "Acceptable"].sort_values("relationship_satisfaction", ascending=False, kind="stable").index
    low_risk = round(ACCEPTABLE_LOW_RISK * len(acceptable) / RELATIONSHIP_COUNTS["relationship_quality"]["Acceptable"])
    risk.loc[acceptable[:low_risk]] = "Low"
    risk.loc[acceptable[low_risk:]] = "Medium"
    terminated = frame[frame.relationship_quality == "Terminated"].index
    risk.loc[terminated] = _shuffled(rng, _scaled(TERMINATED_RISK_COUNTS, len(terminated)))
    frame["relationship_risk"] = risk.to_numpy()
    return frame


def generate_sheets(
    seed: int = 42,
    tfn_delta: float = DEFAULT_TFN_DELTA,
    n_suppliers: int = DEFAULT_SUPPLIERS,
    n_buyers: int = DEFAULT_BUYERS,
) -> dict[str, pd.DataFrame]:
    """Generate every sheet of the workbook as a DataFrame, for the given number of suppliers and buyers."""
    for name, n, limit in (("n_suppliers", n_suppliers, MAX_SUPPLIERS), ("n_buyers", n_buyers, MAX_BUYERS)):
        if isinstance(n, bool) or not isinstance(n, (int, np.integer)) or not MIN_ENTITIES <= n <= limit:
            raise ValueError(f"{name} must be a whole number from {MIN_ENTITIES} to {limit} (got {n!r}).")
    n_suppliers, n_buyers = int(n_suppliers), int(n_buyers)
    config_rows = [
        {"parameter": "tfn_delta", "value": tfn_delta, "description": "Spread of the TFNs in AHP_Pairwise_Fuzzy for judgments 2-8: k -> (k - tfn_delta, k, k + tfn_delta), limited to 1-9. 1 stays (1,1,1) and 9 stays (9,9,9), as in Methods.tex. Change it for sensitivity analysis."},
        {"parameter": "seed", "value": int(seed), "description": "Random seed this workbook was generated from. The same seed gives an identical file."},
    ]
    if (n_suppliers, n_buyers) != (DEFAULT_SUPPLIERS, DEFAULT_BUYERS):   # the standard workbook keeps its two rows
        config_rows += [
            {"parameter": "n_suppliers", "value": n_suppliers, "description": f"Number of suppliers generated (standard: {DEFAULT_SUPPLIERS}). The same seed and company numbers give an identical file."},
            {"parameter": "n_buyers", "value": n_buyers, "description": f"Number of buyers generated (standard: {DEFAULT_BUYERS}). Label, event and relationship counts keep the standard proportions."},
        ]
    config = pd.DataFrame(config_rows)
    suppliers, supplier_hidden = _generate_entities(seed, "supplier", n_suppliers)
    buyers, buyer_hidden = _generate_entities(seed, "buyer", n_buyers)
    hidden = {**supplier_hidden, **buyer_hidden}
    events = _generate_events(seed, suppliers, buyers)
    supplier_ratings = _generate_ratings(seed, "supplier", suppliers, hidden, events)
    buyer_ratings = _generate_ratings(seed, "buyer", buyers, hidden, events)
    qualification = _qualification(supplier_ratings, buyer_ratings)
    experts = _generate_experts(seed)
    pairwise, weights, consistency = _generate_ahp(seed, experts)
    business_rng = _rng(seed, "business")
    return {
        "Criteria": pd.DataFrame(CRITERIA_ROWS, columns=["entity_type", "criterion", "direction", "qualification_gate"]),
        "Suppliers": suppliers,
        "Buyers": buyers,
        "Supplier_Ratings": supplier_ratings,
        "Buyer_Ratings": buyer_ratings,
        "Qualification": qualification,
        "Events_Log": events,
        "Experts": experts,
        "AHP_Pairwise": pairwise,
        "AHP_Pairwise_Fuzzy": _fuzzy_pairwise(pairwise, config),
        "AHP_Weights": weights,
        "AHP_Weights_Avg": _average_weights(weights, experts),
        "AHP_Consistency": consistency,
        "Supplier_Business_Vars": _supplier_business_vars(business_rng, suppliers, supplier_ratings, hidden),
        "Buyer_Business_Vars": _buyer_business_vars(business_rng, buyers, buyer_ratings, hidden),
        "Relationships": _generate_relationships(_rng(seed, "relationships"), suppliers, buyers, supplier_ratings, buyer_ratings, hidden),
        "Config": config,
        "DEMATEL_Direct": _generate_dematel(seed, experts),
        "Fuzzy_TOPSIS_Scale": pd.DataFrame(FUZZY_TOPSIS_SCALE, columns=["linguistic_rating", "l", "m", "u"]),
        "Fuzzy_TOPSIS_Ratings": _generate_fuzzy_ratings(seed, experts, {"supplier": supplier_ratings, "buyer": buyer_ratings}, qualification),
    }


def _plain(value):
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value


def _tfn_formulas(row: int) -> tuple[str, str, str]:
    x = f"AHP_Pairwise!$F{row}"
    delta = "Config!$B$2"
    k = f"IF({x}>=1,{x},ROUND(1/{x},0))"
    low = f"IF(OR({k}=1,{k}=9),{k},MAX(1,{k}-{delta}))"
    up = f"IF(OR({k}=1,{k}=9),{k},MIN(9,{k}+{delta}))"
    return f"=IF({x}>=1,{low},1/{up})", f"=IF({x}>=1,{x},1/ROUND(1/{x},0))", f"=IF({x}>=1,{up},1/{low})"


def write_workbook(sheets: dict[str, pd.DataFrame], path: str | Path) -> Path:
    """Write the sheets to an .xlsx file whose bytes depend only on their contents."""
    from datetime import datetime

    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font, PatternFill

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFFFF")
    header_fill = PatternFill("solid", fgColor="FF1F3864")
    body_font = Font(name="Arial", size=10)

    wb = Workbook(write_only=True)
    wb.properties.creator = "MCDM data generator"
    wb.properties.created = datetime(2000, 1, 1)
    for name in SHEET_ORDER:
        frame = sheets[name]
        ws = wb.create_sheet(name)
        for letter, width in COLUMN_WIDTHS[name].items():
            ws.column_dimensions[letter].width = width
        ws.freeze_panes = "A2"
        from openpyxl.utils import get_column_letter

        ws.auto_filter.ref = f"A1:{get_column_letter(frame.shape[1])}{len(frame) + 1}"
        header = []
        for column in frame.columns:
            cell = WriteOnlyCell(ws, value=column)
            cell.font, cell.fill = header_font, header_fill
            header.append(cell)
        ws.append(header)
        is_fuzzy = name == "AHP_Pairwise_Fuzzy"
        for number, values in enumerate(frame.itertuples(index=False, name=None), start=2):
            row = []
            for position, value in enumerate(values):
                if is_fuzzy and position >= 5:
                    cell = WriteOnlyCell(ws, value=_tfn_formulas(number)[position - 5])
                    cell.number_format = "0.0000"
                else:
                    cell = WriteOnlyCell(ws, value=_plain(value))
                cell.font = body_font
                row.append(cell)
            ws.append(row)
    wb.save(path)
    _store_formula_values_and_fix_metadata(path, sheets["AHP_Pairwise_Fuzzy"])
    return path


def _store_formula_values_and_fix_metadata(path: Path, fuzzy: pd.DataFrame) -> None:
    """Add the computed values next to the formulas, so readers such as pandas see them, and remove the timestamps."""
    values = fuzzy[["l", "m", "u"]].to_numpy()
    columns = {"F": 0, "G": 1, "H": 2}
    fuzzy_part = f"xl/worksheets/sheet{SHEET_ORDER.index('AHP_Pairwise_Fuzzy') + 1}.xml"
    temporary = path.with_suffix(".tmp")
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as target:
        for item in sorted(source.namelist()):
            data = source.read(item)
            if item == fuzzy_part:
                text = data.decode("utf-8")
                text, done = re.subn(
                    r'(<c r="([FGH])(\d+)"[^>]*><f>[^<]*</f>)<v ?/?>(?:</v>)?</c>',
                    lambda m: f"{m.group(1)}<v>{float(values[int(m.group(3)) - 2][columns[m.group(2)]])!r}</v></c>",
                    text,
                )
                if done != values.size:
                    raise RuntimeError(f"Stored {done} formula values, expected {values.size}")
                data = text.encode("utf-8")
            elif item == "docProps/core.xml":
                data = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>2000-01-01T00:00:00Z", data)
            info = zipfile.ZipInfo(item, date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(info, data)
    temporary.replace(path)


def workbook_filename(seed: int, n_suppliers: int = DEFAULT_SUPPLIERS, n_buyers: int = DEFAULT_BUYERS) -> str:
    """File name for a workbook; other company numbers get their own name, so they never replace the standard file."""
    if (n_suppliers, n_buyers) == (DEFAULT_SUPPLIERS, DEFAULT_BUYERS):
        return f"syn_data_seed{seed}.xlsx"
    return f"syn_data_seed{seed}_{n_suppliers}sup_{n_buyers}buy.xlsx"


def generate_workbook(
    path: str | Path,
    seed: int = 42,
    tfn_delta: float = DEFAULT_TFN_DELTA,
    n_suppliers: int = DEFAULT_SUPPLIERS,
    n_buyers: int = DEFAULT_BUYERS,
) -> Path:
    """Generate the full workbook for a seed and write it to path."""
    return write_workbook(generate_sheets(seed, tfn_delta, n_suppliers, n_buyers), path)


def expert_weight_scenarios(seed: int, entity_type: str) -> list[dict]:
    """Per scenario, each expert's AHP weight next to the average, highest average first. Same values as the workbook."""
    experts = _generate_experts(seed)
    _, weights, _ = _generate_ahp(seed, experts)
    average = _average_weights(weights, experts)
    average = average[average.entity_type == entity_type]
    scenarios = []
    for industry in EXPERT_INDUSTRIES:
        panel = experts[(experts.industry == industry) & (experts.entity_type == entity_type)]
        for year in YEARS:
            scenario_id = _scenario(year, industry)
            given = weights[(weights.scenario_id == scenario_id) & weights.expert_id.isin(panel.expert_id)]
            by_criterion = given.pivot(index="criterion", columns="expert_id", values="ahp_weight")
            rows = average[average.scenario_id == scenario_id].sort_values("avg_ahp_weight", ascending=False, kind="stable")
            scenarios.append({
                "scenario_id": scenario_id,
                "year": year,
                "industry": industry,
                "experts": panel[["expert_id", "role"]].to_dict("records"),
                "rows": [
                    {
                        "criterion": row.criterion,
                        "expert_weights": by_criterion.loc[row.criterion].to_dict(),
                        "avg_ahp_weight": float(row.avg_ahp_weight),
                        "expert_count": int(row.expert_count),
                    }
                    for row in rows.itertuples(index=False)
                ],
            })
    return scenarios


def generate_decision_matrix(entity_type: str, n: int, seed: int | None = None) -> pd.DataFrame:
    """One year of raw values for n companies, drawn from the same model as the workbook."""
    rng = np.random.default_rng(np.random.SeedSequence([STREAMS["matrix"]] if seed is None else [int(seed), STREAMS["matrix"]]))
    if seed is None:
        rng = np.random.default_rng()
    prefix = "SUP" if entity_type == "supplier" else "BUY"
    counts = ENTITY_COUNTS[entity_type]
    industries, sizes = list(counts["industry"]), list(counts["company_size"])
    industry_p = np.array(list(counts["industry"].values()), dtype=float)
    size_p = np.array(list(counts["company_size"].values()), dtype=float)
    criteria = _criteria_of(entity_type)
    rows = []
    for i in range(1, n + 1):
        industry = industries[int(rng.choice(len(industries), p=industry_p / industry_p.sum()))]
        size = sizes[int(rng.choice(len(sizes), p=size_p / size_p.sum()))]
        factors = _hidden_factors(rng, entity_type, size)
        row: dict[str, float | str] = {"ID": f"{prefix}-{i:05d}"}
        for criterion in criteria:
            base = _base_score(entity_type, industry, criterion, factors)
            drift = TEMPORAL[criterion]["drift_std"] * INDUSTRY_VOLATILITY[industry] * DRIFT_SCALE
            row[criterion] = round(float(np.clip(base + rng.normal(0, drift), SCORE_MIN, SCORE_MAX)), 2)
        rows.append(row)
    return pd.DataFrame(rows, columns=["ID", *criteria])
