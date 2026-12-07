# All data in this script is fictional and intended only for local demos.
"""Idempotent live seeder for MedMatch hospitals, users, trial PDFs, patients, notes, and matches.

Runs against the live auth-service (http://localhost:8081) and ai-service (http://localhost:8000):
  1. Authenticates as the local SYSTEM_ADMIN demo account (bootstrapping it in dev/testing if absent).
  2. Ensures HOSP001, HOSP002, FORTIS001, and MAYO001 hospitals exist before registering users.
  3. Registers diverse users across all roles and hospitals.
  4. Seeds the 27 deterministic synthetic trials from demo_catalog without Gemini, and when
     GOOGLE_API_KEY is configured, uploads all 13 synthetic trial PDFs into HOSP001 and
     provisions multi-specialty trials across HOSP002, FORTIS001, MAYO001.
  5. Creates 22+26 deterministic synthetic patients with clinical notes across hospitals.
  6. When GOOGLE_API_KEY is configured, evaluates matching with patient_id so Match records populate.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from demo_catalog import generate_patient_catalog, generate_trial_catalog  # noqa: E402


AUTH_BASE = os.getenv("MEDMATCH_AUTH_URL", "http://localhost:8081").rstrip("/")
AI_BASE = os.getenv("MEDMATCH_AI_URL", "http://localhost:8000").rstrip("/")
PDF_DIR = REPO_ROOT / "data" / "demo" / "clinical_trials"
DEFAULT_PASSWORD = "password123"

SYSTEM_ADMIN_EMAIL = 'demo-contact-001@example.com'
SYSTEM_ADMIN_PASSWORD = "password123"


HOSPITALS_TO_ENSURE = [
    {
        "code": "HOSP001",
        "name": "Apollo Test Hospital",
        "address": "Local synthetic demo tenant",
        "active": True,
    },
    {
        "code": "HOSP002",
        "name": "Manipal Advanced Hospital",
        "address": "100 Example Street, Example City, EX 00000",
        "active": True,
    },
    {
        "code": "FORTIS001",
        "name": "Fortis Oncology & Research Institute",
        "address": '100 Example Street, Example City, EX 00000',
        "active": True,
    },
    {
        "code": "MAYO001",
        "name": "Mayo Precision Trials Center",
        "address": '100 Example Street, Example City, EX 00000',
        "active": True,
    },
]


USERS_TO_ENSURE = [
    # HOSP001 (Apollo Test Hospital)
    {"firstName": "Rohan", "lastName": "Sharma", "email": 'demo-contact-002@example.com', "phone": '555-0100', "role": "PHYSICIAN", "hospital_code": "HOSP001"},
    {"firstName": "Kavita", "lastName": "Mehta", "email": 'demo-contact-003@example.com', "phone": '555-0101', "role": "PHYSICIAN", "hospital_code": "HOSP001"},
    {"firstName": "Nikhil", "lastName": "Patel", "email": 'demo-contact-004@example.com', "phone": '555-0102', "role": "RESEARCH_COORDINATOR", "hospital_code": "HOSP001"},
    {"firstName": "Astra", "lastName": "Sponsor", "email": 'demo-contact-005@example.com', "phone": '555-0103', "role": "TRIAL_SPONSOR", "hospital_code": "HOSP001"},
    {"firstName": "Asha", "lastName": "Rao", "email": 'demo-contact-006@example.com', "phone": '555-0104', "role": "PATIENT", "hospital_code": "HOSP001"},
    # HOSP002 (Manipal Advanced Hospital)
    {"firstName": "Arjun", "lastName": "Nair", "email": 'demo-contact-007@example.com', "phone": '555-0105', "role": "PHYSICIAN", "hospital_code": "HOSP002"},
    {"firstName": "Divya", "lastName": "Rao", "email": 'demo-contact-008@example.com', "phone": '555-0106', "role": "PHYSICIAN", "hospital_code": "HOSP002"},
    {"firstName": "Sonal", "lastName": "Verma", "email": 'demo-contact-009@example.com', "phone": '555-0107', "role": "RESEARCH_COORDINATOR", "hospital_code": "HOSP002"},
    {"firstName": "BioGen", "lastName": "Sponsor", "email": 'demo-contact-010@example.com', "phone": '555-0108', "role": "TRIAL_SPONSOR", "hospital_code": "HOSP002"},
    {"firstName": "Kiran", "lastName": "Menon", "email": 'demo-contact-011@example.com', "phone": '555-0109', "role": "PATIENT", "hospital_code": "HOSP002"},
    # FORTIS001 (Fortis Oncology & Research Institute)
    {"firstName": "Vikram", "lastName": "Singh", "email": 'demo-contact-012@example.com', "phone": '555-0110', "role": "HOSPITAL_ADMIN", "hospital_code": "FORTIS001"},
    {"firstName": "Ananya", "lastName": "Kapoor", "email": 'demo-contact-013@example.com', "phone": '555-0111', "role": "PHYSICIAN", "hospital_code": "FORTIS001"},
    {"firstName": "Sameer", "lastName": "Joshi", "email": 'demo-contact-014@example.com', "phone": '555-0112', "role": "RESEARCH_COORDINATOR", "hospital_code": "FORTIS001"},
    {"firstName": "Fortis", "lastName": "Sponsor", "email": 'demo-contact-015@example.com', "phone": '555-0113', "role": "TRIAL_SPONSOR", "hospital_code": "FORTIS001"},
    {"firstName": "Deepak", "lastName": "Malhotra", "email": 'demo-contact-016@example.com', "phone": '555-0114', "role": "PATIENT", "hospital_code": "FORTIS001"},
    # MAYO001 (Mayo Precision Trials Center)
    {"firstName": "Rachel", "lastName": "Adams", "email": 'demo-contact-017@example.com', "phone": '555-0115', "role": "HOSPITAL_ADMIN", "hospital_code": "MAYO001"},
    {"firstName": "David", "lastName": "Chen", "email": 'demo-contact-018@example.com', "phone": '555-0116', "role": "PHYSICIAN", "hospital_code": "MAYO001"},
    {"firstName": "Grace", "lastName": "Lee", "email": 'demo-contact-019@example.com', "phone": '555-0117', "role": "RESEARCH_COORDINATOR", "hospital_code": "MAYO001"},
    {"firstName": "Elena", "lastName": "Brooks", "email": 'demo-contact-020@example.com', "phone": '555-0118', "role": "PATIENT", "hospital_code": "MAYO001"},
]


BASE_ABC_TRIALS = [
    {
        "title": "Phase III Osimertinib in EGFR-Mutant Stage IV Non-Small Cell Lung Cancer (DEMO-A)",
        "description": "Evaluates Osimertinib 80 mg daily in EGFR exon 19 deletion or L858R Stage IIIB/IV NSCLC patients.",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "condition": "Stage IV Non-Small Cell Lung Cancer (EGFR-Mutant)",
        "sponsor": "MedMatch Thoracic Oncology Group",
        "inclusion": [
            "Age >= 18 years with histologically confirmed Stage IIIB or IV NSCLC.",
            "Documented activating EGFR mutation (exon 19 deletion or exon 21 L858R).",
            "ECOG performance status 0 or 1.",
            "Adequate hematologic and organ function: ANC >= 1.5, platelets >= 100k, CrCl >= 45 mL/min.",
        ],
        "exclusion": [
            "Prior EGFR tyrosine kinase inhibitor therapy.",
            "Interstitial lung disease or symptomatic untreated brain metastases.",
            "KRAS mutation or ALK rearrangement as sole driver.",
        ],
    },
    {
        "title": "Phase III Sotorasib in KRAS G12C Mutant Stage IV NSCLC (DEMO-B)",
        "description": "Evaluates Sotorasib 960 mg daily in previously treated KRAS G12C-mutated NSCLC.",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "condition": "Stage IV Non-Small Cell Lung Cancer (KRAS G12C)",
        "sponsor": "MedMatch Thoracic Oncology Group",
        "inclusion": [
            "Adults >= 18 years with pathologically proven locally advanced or metastatic NSCLC.",
            "Confirmed KRAS p.G12C mutation by validated molecular assay.",
            "ECOG performance status 0 or 1.",
            "Adequate marrow, hepatic (AST/ALT <= 2.5x ULN), and renal function (eGFR >= 45 mL/min).",
        ],
        "exclusion": [
            "Active brain metastases not previously treated or unstable.",
            "Concurrent activating EGFR or ALK driver mutation.",
            "Prior KRAS G12C inhibitor therapy.",
        ],
    },
    {
        "title": "Phase III Pembrolizumab Monotherapy in High PD-L1 (TPS >= 50%) NSCLC (DEMO-C)",
        "description": "First-line checkpoint inhibitor immunotherapy in PD-L1 TPS >= 50% NSCLC without EGFR/ALK alterations.",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "condition": "Stage IV Non-Small Cell Lung Cancer (PD-L1 TPS >= 50%)",
        "sponsor": "MedMatch Immuno-Oncology Group",
        "inclusion": [
            "Age >= 18 years with Stage IV NSCLC.",
            "PD-L1 Tumor Proportion Score (TPS) >= 50% determined by IHC 22C3 pharmDx assay.",
            "ECOG performance status 0 or 1.",
            "No prior systemic chemotherapy for metastatic disease.",
        ],
        "exclusion": [
            "Presence of sensitizing EGFR mutation or ALK translocation.",
            "Active autoimmune disease requiring systemic corticosteroids.",
            "Prior anti-PD-1 or anti-PD-L1 therapy.",
        ],
    },
]


# Patients engineered to produce a rich mix of Eligible, Possibly Eligible, and Not Eligible matches
PATIENTS_TO_ENSURE = [
    # ---------------- HOSP001 ----------------
    {
        "hospital_code": "HOSP001",
        "mrn": "APO-101",
        "first_name": "Rajesh",
        "last_name": "Kulkarni",
        "age": 61,
        "gender": "Male",
        "diagnosis": "Stage IV Lung Adenocarcinoma (ALK Rearranged)",
        "cancer_type": "NSCLC",
        "stage": "IV",
        "phone": '555-0119',
        "email": 'demo-contact-021@example.com',
        "note": (
            "61-year-old male diagnosed with Stage IV lung adenocarcinoma (NSCLC). "
            "Ventana ALK D5F3 IHC and NGS positive for EML4-ALK rearrangement; EGFR wild-type, KRAS wild-type. "
            "No prior ALK tyrosine kinase inhibitor therapy. Asymptomatic brain lesion treated cleanly with SRS 3 months ago, off steroids. "
            "ECOG performance status 1. Labs: ANC 3.4 x 10^9/L, platelets 210 x 10^9/L, hemoglobin 12.6 g/dL, "
            "AST 24 U/L, ALT 28 U/L, total bilirubin 0.7 mg/dL, CrCl 78 mL/min. No ILD."
        ),
    },
    {
        "hospital_code": "HOSP001",
        "mrn": "APO-102",
        "first_name": "Priya",
        "last_name": "Deshmukh",
        "age": 52,
        "gender": "Female",
        "diagnosis": "HER2-Positive Metastatic Breast Cancer",
        "cancer_type": "Breast Cancer",
        "stage": "IV",
        "phone": '555-0120',
        "email": 'demo-contact-022@example.com',
        "note": (
            "52-year-old female with pathologically confirmed metastatic invasive ductal breast carcinoma to liver and bone. "
            "Biopsy shows ER positive, PR negative, HER2 IHC 3+ positive. Prior progression on paclitaxel + trastuzumab. "
            "Screening echocardiogram 10 days ago shows LVEF 61%. ECOG performance status 1. "
            "Labs: ANC 2.8 x 10^9/L, platelets 185 x 10^9/L, serum creatinine 0.8 mg/dL. "
            "No history of interstitial lung disease, pneumonitis, or brain metastases. Hepatitis B/C and HIV negative."
        ),
    },
    {
        "hospital_code": "HOSP001",
        "mrn": "APO-103",
        "first_name": "Meenakshi",
        "last_name": "Srinivasan",
        "age": 47,
        "gender": "Female",
        "diagnosis": "Metastatic Triple-Negative Breast Cancer",
        "cancer_type": "Breast Cancer",
        "stage": "IV",
        "phone": '555-0121',
        "email": 'demo-contact-023@example.com',
        "note": (
            "47-year-old female with histologically confirmed metastatic Triple-Negative Breast Cancer (ER 0%, PR 0%, HER2 IHC 0). "
            "Progressed after two prior systemic regimens (carboplatin/gemcitabine and capecitabine). "
            "Measurable liver and lung nodules per RECIST v1.1. ECOG performance status 1. "
            "Labs: hemoglobin 10.8 g/dL, ANC 2.5 x 10^9/L, platelets 190 x 10^9/L, bilirubin 0.6 mg/dL. "
            "No Gilbert syndrome, no CNS progression, no active infection or prior second malignancy."
        ),
    },
    {
        "hospital_code": "HOSP001",
        "mrn": "APO-104",
        "first_name": "Suresh",
        "last_name": "Babu",
        "age": 58,
        "gender": "Male",
        "diagnosis": "MSI-H Stage IV Colorectal Adenocarcinoma",
        "cancer_type": "Colorectal Cancer",
        "stage": "IV",
        "phone": '555-0122',
        "email": 'demo-contact-024@example.com',
        "note": (
            "58-year-old male with histologically proven Stage IV ascending colon adenocarcinoma with liver metastases. "
            "Molecular pathology confirms MSI-H and dMMR (loss of MLH1/PMS2) via PCR and IHC. Measurable 3.2 cm hepatic target lesion on CT. "
            "No prior checkpoint inhibitor immunotherapy (checkpoint naive). No autoimmune disease, not on steroids. "
            "ECOG performance status 0. Labs: ANC 3.9, platelets 225, eGFR 84 mL/min, normal LFTs."
        ),
    },
    {
        "hospital_code": "HOSP001",
        "mrn": "APO-105",
        "first_name": "Vikash",
        "last_name": "Khanna",
        "age": 49,
        "gender": "Male",
        "diagnosis": "Stage IV Cutaneous Melanoma (BRAF V600E)",
        "cancer_type": "Melanoma",
        "stage": "IV",
        "phone": '555-0123',
        "email": 'demo-contact-025@example.com',
        "note": (
            "49-year-old male with Stage IV cutaneous melanoma metastatic to regional nodes and lung. "
            "NGS assay confirmed BRAF V600E mutation. BRAF and MEK inhibitor naive. "
            "Screening echocardiogram LVEF 58%. Blood pressure well controlled at 124/76 mmHg on amlodipine 5 mg. "
            "ECOG performance status 1. No retinal vein occlusion, normal CBC, hepatic, and renal labs."
        ),
    },
    {
        "hospital_code": "HOSP001",
        "mrn": "APO-106",
        "first_name": "Lakshmi",
        "last_name": "Narayan",
        "age": 63,
        "gender": "Female",
        "diagnosis": "Stage IIIC BRCA1-Mutated High-Grade Serous Ovarian Cancer",
        "cancer_type": "Ovarian Cancer",
        "stage": "IIIC",
        "phone": '555-0124',
        "email": 'demo-contact-026@example.com',
        "note": (
            "63-year-old female with FIGO Stage IIIC high-grade serous ovarian carcinoma. "
            "Germline testing shows deleterious pathogenic BRCA1 mutation. Completed 6 cycles of carboplatin + paclitaxel with partial response (CA-125 dropped from 640 to 19). "
            "PARP inhibitor naive. No MDS/AML history. Able to swallow oral tablets comfortably. "
            "ECOG performance status 0. Labs: hemoglobin 11.4 g/dL without transfusion, ANC 2.9, platelets 172, normal organ function."
        ),
    },
    {
        "hospital_code": "HOSP001",
        "mrn": "APO-107",
        "first_name": "Harish",
        "last_name": "Chandra",
        "age": 71,
        "gender": "Male",
        "diagnosis": "PSMA+ Metastatic Castration-Resistant Prostate Cancer",
        "cancer_type": "Prostate Cancer",
        "stage": "IV",
        "phone": '555-0125',
        "email": 'demo-contact-027@example.com',
        "note": (
            "71-year-old male with metastatic castration-resistant prostate adenocarcinoma (bone and nodal metastases). "
            "Serum testosterone 18 ng/dL (<50 ng/dL) on leuprolide. Progressed after abiraterone and docetaxel. "
            "68Ga-PSMA-11 PET/CT demonstrates strongly PSMA-positive lesions with no PSMA-negative liver lesion and no marrow superscan. "
            "ECOG performance status 1. Labs: ANC 3.1 x 10^9/L, platelets 165 x 10^9/L, hemoglobin 11.1 g/dL, eGFR 68 mL/min/1.73m2."
        ),
    },
    {
        "hospital_code": "HOSP001",
        "mrn": "APO-108",
        "first_name": "Devendra",
        "last_name": "Gupta",
        "age": 66,
        "gender": "Male",
        "diagnosis": "Relapsed Chronic Lymphocytic Leukemia",
        "cancer_type": "CLL",
        "stage": "Rai III",
        "phone": '555-0126',
        "email": 'demo-contact-028@example.com',
        "note": (
            "66-year-old male with relapsed CLL per iwCLL guidelines after FCR chemoimmunotherapy, now requiring treatment due to progressive lymphadenopathy and fatigue. "
            "No Richter transformation and no CNS involvement. Regular sinus rhythm (no atrial fibrillation), not taking warfarin or CYP3A inhibitors. "
            "ECOG performance status 1. Labs: CrCl 64 mL/min, platelets 112 x 10^9/L, ANC 2.1 x 10^9/L, AST 29 U/L, ALT 31 U/L."
        ),
    },
    {
        "hospital_code": "HOSP001",
        "mrn": "APO-109",
        "first_name": "Savitri",
        "last_name": "Iyer",
        "age": 59,
        "gender": "Female",
        "diagnosis": "Type 2 Diabetes Mellitus with Stage 2 CKD",
        "cancer_type": "Non-Oncology (Endocrine)",
        "stage": "Stage 2 CKD",
        "phone": '555-0127',
        "email": 'demo-contact-029@example.com',
        "note": (
            "59-year-old female with 9-year history of Type 2 Diabetes Mellitus on stable metformin 1000 mg BID + empagliflozin for >12 months. "
            "HbA1c 8.4%, BMI 31.2 kg/m2, documented CKD stage 2 with eGFR 62 mL/min/1.73m2 and coronary artery disease. "
            "Never diagnosed with Type 1 diabetes, no history of pancreatitis, no personal/family medullary thyroid carcinoma or MEN2, no proliferative retinopathy."
        ),
    },
    {
        "hospital_code": "HOSP001",
        "mrn": "APO-110",
        "first_name": "Ramesh",
        "last_name": "Yadav",
        "age": 62,
        "gender": "Male",
        "diagnosis": "Treatment-Resistant Essential Hypertension",
        "cancer_type": "Non-Oncology (Cardiology)",
        "stage": "Resistant",
        "phone": '555-0128',
        "email": 'demo-contact-030@example.com',
        "note": (
            "62-year-old male with treatment-resistant essential hypertension. Secondary causes (renal artery stenosis, pheochromocytoma, Cushing) ruled out. "
            "Mean seated SBP 154 mmHg (DBP 92 mmHg) despite amlodipine 10 mg, valsartan 160 mg, and chlorthalidone 25 mg daily. "
            "eGFR 67 mL/min/1.73m2, screening serum potassium 4.3 mEq/L. No recent MI, angina, stroke, or heart failure."
        ),
    },
    # ---------------- HOSP002 (Manipal) ----------------
    {
        "hospital_code": "HOSP002",
        "mrn": "MAN-201",
        "first_name": "Karthik",
        "last_name": "Bhat",
        "age": 56,
        "gender": "Male",
        "diagnosis": "Stage IV NSCLC (EGFR Exon 19 Deletion)",
        "cancer_type": "NSCLC",
        "stage": "IV",
        "phone": '555-0129',
        "email": 'demo-contact-031@example.com',
        "note": (
            "56-year-old male with newly diagnosed Stage IV lung adenocarcinoma (NSCLC). "
            "Molecular profiling confirms EGFR exon 19 deletion; KRAS wild-type, ALK negative. EGFR TKI naive. "
            "ECOG performance status 1. ANC 3.8, platelets 220k, CrCl 82 mL/min. No ILD and no brain metastases."
        ),
    },
    {
        "hospital_code": "HOSP002",
        "mrn": "MAN-202",
        "first_name": "Neha",
        "last_name": "Shetty",
        "age": 60,
        "gender": "Female",
        "diagnosis": "Stage IV NSCLC (KRAS G12C)",
        "cancer_type": "NSCLC",
        "stage": "IV",
        "phone": '555-0130',
        "email": 'demo-contact-032@example.com',
        "note": (
            "60-year-old female with Stage IV NSCLC, progression after carboplatin/pemetrexed. "
            "Tumor NGS shows KRAS p.G12C mutation; EGFR wild-type, ALK negative. KRAS G12C inhibitor naive. "
            "ECOG performance status 1. Labs: ANC 3.0, platelets 198k, AST 26, ALT 29, eGFR 74 mL/min. No active brain metastases."
        ),
    },
    {
        "hospital_code": "HOSP002",
        "mrn": "MAN-203",
        "first_name": "Sunita",
        "last_name": "Pai",
        "age": 50,
        "gender": "Female",
        "diagnosis": "HER2-Positive Metastatic Breast Cancer",
        "cancer_type": "Breast Cancer",
        "stage": "IV",
        "phone": '555-0131',
        "email": 'demo-contact-033@example.com',
        "note": (
            "50-year-old female with HER2 IHC 3+ metastatic breast cancer after progression on docetaxel + trastuzumab. "
            "LVEF 59% on baseline echo, ECOG 0, ANC 2.9, platelets 180k, creatinine 0.7 mg/dL. No ILD or CNS metastases."
        ),
    },
    {
        "hospital_code": "HOSP002",
        "mrn": "MAN-204",
        "first_name": "Mohan",
        "last_name": "Gowda",
        "age": 65,
        "gender": "Male",
        "diagnosis": "Type 2 Diabetes Mellitus with ASCVD",
        "cancer_type": "Non-Oncology (Endocrine)",
        "stage": "ASCVD",
        "phone": '555-0132',
        "email": 'demo-contact-034@example.com',
        "note": (
            "65-year-old male with 11-year Type 2 Diabetes Mellitus (HbA1c 8.9%, BMI 29.8 kg/m2) and history of coronary artery disease (prior PCI). "
            "Stable on metformin for >6 months, eGFR 58 mL/min/1.73m2. No Type 1 DM, no pancreatitis, no MTC/MEN2."
        ),
    },
    {
        "hospital_code": "HOSP002",
        "mrn": "MAN-205",
        "first_name": "Anand",
        "last_name": "Hegde",
        "age": 57,
        "gender": "Male",
        "diagnosis": "Stage IV NSCLC (PD-L1 Pending)",
        "cancer_type": "NSCLC",
        "stage": "IV",
        "phone": '555-0133',
        "email": 'demo-contact-035@example.com',
        "note": (
            "57-year-old male with newly diagnosed Stage IV NSCLC, EGFR wild-type, ALK negative, chemotherapy naive. "
            "ECOG performance status 1. PD-L1 IHC testing ordered and pending result; borderline creatinine slightly elevated at 1.6 mg/dL."
        ),
    },
    # ---------------- FORTIS001 ----------------
    {
        "hospital_code": "FORTIS001",
        "mrn": "FOR-301",
        "first_name": "Ritu",
        "last_name": "Chatterjee",
        "age": 54,
        "gender": "Female",
        "diagnosis": "Stage IV NSCLC (PD-L1 TPS 75%)",
        "cancer_type": "NSCLC",
        "stage": "IV",
        "phone": '555-0134',
        "email": 'demo-contact-036@example.com',
        "note": (
            "54-year-old female with Stage IV NSCLC, treatment naive for metastatic disease. "
            "PD-L1 IHC 22C3 TPS 75%, EGFR wild-type, ALK negative. ECOG 1. No autoimmune disease or systemic corticosteroids."
        ),
    },
    {
        "hospital_code": "FORTIS001",
        "mrn": "FOR-302",
        "first_name": "Tarun",
        "last_name": "Banerjee",
        "age": 64,
        "gender": "Male",
        "diagnosis": "MSI-H Stage IV Colorectal Adenocarcinoma",
        "cancer_type": "Colorectal Cancer",
        "stage": "IV",
        "phone": '555-0135',
        "email": 'demo-contact-037@example.com',
        "note": (
            "64-year-old male with Stage IV colorectal adenocarcinoma, confirmed dMMR/MSI-H by IHC and NGS. "
            "Measurable hepatic metastasis on CT. Anti-PD-1/CTLA-4 naive, ECOG 0, no autoimmune disease, normal marrow and renal function."
        ),
    },
    {
        "hospital_code": "FORTIS001",
        "mrn": "FOR-303",
        "first_name": "Nandini",
        "last_name": "Bose",
        "age": 48,
        "gender": "Female",
        "diagnosis": "Metastatic Triple-Negative Breast Cancer",
        "cancer_type": "Breast Cancer",
        "stage": "IV",
        "phone": '555-0136',
        "email": 'demo-contact-038@example.com',
        "note": (
            "48-year-old female with metastatic TNBC (ER 0%, PR 0%, HER2 0) relapsed after paclitaxel and doxorubicin/cyclophosphamide. "
            "Measurable disease on CT chest/abdomen, ECOG 1, Hb 10.2 g/dL, ANC 2.4, Plt 160k, normal bilirubin."
        ),
    },
    {
        "hospital_code": "FORTIS001",
        "mrn": "FOR-304",
        "first_name": "Alok",
        "last_name": "Sen",
        "age": 69,
        "gender": "Male",
        "diagnosis": "Stage IV Melanoma (BRAF V600E)",
        "cancer_type": "Melanoma",
        "stage": "IV",
        "phone": '555-0137',
        "email": 'demo-contact-039@example.com',
        "note": (
            "69-year-old male with unresectable Stage IV cutaneous melanoma harboring BRAF V600E mutation. "
            "BRAF/MEK inhibitor naive, LVEF 55%, BP 128/78 mmHg, ECOG 1, normal retinal exam and labs."
        ),
    },
    # ---------------- MAYO001 ----------------
    {
        "hospital_code": "MAYO001",
        "mrn": "MAY-401",
        "first_name": "Margaret",
        "last_name": "Holloway",
        "age": 61,
        "gender": "Female",
        "diagnosis": "Stage III High-Grade Serous Ovarian Cancer (BRCA2)",
        "cancer_type": "Ovarian Cancer",
        "stage": "IIIB",
        "phone": '555-0138',
        "email": 'demo-contact-040@example.com',
        "note": (
            "61-year-old female with FIGO Stage IIIB high-grade serous ovarian cancer and germline BRCA2 pathogenic mutation. "
            "Achieved complete response after platinum chemotherapy, PARP inhibitor naive, Hb 11.8 g/dL, ANC 3.2, Plt 210k, ECOG 0."
        ),
    },
    {
        "hospital_code": "MAYO001",
        "mrn": "MAY-402",
        "first_name": "Robert",
        "last_name": "Miller",
        "age": 72,
        "gender": "Male",
        "diagnosis": "PSMA+ mCRPC Prostate Cancer",
        "cancer_type": "Prostate Cancer",
        "stage": "IV",
        "phone": '555-0139',
        "email": 'demo-contact-041@example.com',
        "note": (
            "72-year-old male with progressive mCRPC (testosterone 14 ng/dL) after enzalutamide and cabazitaxel. "
            "PSMA PET positive without superscan, eGFR 61 mL/min, ANC 2.8, Plt 170k, Hb 10.6 g/dL, ECOG 1."
        ),
    },
    {
        "hospital_code": "MAYO001",
        "mrn": "MAY-403",
        "first_name": "Patricia",
        "last_name": "Gomez",
        "age": 55,
        "gender": "Female",
        "diagnosis": "Treatment-Resistant Essential Hypertension",
        "cancer_type": "Non-Oncology (Cardiology)",
        "stage": "Resistant",
        "phone": '555-0140',
        "email": 'demo-contact-042@example.com',
        "note": (
            "55-year-old female with resistant essential hypertension (seated SBP 158 mmHg) on lisinopril 40 mg, nifedipine 60 mg, and hydrochlorothiazide 25 mg. "
            "Secondary hypertension excluded, eGFR 72 mL/min, K+ 4.1 mEq/L, no recent stroke/MI."
        ),
    },
]

PATIENTS_TO_ENSURE.extend(generate_patient_catalog())


def req_with_retry(
    client: httpx.Client,
    method: str,
    url: str,
    retry_429_sleep: float = 16.0,
    max_retries: int = 5,
    **kwargs: Any,
) -> httpx.Response:
    for attempt in range(max_retries):
        resp = client.request(method, url, **kwargs)
        if resp.status_code not in (429, 500, 502, 503, 504):
            return resp
        wait_s = retry_429_sleep if resp.status_code == 429 else 8.0
        print(f"  [{resp.status_code}] sleeping {wait_s}s before retry {attempt + 1}/{max_retries}...")
        time.sleep(wait_s)
    return resp


class LoginError(RuntimeError):
    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


def login(client: httpx.Client, email: str, password: str = DEFAULT_PASSWORD) -> dict[str, Any]:
    resp = client.post(
        f"{AUTH_BASE}/auth/login",
        json={"email": email, "password": password},
    )
    if resp.status_code != 200:
        message = f"Login failed: HTTP {resp.status_code} for {email}"
        print(message)
        raise LoginError(message, resp.status_code)
    return resp.json()


def _local_setting(name: str) -> str:
    """Read a setting from the process environment or the root .env file."""
    if name in os.environ:
        return os.environ[name]

    env_file = REPO_ROOT / ".env"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, separator, value = line.partition("=")
            if separator and key.strip() == name:
                return value.strip().strip("\"'")
    return ""


def _compose_project_name() -> str:
    """Use Compose's configured project name, then the repository folder, then medmatch."""
    configured = _local_setting("COMPOSE_PROJECT_NAME").strip()
    return configured or REPO_ROOT.name or "medmatch"


def bootstrap_demo_admin() -> None:
    """Create the local demo hospital/admin only in an explicit non-production environment."""
    environment = _local_setting("ENVIRONMENT").strip().lower()
    if environment not in {"development", "dev", "testing"}:
        raise RuntimeError(
            "The demo administrator is absent. Set ENVIRONMENT=development in .env "
            "before running the local demo seeder."
        )

    bootstrap_sql = """
    INSERT INTO hospitals (id, code, name, address)
    VALUES (gen_random_uuid(), 'HOSP001', 'Apollo Test Hospital', 'Local synthetic demo tenant')
    ON CONFLICT (code) DO NOTHING;

    INSERT INTO users (id, email, password, first_name, last_name, hospital_id, role_id)
    SELECT gen_random_uuid(), 'demo-contact-001@example.com',
           crypt('password123', gen_salt('bf')), 'Demo', 'Administrator',
           hospitals.id, roles.id
    FROM hospitals
    JOIN roles ON roles.name = 'SYSTEM_ADMIN'
    WHERE hospitals.code = 'HOSP001'
    ON CONFLICT (email) DO NOTHING;
    """
    command = [
        "docker",
        "compose",
        "-p",
        _compose_project_name(),
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "postgres",
        "medmatch",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        bootstrap_sql,
    ]
    subprocess.run(
        command,
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )


def ensure_hospitals(client: httpx.Client, sys_headers: dict[str, str]) -> dict[str, str]:
    required_codes = {u["hospital_code"] for u in USERS_TO_ENSURE}
    required_codes.add("HOSP001")  # SYSTEM_ADMIN bootstrap tenant
    configured_codes = {hospital["code"] for hospital in HOSPITALS_TO_ENSURE}
    unconfigured_codes = required_codes - configured_codes
    if unconfigured_codes:
        raise RuntimeError(
            "No hospital definition exists for user tenant(s): "
            + ", ".join(sorted(unconfigured_codes))
        )

    resp = client.get(f"{AUTH_BASE}/hospitals", headers=sys_headers)
    resp.raise_for_status()
    hospitals = {h["code"]: h["id"] for h in resp.json()}
    for h in HOSPITALS_TO_ENSURE:
        if h["code"] not in hospitals:
            r = client.post(f"{AUTH_BASE}/hospitals", json=h, headers=sys_headers)
            if r.status_code in (200, 201):
                created = r.json()
                hospitals[created["code"]] = created["id"]
                print(f"Created hospital {h['code']} ({created['id']})")
            else:
                raise RuntimeError(
                    f"Could not ensure hospital {h['code']}: HTTP {r.status_code}"
                )
        else:
            print(f"Hospital {h['code']} already exists ({hospitals[h['code']]})")
    missing_codes = required_codes - hospitals.keys()
    if missing_codes:
        raise RuntimeError(
            "Cannot create users because required hospital(s) are missing: "
            + ", ".join(sorted(missing_codes))
        )
    return hospitals


def ensure_users(
    client: httpx.Client,
    sys_headers: dict[str, str],
    hospitals: dict[str, str],
) -> None:
    created = 0
    existing = 0
    missing_hospitals = sorted(
        {u["hospital_code"] for u in USERS_TO_ENSURE} - hospitals.keys()
    )
    if missing_hospitals:
        raise RuntimeError(
            "Cannot create users because required hospital(s) are missing: "
            + ", ".join(missing_hospitals)
        )
    for u in USERS_TO_ENSURE:
        hospital_id = hospitals.get(u["hospital_code"])
        payload = {
            "firstName": u["firstName"],
            "lastName": u["lastName"],
            "email": u["email"],
            "password": DEFAULT_PASSWORD,
            "phone": u["phone"],
            "hospitalId": hospital_id,
            "role": u["role"],
        }
        r = client.post(f"{AUTH_BASE}/auth/register", json=payload, headers=sys_headers)
        if r.status_code in (200, 201):
            created += 1
        elif r.status_code in (400, 409) and (
            "exist" in r.text.lower()
            or "already" in r.text.lower()
            or "duplicate" in r.text.lower()
            or r.status_code == 409
        ):
            existing += 1
        else:
            raise RuntimeError(
                f"Could not ensure user {u['email']}: HTTP {r.status_code}"
            )
    print(f"Users ensured: {created} created, {existing} already existed")


def ensure_demo_accounts(
    client: httpx.Client, sys_headers: dict[str, str]
) -> dict[str, str]:
    """Ensure every user tenant exists before registering any demo users."""
    hospitals = ensure_hospitals(client, sys_headers)
    ensure_users(client, sys_headers, hospitals)
    return hospitals


def upload_pdf_and_wait(
    client: httpx.Client,
    headers: dict[str, str],
    pdf_path: Path,
) -> bool:
    with pdf_path.open("rb") as f:
        files = {"file": (pdf_path.name, f.read(), "application/pdf")}
    r = req_with_retry(
        client,
        "POST",
        f"{AI_BASE}/api/trials/upload",
        headers=headers,
        files=files,
        retry_429_sleep=16.0,
    )
    if r.status_code != 202:
        print(f"  Upload failed for {pdf_path.name}: {r.status_code} {r.text[:200]}")
        return False
    task_id = r.json()["task_id"]
    for _ in range(45):
        sr = client.get(f"{AI_BASE}/api/trials/upload/status/{task_id}", headers=headers)
        if sr.status_code == 200:
            data = sr.json()
            state = data.get("status") or data.get("state")
            if state == "SUCCESS":
                print(f"  Ingested PDF {pdf_path.name} -> {data}")
                return True
            if state in ("FAILURE", "REVOKED"):
                print(f"  PDF task {pdf_path.name} failed: {data}")
                return False
        time.sleep(2.0)
    print(f"  Timed out waiting for PDF task {pdf_path.name}")
    return False


def ensure_generated_trials(
    client: httpx.Client,
    researcher_tokens: dict[str, str],
) -> set[str]:
    """Create the fixed 27-trial synthetic catalog via the regular trial API."""
    added_hospitals: set[str] = set()
    hospital_codes = ("HOSP001", "HOSP002", "FORTIS001")
    existing_by_hospital: dict[str, set[str]] = {}

    for hospital_code in hospital_codes:
        headers = {"Authorization": f"Bearer {researcher_tokens[hospital_code]}"}
        response = client.get(f"{AI_BASE}/api/trials", headers=headers)
        response.raise_for_status()
        existing_by_hospital[hospital_code] = {
            trial["title"].strip().casefold() for trial in response.json()
        }

    for index, spec in enumerate(generate_trial_catalog()):
        hospital_code = hospital_codes[index % len(hospital_codes)]
        title_key = spec["title"].strip().casefold()
        if title_key in existing_by_hospital[hospital_code]:
            continue
        headers = {"Authorization": f"Bearer {researcher_tokens[hospital_code]}"}
        payload = {
            key: spec[key]
            for key in ("title", "brief_summary", "condition", "phase", "status")
        }
        payload["criteria"] = [
            {"criteria_type": "INCLUSION", "description": item}
            for item in spec["inclusion_criteria"]
        ] + [
            {"criteria_type": "EXCLUSION", "description": item}
            for item in spec["exclusion_criteria"]
        ]
        response = req_with_retry(
            client, "POST", f"{AI_BASE}/api/trials", headers=headers, json=payload
        )
        if response.status_code in (200, 201):
            existing_by_hospital[hospital_code].add(title_key)
            added_hospitals.add(hospital_code)
        else:
            print(
                f"  Synthetic trial create failed ({hospital_code}): "
                f"{response.status_code} {response.text[:160]}"
            )
    return added_hospitals


def ensure_trials_in_hospitals(client: httpx.Client, researcher_tokens: dict[str, str]) -> set[str]:
    added_hospitals = ensure_generated_trials(client, researcher_tokens)
    # 1. For HOSP001: upload any missing demo PDFs via the real /api/trials/upload pipeline!
    h1_headers = {"Authorization": f"Bearer {researcher_tokens['HOSP001']}"}
    existing_h1 = {
        t["title"].strip().lower()
        for t in client.get(f"{AI_BASE}/api/trials", headers=h1_headers).json()
    }
    print(f"HOSP001 currently has {len(existing_h1)} trials")

    pdf_checks = [
        ("trial_A_NCT02484404_osimertinib_demo.pdf", ["osimertinib", "flaura", "nct02484404"]),
        ("trial_B_KRAS_G12C_sotorasib_demo.pdf", ["sotorasib", "kras g12c"]),
        ("trial_C_PDL1_pembrolizumab_demo.pdf", ["pembrolizumab", "pd-l1"]),
        ("trial_D_ALK_alectinib_demo.pdf", ["alectinib"]),
        ("trial_E_HER2_trastuzumab_deruxtecan_demo.pdf", ["trastuzumab deruxtecan", "t-dxd"]),
        ("trial_F_TNBC_sacituzumab_demo.pdf", ["sacituzumab"]),
        ("trial_G_MSI_H_colorectal_nivolumab_demo.pdf", ["nivolumab"]),
        ("trial_H_BRAF_melanoma_dabrafenib_demo.pdf", ["dabrafenib"]),
        ("trial_I_BRCA_ovarian_olaparib_demo.pdf", ["olaparib"]),
        ("trial_J_mCRPC_prostate_lutetium_demo.pdf", ["lutetium", "psma-617", "177lu-psma"]),
        ("trial_K_CLL_zanubrutinib_demo.pdf", ["zanubrutinib"]),
        ("trial_L_T2DM_tirzepatide_cardiorenal_demo.pdf", ["cardiorenal outcomes", "gip/glp-1", "tirzepatide"]),
        ("trial_M_HTN_baxdrostat_demo.pdf", ["baxdrostat", "aldosterone synthase"]),
    ]

    for filename, hints in pdf_checks:
        already = any(any(h in title for h in hints) for title in existing_h1)
        if already:
            continue
        pdf_path = PDF_DIR / filename
        if not pdf_path.exists():
            print(f"  Missing PDF on disk: {pdf_path}")
            continue
        print(f"Uploading {filename} to HOSP001 via Celery pipeline...")
        if upload_pdf_and_wait(client, h1_headers, pdf_path):
            added_hospitals.add("HOSP001")
        time.sleep(13.0)  # respect 5/minute upload rate limit cleanly

    # 2. For secondary hospitals (HOSP002, FORTIS001, MAYO001): ensure multi-specialty trials with structured criteria
    from generate_demo_pdfs import TRIAL_SPECS

    all_structured_specs = BASE_ABC_TRIALS + TRIAL_SPECS
    for hosp_code in ("HOSP002", "FORTIS001", "MAYO001"):
        headers = {"Authorization": f"Bearer {researcher_tokens[hosp_code]}"}
        existing_titles = {
            t["title"].strip().lower()
            for t in client.get(f"{AI_BASE}/api/trials", headers=headers).json()
        }
        created_count = 0
        for spec in all_structured_specs:
            title_l = spec["title"].strip().lower()
            short_hint = spec["title"][:24].lower()
            if title_l in existing_titles or any(short_hint in et for et in existing_titles):
                continue
            criteria_payload = [
                {"criteria_type": "INCLUSION", "description": text} for text in spec["inclusion"]
            ] + [
                {"criteria_type": "EXCLUSION", "description": text} for text in spec["exclusion"]
            ]
            trial_payload = {
                "title": spec["title"],
                "brief_summary": spec.get("description") or f"{spec['title']} ({spec['condition']}) - Sponsor: {spec['sponsor']}.",
                "phase": spec["phase"],
                "status": spec.get("status", "RECRUITING"),
                "condition": spec["condition"],
                "criteria": criteria_payload,
            }
            r = req_with_retry(
                client,
                "POST",
                f"{AI_BASE}/api/trials",
                headers=headers,
                json=trial_payload,
            )
            if r.status_code in (200, 201):
                created_count += 1
                added_hospitals.add(hosp_code)
            else:
                print(f"  Create trial failed in {hosp_code} ({spec['title'][:30]}): {r.status_code} {r.text[:160]}")
        print(f"{hosp_code} trials ensured: {created_count} newly created (already had {len(existing_titles)})")
    return added_hospitals


def ensure_patients_and_matches(
    client: httpx.Client,
    clinician_tokens: dict[str, str],
    added_hospitals: set[str],
    run_evaluations: bool = True,
) -> None:
    for hosp_code, token in clinician_tokens.items():
        headers = {"Authorization": f"Bearer {token}"}
        existing_list = client.get(f"{AI_BASE}/api/patients", headers=headers).json()["patients"]
        by_mrn = {p["mrn"]: p for p in existing_list}

        target_patients = [p for p in PATIENTS_TO_ENSURE if p["hospital_code"] == hosp_code]
        for spec in target_patients:
            if spec["mrn"] in by_mrn:
                patient = by_mrn[spec["mrn"]]
            else:
                create_body = {
                    k: spec[k]
                    for k in ("mrn", "first_name", "last_name", "age", "gender", "diagnosis", "cancer_type", "stage", "phone", "email")
                }
                pr = req_with_retry(client, "POST", f"{AI_BASE}/api/patients", headers=headers, json=create_body)
                if pr.status_code not in (200, 201):
                    print(f"  Patient create failed {spec['mrn']}: {pr.status_code} {pr.text[:160]}")
                    continue
                patient = pr.json()
                by_mrn[spec["mrn"]] = patient

            pid = patient["id"]
            notes_resp = client.get(f"{AI_BASE}/api/patients/{pid}/notes", headers=headers)
            notes = notes_resp.json() if notes_resp.status_code == 200 else []
            existing_notes = {item.get("note", "") for item in notes}
            for note_text in spec.get("notes", [spec.get("note", "")]):
                if not note_text or note_text in existing_notes:
                    continue
                nr = req_with_retry(
                    client,
                    "POST",
                    f"{AI_BASE}/api/patients/{pid}/notes",
                    headers=headers,
                    json={"note": note_text},
                )
                if nr.status_code not in (200, 201):
                    print(f"  Note create failed {spec['mrn']}: {nr.status_code} {nr.text[:160]}")
                else:
                    existing_notes.add(note_text)
            desired_status = spec.get("status")
            if desired_status and patient.get("status") != desired_status:
                client.put(
                    f"{AI_BASE}/api/patients/{pid}",
                    headers=headers,
                    json={"status": desired_status},
                )

        if not run_evaluations:
            print(f"{hosp_code}: seeded patients and notes; skipped LLM-backed match evaluation.")
            continue

        # Evaluate matching for patients without matches or whenever new trials were added to this hospital
        refreshed = client.get(f"{AI_BASE}/api/patients", headers=headers).json()["patients"]
        force_reeval = hosp_code in added_hospitals
        print(f"{hosp_code}: evaluating matching for {len(refreshed)} patients (force={force_reeval})...")
        for p in refreshed:
            pid = p["id"]
            matches_r = client.get(f"{AI_BASE}/api/patients/{pid}/matches", headers=headers)
            existing_matches = matches_r.json() if matches_r.status_code == 200 else []
            if existing_matches and p.get("match_count", 0) > 0 and not force_reeval:
                continue
            if existing_matches and p.get("match_count", 0) > 0 and hosp_code == "HOSP001":
                continue
            notes_r = client.get(f"{AI_BASE}/api/patients/{pid}/notes", headers=headers)
            notes = notes_r.json() if notes_r.status_code == 200 else []
            if not notes:
                continue
            note_text = notes[0]["note"]
            if len(note_text) < 20:
                continue
            er = req_with_retry(
                client,
                "POST",
                f"{AI_BASE}/api/matching/evaluate",
                headers=headers,
                json={"patient_note": note_text, "limit": 30, "patient_id": pid},
                retry_429_sleep=18.0,
            )
            if er.status_code == 200:
                res = er.json().get("results", [])
                eligible_n = sum(1 for item in res if item.get("eligibility") == "Eligible")
                poss_n = sum(1 for item in res if item.get("eligibility") == "Possibly Eligible")
                print(
                    f"  Evaluated {p['mrn']} ({p['first_name']} {p['last_name']}): "
                    f"{len(res)} trials checked -> Eligible={eligible_n}, Possibly={poss_n}"
                )
            else:
                print(f"  Evaluate failed for {p['mrn']}: {er.status_code} {er.text[:180]}")
            time.sleep(3.5)  # stay comfortably under 20/min EVALUATE_RATE_LIMIT & Gemini RPM


def main() -> None:
    environment = _local_setting("ENVIRONMENT").strip().lower()
    if environment not in {"development", "dev", "testing"}:
        raise RuntimeError("Demo catalog seeding is allowed only in development or testing.")
    has_google_key = (
        False
        if os.getenv("MEDMATCH_SKIP_LLM", "").strip() == "1"
        else bool(_local_setting("GOOGLE_API_KEY").strip())
    )

    with httpx.Client(timeout=120.0) as client:
        try:
            sys_auth = login(client, SYSTEM_ADMIN_EMAIL, SYSTEM_ADMIN_PASSWORD)
        except LoginError as error:
            if error.status_code != 401:
                raise
            bootstrap_demo_admin()
            sys_auth = login(client, SYSTEM_ADMIN_EMAIL, SYSTEM_ADMIN_PASSWORD)

        sys_headers = {"Authorization": f"Bearer {sys_auth['accessToken']}"}
        ensure_demo_accounts(client, sys_headers)

        clinician_logins = {
            "HOSP001": 'demo-contact-002@example.com',
            "HOSP002": 'demo-contact-007@example.com',
            "FORTIS001": 'demo-contact-013@example.com',
            "MAYO001": 'demo-contact-018@example.com',
        }
        researcher_logins = {
            "HOSP001": 'demo-contact-004@example.com',
            "HOSP002": 'demo-contact-009@example.com',
            "FORTIS001": 'demo-contact-014@example.com',
            "MAYO001": 'demo-contact-019@example.com',
        }
        clinician_tokens = {
            code: login(client, email)["accessToken"]
            for code, email in clinician_logins.items()
        }
        researcher_tokens = {
            code: login(client, email)["accessToken"]
            for code, email in researcher_logins.items()
        }

        if has_google_key:
            added_hospitals = ensure_trials_in_hospitals(client, researcher_tokens)
        else:
            added_hospitals = ensure_generated_trials(client, researcher_tokens)
            print("GOOGLE_API_KEY is empty; skipped PDF extraction and eligibility evaluations.")
        ensure_patients_and_matches(
            client,
            clinician_tokens,
            added_hospitals,
            run_evaluations=has_google_key,
        )
        print("Demo catalog seeding complete!")


if __name__ == "__main__":
    main()
