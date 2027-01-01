"""Seeded synthetic data generator for the MCDM platform.

Only the inputs are drawn at random: entities, raw values, events, AHP judgments, DEMATEL influences
and expert noise. Every other column is computed from those inputs. The same seed gives a byte-identical
workbook. Each part of the data has its own random stream, so changing one part leaves the others as they are.

Every company has its own expert, who judges the companies on the other side of the market: a buyer's
expert weighs the supplier criteria and rates the suppliers, a supplier's expert does the same for the buyers. They
give the AHP and DEMATEL judgments and the Fuzzy TOPSIS ratings. A company only deals with its own industry.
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
# How far a company's priorities differ from its industry's (standard deviation of the log weights), shared by its panel
COMPANY_SHIFT = 0.50
PANEL_SIZE = 1
DEFAULT_TFN_DELTA = 1
DEFAULT_CONSENT_PROBABILITY = 0.85
SUPPLIER_CAPACITY_RANGE = (1, 4)
BUYER_CAPACITY_RANGE = (2, 5)
# The label and event counts below are written for this many companies and scaled for any other number
BASE_SUPPLIERS, BASE_BUYERS = 100, 25
# The standard market: every company in one industry, so that all of them can deal with each other
DEFAULT_SUPPLIERS, DEFAULT_BUYERS, DEFAULT_INDUSTRY = 15, 5, "Automotive"
ALL_INDUSTRIES = "All industries"   # spreads the companies over the 7 industries instead
MIN_ENTITIES = 5
MAX_SUPPLIERS, MAX_BUYERS = 500, 200
EXCEL_MAX_ROWS = 1_048_575   # below the header row

SHEET_ORDER = [
    "Criteria", "Suppliers", "Buyers", "Supplier_Ratings", "Buyer_Ratings", "Qualification", "Events_Log", "Experts",
    "AHP_Pairwise", "AHP_Pairwise_Fuzzy", "AHP_Weights", "AHP_Weights_Avg", "AHP_Consistency", "Config",
    "DEMATEL_Direct", "Fuzzy_TOPSIS_Scale", "Fuzzy_TOPSIS_Ratings", "Matching_Acceptable_Pairs",
]
FUZZY_TOPSIS_SCALE = [("Very Low", 1, 1, 3), ("Low", 1, 3, 5), ("Average", 3, 5, 7), ("High", 5, 7, 9), ("Very High", 7, 9, 9)]
SAATY_TERMS = {
    1: "Equal", 2: "Intermediate (2)", 3: "Moderate", 4: "Intermediate (4)", 5: "Strong",
    6: "Intermediate (6)", 7: "Very strong", 8: "Intermediate (8)", 9: "Extreme",
}
INFLUENCE_TERMS = {0: "No influence", 1: "Low", 2: "Medium", 3: "High", 4: "Very high"}
HARM_EVENTS = ("financial_downturn", "quality_incident", "regulatory_penalty", "supply_disruption")
BENEFIT_EVENTS = ("capacity_expansion", "market_expansion", "new_certification", "technology_upgrade")
STREAMS = {"entities": 1, "events": 2, "raw": 3, "ahp": 5, "dematel": 6, "ratings": 7, "matrix": 10, "matching": 11}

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
              'company_size': {'Enterprise': 15, 'Large': 33, 'Medium': 31, 'Small': 21}},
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
           'company_size': {'Enterprise': 4, 'Large': 7, 'Medium': 5, 'Small': 9}}}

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
 'Suppliers': {'A': 11.0, 'B': 26.0, 'C': 14.0, 'D': 14.0, 'E': 15.0, 'F': 19.0, 'G': 10.0},
 'Buyers': {'A': 11.0, 'B': 26.0, 'C': 13.0, 'D': 14.0, 'E': 15.0, 'F': 19.0, 'G': 10.0},
 'Supplier_Ratings': {'A': 11.0, 'B': 10.0, 'C': 43.0, 'D': 14.0, 'E': 15.0, 'F': 13.0},
 'Buyer_Ratings': {'A': 11.0, 'B': 10.0, 'C': 40.0, 'D': 14.0, 'E': 11.0, 'F': 13.0},
 'Qualification': {'A': 11.0, 'B': 10.0, 'C': 14.0},
 'Events_Log': {'A': 11.0, 'B': 10.0, 'C': 20.0, 'D': 25.5, 'E': 43.0},
 'Experts': {'A': 17.0, 'B': 13.0, 'C': 26.0, 'D': 19.0, 'E': 21.0, 'F': 13.0},
 'AHP_Pairwise': {'A': 11.0, 'B': 14.0, 'C': 10.0, 'D': 31.0, 'E': 43.0, 'F': 25.7, 'G': 32.0},
 'AHP_Pairwise_Fuzzy': {'A': 11.0, 'B': 14.0, 'C': 10.0, 'D': 31.0, 'E': 43.0, 'F': 10.0, 'G': 20.0, 'H': 10.0},
 'AHP_Weights': {'A': 11.0, 'B': 14.0, 'C': 10.0, 'D': 43.0, 'E': 12.0},
 'AHP_Weights_Avg': {'A': 13.0, 'B': 14.0, 'C': 10.0, 'D': 14.0, 'E': 43.0, 'F': 18.0, 'G': 15.0},
 'AHP_Consistency': {'A': 11.0, 'B': 14.0, 'C': 10.0, 'D': 12.0, 'E': 10.0},
 'Config': {'A': 14.0, 'B': 8.0, 'C': 92.0},
 'DEMATEL_Direct': {'A': 11.0, 'B': 14.0, 'C': 10.0, 'D': 40.0, 'E': 40.0, 'F': 17.0, 'G': 14.0},
 'Fuzzy_TOPSIS_Scale': {'A': 18.0, 'B': 8.0, 'C': 8.0, 'D': 8.0},
 'Fuzzy_TOPSIS_Ratings': {'A': 11.0, 'B': 14.0, 'C': 8.0, 'D': 11.0, 'E': 41.0, 'F': 18.0, 'G': 6.0, 'H': 6.0, 'I': 6.0},
 'Matching_Acceptable_Pairs': {'A': 11.0, 'B': 11.0, 'C': 15.0, 'D': 16.0, 'E': 13.0}}


def _rng(seed: int, stream: str) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(seed), STREAMS[stream]]))


def _company_rng(seed: int, stream: str, company_id: str) -> np.random.Generator:
    """Each company's panel has its own stream, so its judgments do not change when other companies are added."""
    side = 1 if company_id.startswith("SUP") else 2
    return np.random.default_rng(np.random.SeedSequence([int(seed), STREAMS[stream], side, int(company_id[4:])]))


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


def _generate_entities(seed: int, entity: str, n: int, industry: str = ALL_INDUSTRIES) -> tuple[pd.DataFrame, dict[str, dict]]:
    rng = _rng(seed, "entities")
    if entity == "buyer":   # a separate position in the stream, so suppliers and buyers do not share draws
        rng = rng.spawn(1)[0]
    counts = ENTITY_COUNTS[entity] if industry == ALL_INDUSTRIES else {**ENTITY_COUNTS[entity], "industry": {industry: 1}}
    prefix = "SUP" if entity == "supplier" else "BUY"
    columns = {name: _shuffled(rng, _scaled(counts[name], n)) for name in ("industry", "country", "company_size")}
    deactivated: dict[int, int] = {}
    if entity == "supplier":   # 3 of every 100 suppliers stop operating, in 2020, 2021 and 2022 in turn
        stopped = round(3 * n / BASE_SUPPLIERS)
        for i, position in enumerate(rng.choice(n, size=stopped, replace=False)):
            deactivated[int(position)] = (2020, 2021, 2022)[i % 3]

    rows, hidden = [], {}
    for i in range(n):
        entity_id = f"{prefix}-{i + 1:05d}"
        size = columns["company_size"][i]
        rows.append({
            "entity_id": entity_id, "industry": columns["industry"][i], "country": columns["country"][i], "company_size": size,
            "active_status": "Inactive" if i in deactivated else "Active",
            "deactivation_year": deactivated.get(i),
        })
        hidden[entity_id] = {"factors": _hidden_factors(rng, entity, size)}
    return pd.DataFrame(rows), hidden



def _generate_matching_inputs(
    seed: int,
    suppliers: pd.DataFrame,
    buyers: pd.DataFrame,
    consent_probability: float = DEFAULT_CONSENT_PROBABILITY,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate registered capacities and the standing same-industry consent pair table from the matching stream.

    The consent table is drawn first (buyers outer, suppliers inner, entity_id order) so the G1 consent
    draws stay identical to the earlier prototype; capacities use a spawned child of the same stream.
    """
    if not 0.0 <= float(consent_probability) <= 1.0:
        raise ValueError(f"consent_probability must be between 0 and 1 (got {consent_probability!r}).")
    rng = _rng(seed, "matching")
    rows = []
    for buyer in buyers.itertuples(index=False):
        for supplier in suppliers.itertuples(index=False):
            if buyer.industry != supplier.industry:
                continue
            buyer_consents = bool(rng.random() < consent_probability)
            supplier_consents = bool(rng.random() < consent_probability)
            rows.append({
                "buyer_id": buyer.entity_id,
                "supplier_id": supplier.entity_id,
                "buyer_consents": buyer_consents,
                "supplier_consents": supplier_consents,
                "is_acceptable": buyer_consents and supplier_consents,
            })
    pairs = pd.DataFrame(rows, columns=["buyer_id", "supplier_id", "buyer_consents", "supplier_consents", "is_acceptable"])
    capacity_rng = rng.spawn(1)[0]
    supplier_capacity = capacity_rng.integers(SUPPLIER_CAPACITY_RANGE[0], SUPPLIER_CAPACITY_RANGE[1] + 1, size=len(suppliers))
    buyer_capacity = capacity_rng.integers(BUYER_CAPACITY_RANGE[0], BUYER_CAPACITY_RANGE[1] + 1, size=len(buyers))
    return suppliers.assign(capacity=supplier_capacity), buyers.assign(capacity=buyer_capacity), pairs

def _last_years(*entities: pd.DataFrame) -> dict[str, int]:
    """The last year each company operates."""
    return {
        row.entity_id: YEARS[-1] if pd.isna(row.deactivation_year) else int(row.deactivation_year)
        for frame in entities
        for row in frame.itertuples(index=False)
    }


def _company_years(entities: pd.DataFrame) -> list[tuple[str, int]]:
    out = []
    for row in entities.itertuples(index=False):
        last = 2023 if pd.isna(row.deactivation_year) else int(row.deactivation_year)
        out.extend((row.entity_id, year) for year in range(2018, last + 1))
    return out


def _generate_events(seed: int, suppliers: pd.DataFrame, buyers: pd.DataFrame) -> pd.DataFrame:
    rng = _rng(seed, "events")
    rows = []
    for entity, frame, standard in (("supplier", suppliers, BASE_SUPPLIERS), ("buyer", buyers, BASE_BUYERS)):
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


def _generate_experts(suppliers: pd.DataFrame, buyers: pd.DataFrame) -> pd.DataFrame:
    """One expert per company. entity_type is the side they judge: a buyer's expert judges suppliers, a supplier's judges buyers."""
    rows = []
    for entity, companies in (("supplier", buyers), ("buyer", suppliers)):
        for company in companies.itertuples(index=False):
            for role in EXPERT_ROLES[entity][:PANEL_SIZE]:
                rows.append({
                    "expert_id": f"EXP-{len(rows) + 1:05d}", "company_id": company.entity_id, "industry": company.industry,
                    "organization_type": "Buyer" if entity == "supplier" else "Supplier", "role": role, "entity_type": entity,
                })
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


def _generate_ahp(seed: int, experts: pd.DataFrame, last_year: dict[str, int]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """A new matrix from every expert in every year their company operates."""
    pair_rows, weight_rows, consistency_rows = [], [], []
    for (company_id, entity, industry), panel in experts.groupby(["company_id", "entity_type", "industry"], sort=False):
        rng = _company_rng(seed, "ahp", company_id)
        order = AHP_ORDER[entity]
        company = np.log([AHP_BASE_WEIGHTS[entity][industry][c] for c in order]) + rng.normal(0, COMPANY_SHIFT, 9)
        for expert_id in panel.expert_id:
            expert_shift = rng.normal(0, 0.22, 9)
            year_shift = rng.normal(0, 0.12, 9)
            judgment_noise = float(rng.uniform(*JUDGMENT_NOISE_RANGE))
            for year in range(YEARS[0], last_year[company_id] + 1):
                year_shift = 0.6 * year_shift + rng.normal(0, 0.12, 9)
                log_weight = company + expert_shift + year_shift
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
                    raise RuntimeError(f"No matrix with CR <= {MAX_CR} for {expert_id} in {year}")
                scenario = _scenario(year, industry)
                for (i, j), value in cells.items():
                    pair_rows.append({"expert_id": expert_id, "scenario_id": scenario, "year": year, "criterion_i": order[i], "criterion_j": order[j], "comparison_value": value, "linguistic_value": linguistic_value(value)})
                for criterion, weight in zip(order, rounded_weights(weights)):
                    weight_rows.append({"expert_id": expert_id, "scenario_id": scenario, "year": year, "criterion": criterion, "ahp_weight": weight})
                consistency_rows.append({"expert_id": expert_id, "scenario_id": scenario, "year": year, "lambda_max": round(lambda_max, 4), "CI": round(ci, 4), "RI": RI_9, "CR": round(cr, 4)})
    return pd.DataFrame(pair_rows), pd.DataFrame(weight_rows), pd.DataFrame(consistency_rows)


def _average_weights(weights: pd.DataFrame, experts: pd.DataFrame) -> pd.DataFrame:
    """Each company's own weights per year and criterion: the average of its experts' weights."""
    frame = weights.merge(experts[["expert_id", "company_id", "entity_type"]], on="expert_id")
    average = (
        frame.groupby(["company_id", "scenario_id", "year", "entity_type", "criterion"], sort=False)
        .agg(avg_ahp_weight=("ahp_weight", "mean"), expert_count=("expert_id", "nunique"))
        .reset_index()
    )
    # With PANEL_SIZE = 1 expert per company, each average equals that expert's 4-decimal weight (rounded to 5 decimals)
    average["avg_ahp_weight"] = average["avg_ahp_weight"].round(5)
    return average


def _fuzzy_pairwise(pairwise: pd.DataFrame, config: pd.DataFrame) -> pd.DataFrame:
    delta = config.loc[config.parameter == "tfn_delta", "value"].iloc[0]
    tfns = [tfn_from_judgment(float(v), delta) for v in pairwise.comparison_value]
    frame = pairwise[["expert_id", "scenario_id", "year", "criterion_i", "criterion_j"]].copy()
    frame[["l", "m", "u"]] = np.array(tfns, dtype=float)
    return frame


def _generate_dematel(seed: int, experts: pd.DataFrame, last_year: dict[str, int]) -> pd.DataFrame:
    parts = []
    for (company_id, entity, industry), panel in experts.groupby(["company_id", "entity_type", "industry"], sort=False):
        rng = _company_rng(seed, "dematel", company_id)
        order = AHP_ORDER[entity]
        prior = np.array([[0.0 if a == b else float(DEMATEL_PRIORS[entity][a][b]) for b in order] for a in order])
        year_shift = {year: rng.normal(0, 0.20, (9, 9)) for year in YEARS}   # shared by the company's panel
        for expert_id in panel.expert_id:
            expert_shift = rng.normal(0, 0.40, (9, 9))
            for year in range(YEARS[0], last_year[company_id] + 1):
                while True:
                    z = np.clip(np.rint(prior + expert_shift + year_shift[year] + rng.normal(0, 0.25, (9, 9))), 0, 4).astype(int)
                    np.fill_diagonal(z, 0)
                    if not np.array_equal(z, z.T):
                        break
                parts.append((expert_id, _scenario(year, industry), year, order, z.ravel()))
    values = np.concatenate([z for *_, z in parts])
    return pd.DataFrame({
        "expert_id": np.repeat([p[0] for p in parts], 81),
        "scenario_id": np.repeat([p[1] for p in parts], 81),
        "year": np.repeat([p[2] for p in parts], 81),
        "criterion_i": [a for *_, order, _ in parts for a in order for _ in order],
        "criterion_j": [b for *_, order, _ in parts for _ in order for b in order],
        "influence_value": values,
        "linguistic": [INFLUENCE_TERMS[v] for v in values.tolist()],
    })


def rating_band(raw_value: float) -> int:
    """Index in FUZZY_TOPSIS_SCALE of the TFN centre nearest to raw_value on the scale's 1-9 axis."""
    return int(np.clip(np.rint((1 + (raw_value - 1) * 8 / 9 - 1) / 2), 0, 4))


def _generate_fuzzy_ratings(
    seed: int, experts: pd.DataFrame, ratings: dict[str, pd.DataFrame], qualification: pd.DataFrame, industry_of: dict[str, str], last_year: dict[str, int]
) -> pd.DataFrame:
    """Each company's experts rate every qualified company on the other side of its industry, so each pair has its own ratings."""
    qualified = qualification.loc[qualification.is_qualified, ["entity_id", "year"]]
    names, *tfn = (np.array(column) for column in zip(*FUZZY_TOPSIS_SCALE))
    parts = []
    for entity, frame in ratings.items():
        rated = frame.merge(qualified, on=["entity_id", "year"]).sort_values(["year", "entity_id", "criterion"], kind="stable")
        rated["industry"] = rated.entity_id.map(industry_of)
        position = {c: i for i, c in enumerate(sorted(_criteria_of(entity)))}
        for (company_id, industry), panel in experts[experts.entity_type == entity].groupby(["company_id", "industry"], sort=False):
            rng = _company_rng(seed, "ratings", company_id)
            bias = rng.normal(0, 0.15, (len(panel), len(position)))
            items = rated[(rated.industry == industry) & (rated.year <= last_year[company_id])]
            axis = 1 + (items.raw_value.to_numpy() - 1) * 8 / 9
            band = np.array([rating_band(v) for v in items.raw_value], dtype=int)
            felt = axis + bias[:, items.criterion.map(position).to_numpy(dtype=int)] + rng.normal(0, 0.35, (len(panel), len(items)))
            level = np.clip(np.rint((felt - 1) / 2), np.maximum(0, band - 1), np.minimum(4, band + 1)).astype(int).ravel()
            columns = {"expert_id": np.repeat(panel.expert_id.to_numpy(), len(items))}
            columns |= {name: np.tile(items[name].to_numpy(), len(panel)) for name in ("scenario_id", "year", "entity_id", "criterion")}
            columns |= {"linguistic_rating": names[level], **{name: values[level] for name, values in zip("lmu", tfn)}}
            parts.append(pd.DataFrame(columns))
    return pd.concat(parts, ignore_index=True)


def _check_sheet_sizes(suppliers: pd.DataFrame, buyers: pd.DataFrame) -> None:
    """Refuse a market whose largest sheets could not be saved, before the slow part starts."""
    companies = len(suppliers) + len(buyers)
    per_industry = buyers.industry.value_counts()
    pairs = int(suppliers.industry.map(per_industry).fillna(0).sum())
    largest = PANEL_SIZE * len(YEARS) * max(81 * companies, 2 * 9 * pairs)
    if largest > EXCEL_MAX_ROWS:
        raise ValueError(
            f"{len(suppliers)} suppliers and {len(buyers)} buyers with {pairs} possible pairs need up to {largest:,} rows in one sheet, "
            f"and Excel holds {EXCEL_MAX_ROWS:,}. Choose fewer companies, or '{ALL_INDUSTRIES}' for fewer pairs."
        )


def generate_sheets(
    seed: int = 42,
    tfn_delta: float = DEFAULT_TFN_DELTA,
    n_suppliers: int = DEFAULT_SUPPLIERS,
    n_buyers: int = DEFAULT_BUYERS,
    industry: str = DEFAULT_INDUSTRY,
    consent_probability: float = DEFAULT_CONSENT_PROBABILITY,
) -> dict[str, pd.DataFrame]:
    """Generate every sheet of the workbook as a DataFrame, for the given number of suppliers and buyers in one industry or in all of them."""
    for name, n, limit in (("n_suppliers", n_suppliers, MAX_SUPPLIERS), ("n_buyers", n_buyers, MAX_BUYERS)):
        if isinstance(n, bool) or not isinstance(n, (int, np.integer)) or not MIN_ENTITIES <= n <= limit:
            raise ValueError(f"{name} must be a whole number from {MIN_ENTITIES} to {limit} (got {n!r}).")
    if industry not in (*EXPERT_INDUSTRIES, ALL_INDUSTRIES):
        raise ValueError(f"Unknown industry {industry!r}. Choose one of {', '.join(EXPERT_INDUSTRIES)} or '{ALL_INDUSTRIES}'.")
    n_suppliers, n_buyers = int(n_suppliers), int(n_buyers)
    config = pd.DataFrame([
        {"parameter": "tfn_delta", "value": tfn_delta, "description": "Spread of the TFNs in AHP_Pairwise_Fuzzy for judgments 2-8: k -> (k - tfn_delta, k, k + tfn_delta), limited to 1-9. 1 stays (1,1,1) and 9 stays (9,9,9), as in Methods.tex. Change it for sensitivity analysis."},
        {"parameter": "seed", "value": int(seed), "description": "Random seed this workbook was generated from. The same seed and settings give an identical file."},
        {"parameter": "n_suppliers", "value": n_suppliers, "description": f"Number of suppliers generated (standard: {DEFAULT_SUPPLIERS})."},
        {"parameter": "n_buyers", "value": n_buyers, "description": f"Number of buyers generated (standard: {DEFAULT_BUYERS})."},
        {"parameter": "industry", "value": industry, "description": f"Industry of every company (standard: {DEFAULT_INDUSTRY}), or '{ALL_INDUSTRIES}' when they are spread over the 7 industries."},
    ])
    suppliers, supplier_hidden = _generate_entities(seed, "supplier", n_suppliers, industry)
    buyers, buyer_hidden = _generate_entities(seed, "buyer", n_buyers, industry)
    suppliers, buyers, matching_pairs = _generate_matching_inputs(seed, suppliers, buyers, consent_probability)
    _check_sheet_sizes(suppliers, buyers)
    hidden = {**supplier_hidden, **buyer_hidden}
    last_year = _last_years(suppliers, buyers)
    industry_of = {**dict(zip(suppliers.entity_id, suppliers.industry)), **dict(zip(buyers.entity_id, buyers.industry))}
    events = _generate_events(seed, suppliers, buyers)
    supplier_ratings = _generate_ratings(seed, "supplier", suppliers, hidden, events)
    buyer_ratings = _generate_ratings(seed, "buyer", buyers, hidden, events)
    qualification = _qualification(supplier_ratings, buyer_ratings)
    experts = _generate_experts(suppliers, buyers)
    pairwise, weights, consistency = _generate_ahp(seed, experts, last_year)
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
        "Config": config,
        "DEMATEL_Direct": _generate_dematel(seed, experts, last_year),
        "Fuzzy_TOPSIS_Scale": pd.DataFrame(FUZZY_TOPSIS_SCALE, columns=["linguistic_rating", "l", "m", "u"]),
        "Fuzzy_TOPSIS_Ratings": _generate_fuzzy_ratings(
            seed, experts, {"supplier": supplier_ratings, "buyer": buyer_ratings}, qualification, industry_of, last_year
        ),
        "Matching_Acceptable_Pairs": matching_pairs,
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


def workbook_filename(
    seed: int, n_suppliers: int = DEFAULT_SUPPLIERS, n_buyers: int = DEFAULT_BUYERS, industry: str = DEFAULT_INDUSTRY
) -> str:
    """File name for a workbook. It names the size and industry, so one workbook never replaces another."""
    slug = re.sub(r"[^a-z0-9]+", "_", industry.lower()).strip("_")
    return f"syn_data_seed{seed}_{n_suppliers}sup_{n_buyers}buy_{slug}.xlsx"


def generate_workbook(
    path: str | Path,
    seed: int = 42,
    tfn_delta: float = DEFAULT_TFN_DELTA,
    n_suppliers: int = DEFAULT_SUPPLIERS,
    n_buyers: int = DEFAULT_BUYERS,
    industry: str = DEFAULT_INDUSTRY,
    consent_probability: float = DEFAULT_CONSENT_PROBABILITY,
) -> Path:
    """Generate the full workbook for a seed and write it to path."""
    return write_workbook(generate_sheets(seed, tfn_delta, n_suppliers, n_buyers, industry, consent_probability), path)


def expert_weight_scenarios(sheets: dict[str, pd.DataFrame], entity_type: str) -> list[dict]:
    """Per company and year, each of its experts' AHP weights next to their average, highest average first."""
    experts = sheets["Experts"]
    experts = experts[experts.entity_type == entity_type]
    weights = dict(tuple(sheets["AHP_Weights"].merge(experts[["expert_id", "company_id"]], on="expert_id").groupby(["company_id", "year"])))
    panels = dict(tuple(experts.groupby("company_id")))
    average = sheets["AHP_Weights_Avg"]
    scenarios = []
    for (company_id, year), rows in average[average.entity_type == entity_type].groupby(["company_id", "year"]):
        by_criterion = weights[(company_id, year)].pivot(index="criterion", columns="expert_id", values="ahp_weight")
        panel = panels[company_id]
        scenarios.append({
            "company_id": company_id,
            "scenario_id": rows.scenario_id.iloc[0],
            "year": int(year),
            "industry": panel.industry.iloc[0],
            "experts": panel[["expert_id", "role"]].to_dict("records"),
            "rows": [
                {
                    "criterion": row.criterion,
                    "expert_weights": by_criterion.loc[row.criterion].to_dict(),
                    "avg_ahp_weight": float(row.avg_ahp_weight),
                    "expert_count": int(row.expert_count),
                }
                for row in rows.sort_values("avg_ahp_weight", ascending=False, kind="stable").itertuples(index=False)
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
