"""Generate 10 synthetic demonstration clinical trial protocol PDFs in data/demo/clinical_trials/.

Uses ReportLab for PDF synthesis and pdfminer.six for extraction verification so it runs
natively without AGPL dependencies. Every PDF is watermarked as synthetic demonstration data
with zero PHI.
"""

from pathlib import Path
from xml.sax.saxutils import escape

from pdfminer.high_level import extract_text as pdfminer_extract_text
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


OUTPUT_DIR = Path(__file__).resolve().parents[1] / "data" / "demo" / "clinical_trials"


TRIAL_SPECS = [
    {
        "filename": "trial_D_ALK_alectinib_demo.pdf",
        "trial_id": "DEMO-D (NCT03901122)",
        "title": "Phase III Alectinib Study in ALK-Positive Advanced Non-Small Cell Lung Cancer",
        "condition": "Stage IIIB/IV Non-Small Cell Lung Cancer (ALK Rearranged)",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "sponsor": "MedMatch Synthetic Thoracic Oncology Group",
        "intervention": "Alectinib 600 mg orally twice daily",
        "inclusion": [
            "Age >= 18 years at the time of informed consent.",
            "Histologically or cytologically confirmed Stage IIIB or Stage IV Non-Small Cell Lung Cancer (NSCLC).",
            "Documented ALK gene rearrangement confirmed by Ventana ALK (D5F3) IHC or FDA-approved FISH/NGS assay.",
            "ECOG performance status of 0, 1, or 2 with life expectancy >= 12 weeks.",
            "Adequate hematologic function: ANC >= 1.5 x 10^9/L, platelets >= 100 x 10^9/L, hemoglobin >= 9.0 g/dL.",
            "Adequate hepatic and renal function: AST and ALT <= 2.5 x ULN, total bilirubin <= 1.5 x ULN, CrCl >= 45 mL/min.",
            "Patients with asymptomatic, treated, or stable brain metastases are eligible.",
        ],
        "exclusion": [
            "Prior systemic treatment with an ALK tyrosine kinase inhibitor (alectinib, crizotinib, brigatinib, lorlatinib).",
            "Symptomatic or progressing CNS metastases requiring escalating corticosteroid doses.",
            "Concurrent EGFR exon 19 deletion or L858R sensitizing mutation without dual indication.",
            "Active interstitial lung disease (ILD) or Grade >= 2 pneumonitis.",
            "Pregnant or lactating female patients.",
        ],
    },
    {
        "filename": "trial_E_HER2_trastuzumab_deruxtecan_demo.pdf",
        "trial_id": "DEMO-E (NCT04492488)",
        "title": "Phase III Trastuzumab Deruxtecan (T-DXd) in HER2-Positive Metastatic Breast Cancer",
        "condition": "HER2-Positive Unresectable or Metastatic Breast Cancer",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "sponsor": "MedMatch Synthetic Breast Oncology Consortium",
        "intervention": "Trastuzumab deruxtecan 5.4 mg/kg IV every 3 weeks",
        "inclusion": [
            "Adults >= 18 years with pathologically documented unresectable or metastatic breast cancer.",
            "HER2-positive expression defined as IHC 3+ or IHC 2+ with ISH amplification.",
            "ECOG performance status 0 or 1.",
            "Left ventricular ejection fraction (LVEF) >= 50% within 28 days before enrollment.",
            "Prior progression on at least one taxane and trastuzumab-containing regimen in the metastatic setting.",
            "Adequate bone marrow and organ function: ANC >= 1.5 x 10^9/L, platelets >= 100 x 10^9/L, serum creatinine <= 1.5 x ULN.",
        ],
        "exclusion": [
            "History of non-infectious interstitial lung disease (ILD) / pneumonitis requiring steroids or active ILD at screening.",
            "Clinically active or untreated brain metastases or leptomeningeal disease.",
            "History of clinically significant cardiac arrhythmia, unstable angina, or myocardial infarction within 6 months.",
            "Active uncontrolled hepatitis B, hepatitis C, or HIV infection.",
        ],
    },
    {
        "filename": "trial_F_TNBC_sacituzumab_demo.pdf",
        "trial_id": "DEMO-F (NCT04639219)",
        "title": "Phase III Sacituzumab Govitecan vs Physician Choice in Metastatic Triple-Negative Breast Cancer",
        "condition": "Triple-Negative Breast Cancer (ER-/PR-/HER2-)",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "sponsor": "MedMatch Synthetic Breast Oncology Consortium",
        "intervention": "Sacituzumab govitecan 10 mg/kg IV on Days 1 and 8 of 21-day cycles",
        "inclusion": [
            "Female or male patients aged >= 18 years.",
            "Histologically confirmed metastatic Triple-Negative Breast Cancer (ER < 1%, PR < 1%, HER2 IHC 0/1+ or ISH negative).",
            "Refractory to or relapsed after >= 1 prior systemic chemotherapy regimen for advanced disease.",
            "Measurable disease per RECIST v1.1.",
            "ECOG performance status 0 or 1.",
            "Adequate organ function: hemoglobin >= 9.0 g/dL, ANC >= 1.5 x 10^9/L, platelets >= 100 x 10^9/L, bilirubin <= 1.5 x ULN.",
        ],
        "exclusion": [
            "Known Gilbert disease or homozygous UGT1A1*28 polymorphism with baseline hyperbilirubinemia.",
            "Active CNS metastases progressing after prior radiation therapy.",
            "Concurrent active second malignancy within the preceding 3 years.",
            "Active severe infection requiring systemic IV antibiotics within 14 days.",
        ],
    },
    {
        "filename": "trial_G_MSI_H_colorectal_nivolumab_demo.pdf",
        "trial_id": "DEMO-G (NCT04008030)",
        "title": "Phase III Nivolumab Plus Ipilimumab in MSI-H / dMMR Metastatic Colorectal Cancer",
        "condition": "MSI-H / dMMR Stage IV Colorectal Adenocarcinoma",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "sponsor": "MedMatch Synthetic GI Oncology Group",
        "intervention": "Nivolumab 240 mg IV q2w plus Ipilimumab 1 mg/kg IV q6w",
        "inclusion": [
            "Age >= 18 years with histologically confirmed unresectable or metastatic colorectal adenocarcinoma (Stage IV).",
            "Confirmed Microsatellite Instability-High (MSI-H) or Deficient Mismatch Repair (dMMR) status via PCR, IHC, or validated NGS.",
            "Measurable lesion per RECIST v1.1 on baseline CT or MRI.",
            "ECOG performance status 0 or 1.",
            "Adequate hepatic, renal, and hematologic laboratory parameters (ANC >= 1.5, platelets >= 100, eGFR >= 45 mL/min).",
        ],
        "exclusion": [
            "Prior treatment with an anti-PD-1, anti-PD-L1, or anti-CTLA-4 checkpoint inhibitor.",
            "Active autoimmune disease requiring systemic immunosuppression (> 10 mg/day prednisone equivalent) in past 14 days.",
            "Microsatellite-stable (MSS) or proficient mismatch repair (pMMR) tumor status.",
            "Untreated symptomatic brain or leptomeningeal metastases.",
        ],
    },
    {
        "filename": "trial_H_BRAF_melanoma_dabrafenib_demo.pdf",
        "trial_id": "DEMO-H (NCT03551626)",
        "title": "Phase II/III Dabrafenib and Trametinib Targeted Therapy in BRAF V600E Mutant Melanoma",
        "condition": "Stage IIIC/IV Cutaneous Melanoma (BRAF V600E Mutant)",
        "phase": "PHASE 2",
        "status": "RECRUITING",
        "sponsor": "MedMatch Synthetic Cutaneous Oncology Group",
        "intervention": "Dabrafenib 150 mg PO BID plus Trametinib 2 mg PO QD",
        "inclusion": [
            "Adult patients aged >= 18 years with histologically confirmed Stage IIIC unresectable or Stage IV metastatic melanoma.",
            "Confirmed BRAF V600E or V600K mutation by validated molecular diagnostic test.",
            "ECOG performance status 0, 1, or 2.",
            "Left ventricular ejection fraction (LVEF) >= 50% on screening echocardiogram.",
            "Adequate bone marrow, liver, and kidney function within 14 days of cycle 1 day 1.",
        ],
        "exclusion": [
            "Prior exposure to a BRAF inhibitor (vemurafenib, dabrafenib, encorafenib) or MEK inhibitor.",
            "Primary mucosal or uveal melanoma histology.",
            "History of retinal vein occlusion or central serous retinopathy.",
            "Uncontrolled arterial hypertension (>= 160/100 mmHg despite antihypertensive therapy).",
        ],
    },
    {
        "filename": "trial_I_BRCA_ovarian_olaparib_demo.pdf",
        "trial_id": "DEMO-I (NCT03981757)",
        "title": "Phase III Olaparib Maintenance Therapy in BRCA1/2-Mutated Advanced Ovarian Cancer",
        "condition": "High-Grade Serous Ovarian Cancer (BRCA1 or BRCA2 Mutant)",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "sponsor": "MedMatch Synthetic Gynecologic Oncology Network",
        "intervention": "Olaparib tablets 300 mg orally twice daily",
        "inclusion": [
            "Female patients aged >= 18 years.",
            "Histologically diagnosed FIGO Stage III or IV high-grade serous ovarian, fallopian tube, or primary peritoneal cancer.",
            "Documented deleterious germline or somatic BRCA1 or BRCA2 mutation.",
            "Complete or partial radiographic/CA-125 response following platinum-based doublet chemotherapy.",
            "Hemoglobin >= 10.0 g/dL (without transfusion in past 28 days), ANC >= 1.5, platelets >= 100, ECOG 0-1.",
        ],
        "exclusion": [
            "Prior treatment with any PARP inhibitor (olaparib, niraparib, rucaparib).",
            "History of myelodysplastic syndrome (MDS) or acute myeloid leukemia (AML).",
            "Persistent >= Grade 2 hematologic or non-hematologic toxicity from prior platinum chemotherapy.",
            "Inability to swallow oral tablet formulations or active bowel obstruction.",
        ],
    },
    {
        "filename": "trial_J_mCRPC_prostate_lutetium_demo.pdf",
        "trial_id": "DEMO-J (NCT04689828)",
        "title": "Phase III Lutetium-177 PSMA-617 Radioligand Therapy in PSMA-Positive mCRPC",
        "condition": "Metastatic Castration-Resistant Prostate Cancer (PSMA+)",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "sponsor": "MedMatch Synthetic Genitourinary Research Alliance",
        "intervention": "177Lu-PSMA-617 7.4 GBq IV every 6 weeks for up to 6 cycles",
        "inclusion": [
            "Male patients aged >= 18 years with histologically or cytologically confirmed adenocarcinoma of the prostate.",
            "Progressive metastatic castration-resistant prostate cancer (mCRPC) with castrate serum testosterone < 50 ng/dL.",
            "Positive 68Ga-PSMA-11 PET/CT scan demonstrating >= 1 PSMA-positive metastatic lesion and no PSMA-negative liver lesion >= 1 cm.",
            "Prior progression after at least one androgen receptor pathway inhibitor (abiraterone or enzalutamide) and one taxane chemotherapy.",
            "ECOG performance status 0-2 and eGFR >= 50 mL/min/1.73m2.",
        ],
        "exclusion": [
            "Bone scan superscan showing diffuse marrow replacement.",
            "Baseline myelosuppression: ANC < 1.5 x 10^9/L, platelets < 100 x 10^9/L, or hemoglobin < 9.0 g/dL.",
            "Concurrent symptomatic spinal cord compression.",
            "Prior systemic radionuclide therapy (Radium-223 or 177Lu-PSMA) within 6 months.",
        ],
    },
    {
        "filename": "trial_K_CLL_zanubrutinib_demo.pdf",
        "trial_id": "DEMO-K (NCT03734016)",
        "title": "Phase III Zanubrutinib Continuous BTK Inhibition in Relapsed/Refractory CLL",
        "condition": "Relapsed/Refractory Chronic Lymphocytic Leukemia (CLL/SLL)",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "sponsor": "MedMatch Synthetic Hematology Group",
        "intervention": "Zanubrutinib 160 mg orally twice daily",
        "inclusion": [
            "Adults aged >= 18 years with confirmed Chronic Lymphocytic Leukemia (CLL) or Small Lymphocytic Lymphoma (SLL) per iwCLL guidelines.",
            "Relapsed or refractory disease following >= 1 prior systemic therapy and meeting iwCLL criteria to initiate treatment.",
            "ECOG performance status 0, 1, or 2.",
            "Adequate renal and hepatic function: CrCl >= 30 mL/min, AST/ALT <= 2.5 x ULN.",
            "Platelets >= 50 x 10^9/L and ANC >= 0.75 x 10^9/L unless secondary to documented marrow infiltration.",
        ],
        "exclusion": [
            "Known Richter transformation to diffuse large B-cell lymphoma or active CNS lymphoma involvement.",
            "Requires ongoing therapeutic anticoagulation with warfarin or strong CYP3A inhibitors.",
            "Clinically significant uncontrolled atrial fibrillation or bleeding diathesis.",
            "History of severe stroke or intracranial hemorrhage within 6 months prior to randomization.",
        ],
    },
    {
        "filename": "trial_L_T2DM_tirzepatide_cardiorenal_demo.pdf",
        "trial_id": "DEMO-L (NCT04255433)",
        "title": "Phase III Cardiorenal Outcomes Trial in Type 2 Diabetes Mellitus",
        "condition": "Type 2 Diabetes Mellitus with ASCVD or Stage 2-3 CKD",
        "phase": "PHASE 3",
        "status": "RECRUITING",
        "sponsor": "MedMatch Synthetic Cardiometabolic Consortium",
        "intervention": "Investigational dual GIP/GLP-1 receptor agonist 10 mg SC weekly",
        "inclusion": [
            "Male or female adults aged 40 to 80 years inclusive.",
            "Established diagnosis of Type 2 Diabetes Mellitus for >= 12 months with HbA1c between 7.0% and 10.5%.",
            "Body Mass Index (BMI) >= 25.0 kg/m2 at screening.",
            "Documented atherosclerotic cardiovascular disease (coronary artery disease, prior MI, or PAD) OR Chronic Kidney Disease stage 2-3 (eGFR 30-89 mL/min/1.73m2).",
            "On stable oral glucose-lowering therapy (e.g., metformin or SGLT2 inhibitor) for >= 3 months.",
        ],
        "exclusion": [
            "Diagnosis of Type 1 Diabetes Mellitus or history of diabetic ketoacidosis within 6 months.",
            "Personal or family history of medullary thyroid carcinoma (MTC) or MEN2 syndrome.",
            "History of acute or chronic pancreatitis.",
            "End-stage renal disease (eGFR < 30 mL/min/1.73m2) or active proliferative diabetic retinopathy.",
        ],
    },
    {
        "filename": "trial_M_HTN_baxdrostat_demo.pdf",
        "trial_id": "DEMO-M (NCT05432198)",
        "title": "Phase II/III Aldosterone Synthase Inhibition in Treatment-Resistant Essential Hypertension",
        "condition": "Treatment-Resistant Essential Hypertension",
        "phase": "PHASE 2",
        "status": "RECRUITING",
        "sponsor": "MedMatch Synthetic Cardiovascular Network",
        "intervention": "Baxdrostat 2 mg orally once daily vs placebo",
        "inclusion": [
            "Adults aged 18 to 80 years with treatment-resistant essential hypertension.",
            "Mean seated systolic blood pressure (SBP) >= 140 mmHg and < 180 mmHg at screening despite stable regimen of >= 3 antihypertensive agents including a diuretic.",
            "Estimated glomerular filtration rate (eGFR) >= 45 mL/min/1.73m2.",
            "Screening serum potassium within 3.5 to 5.0 mEq/L.",
        ],
        "exclusion": [
            "Known secondary hypertension (renal artery stenosis, pheochromocytoma, Cushing syndrome).",
            "Serum potassium > 5.0 mEq/L or history of severe hyperkalemia.",
            "Myocardial infarction, unstable angina, stroke, or NYHA Class III-IV heart failure within 6 months.",
            "Pregnancy, lactation, or Type 1 Diabetes Mellitus.",
        ],
    },
]


def build_pdf(spec: dict, out_path: Path) -> None:
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        leftMargin=42,
        rightMargin=42,
        topMargin=42,
        bottomMargin=42,
    )
    base_style = getSampleStyleSheet()["Normal"]
    body_style = ParagraphStyle(
        "MedMatchDemoBody",
        parent=base_style,
        fontName="Helvetica",
        fontSize=10.5,
        leading=13.9,
        spaceAfter=4,
    )
    heading_style = ParagraphStyle(
        "MedMatchDemoHeading",
        parent=body_style,
        fontName="Helvetica-Bold",
        spaceBefore=6,
        spaceAfter=4,
    )

    story = [
        Paragraph(
            escape(
                "WARNING: SYNTHETIC DEMONSTRATION DOCUMENT - NOT AN OFFICIAL CLINICAL-TRIAL PROTOCOL"
            ),
            heading_style,
        ),
        Paragraph(escape(f"Trial Identifier: {spec['trial_id']}"), body_style),
        Paragraph(escape(f"Title: {spec['title']}"), body_style),
        Paragraph(escape(f"Target Condition: {spec['condition']}"), body_style),
        Paragraph(
            escape(f"Phase: {spec['phase']}    Status: {spec['status']}"),
            body_style,
        ),
        Paragraph(escape(f"Sponsor: {spec['sponsor']}"), body_style),
        Paragraph(
            escape(f"Investigational Intervention: {spec['intervention']}"),
            body_style,
        ),
        Spacer(1, 6),
        Paragraph("STUDY OVERVIEW", heading_style),
        Paragraph(
            escape(
                f"This synthetic clinical trial protocol evaluates {spec['intervention']} "
                f"in adult patients with {spec['condition']}."
            ),
            body_style,
        ),
        Paragraph(
            "Zero real patient records or protected health information (PHI) appear in this document.",
            body_style,
        ),
        Spacer(1, 6),
        Paragraph("INCLUSION CRITERIA", heading_style),
    ]
    for idx, item in enumerate(spec["inclusion"], start=1):
        story.append(Paragraph(escape(f"{idx}. {item}"), body_style))

    story.append(Spacer(1, 6))
    story.append(Paragraph("EXCLUSION CRITERIA", heading_style))
    for idx, item in enumerate(spec["exclusion"], start=1):
        story.append(Paragraph(escape(f"{idx}. {item}"), body_style))

    doc.build(story)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for spec in TRIAL_SPECS:
        out_path = OUTPUT_DIR / spec["filename"]
        build_pdf(spec, out_path)
        extracted = pdfminer_extract_text(str(out_path))
        assert "INCLUSION CRITERIA" in extracted and "EXCLUSION CRITERIA" in extracted
        print(f"Generated {out_path.name} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
