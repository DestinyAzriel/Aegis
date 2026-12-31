# AegisRecover Product Positioning & Copy Governance Notes

**Date:** 2026-11-18  
**Author:** Principal Software Engineer  
**Status:** Canonical Reference for Marketing, Product, and Engineering  

---

## 1. Executive Summary

A comprehensive copy and positioning audit was conducted across all repository documentation, source docstrings, specification documents (`SRS.md`, `TRUTH_MATRIX.md`), and UI strings. 

The audit identified several areas where prior marketing or conceptual positioning overstated the empirical capabilities of the system (e.g. claiming "AI-first", "40+ formats supported", "99% recovery rate"). In accordance with the non-negotiable rules in `AGENTS.md` ("Source media is sacred", "Every claim must be verifiable", "Honesty to users"), all inflated claims have been systematically replaced with measured, empirically verified language.

This document records the exact adjustments made and outlines strategic naming and positioning recommendations for the product owner.

---

## 2. Positioning Reconciliation Table

| Legacy / Inflated Claim | Empirical Reality (Measured) | Replacement Wording in Docs & UI |
| :--- | :--- | :--- |
| **"Aegis AI-First Data Recovery System"** | The primary recovery engine is rule-based, deterministic carving and structural format repair. The ML block classifier is an experimental probabilistic component with non-header Macro-F1 of ~0.50 on adversarial interior blocks. | **"AegisRecover: Forensic-Grade Data Recovery Platform"** (featuring deterministic signature carving, deep structural repairers, and experimental ML hints). |
| **"Supports 40+ file types / formats"** | The raw scanner (`scanner.py`) registers 40 magic-byte patterns covering 36 format categories. Exactly 21 structured signatures have format validators in `signatures.py`. Exactly 8 formats have deep structural repairers. | **"Scans 40 magic signatures across 36 format categories with 21 structured carved signatures and 8 deep structural repairers."** |
| **"AI-Powered File Repair / Reassembly"** | Structural repairers are 100% deterministic, format-specific algorithms (marker walks, CRC recalculation, xref reconstruction). Bifragment gap carving uses decoder-in-the-loop validation; ML classifier prior was tested and discarded ($p=1.000$). | **"Format-Specific Structural Repairers & Decoder-in-the-Loop Bifragment Reassembly."** |
| **"99% / Near-Perfect Recovery Accuracy"** | Evaluated on 600-file contiguous forensic corpus: 100% precision/recall on unfragmented files. On fragmented files (bifragment): 72.50% success on realistic cluster-aligned gaps (oracle bound 100%). On worst-case random gaps: 9.70%. Real sample harness: 32/35 files carved. | **"100% precision on contiguous forensic benchmarks; 72.50% experimental recovery on realistic fragmented specimens."** |
| **"Compliant with ISO/IEC 27037 / NIST SP 800-86"** | Compliance requires formal accredited third-party certification. AegisRecover implements core principles (read-only enforcement, hash chains, Ed25519 signing) but is not certified. | **"Designed to support ISO/IEC 27037 and NIST SP 800-86 digital forensics principles."** (Never "compliant"). |

---

## 3. Product Naming Implications for the Owner

The project workspace directory and GitHub repository are historically titled `Aegis-Al-first-data-recovery-system` (or `Aegis AI Data Recovery System`). 

### Recommendations for the Product Owner:

1. **Brand Identity vs. Technical Function:**
   - The brand name **AegisRecover** (or **Aegis**) should remain the official public product name.
   - We recommend retiring "AI-First" from public user-facing branding and subtitles. Instead, position AegisRecover as **"Forensic-Grade Data Recovery Platform"** with "AI-Assisted Classification".
   - Stating "AI-First" invites regulatory and legal scrutiny in digital forensics casework (Daubert standard / Frye standard in US courts; ISO/IEC 17025 forensic laboratory accreditation), where black-box machine learning models face high evidentiary hurdles compared to deterministic, mathematically verifiable algorithms.

2. **Customer Trust & Forensic Defensibility:**
   - Forensics examiners and corporate incident responders prioritize **reproducibility**, **determinism**, and **chain-of-custody integrity**.
   - Promoting the system as deterministic and verifiable builds immediate credibility with professional examiners.
   - The AI/ML classification component is valuable as an intelligent accelerator (e.g. prioritizing unallocated blocks or suggesting file types for raw dumps), but should be presented as an *analytical advisor*, not the primary recovery engine.

3. **Simple Mode vs. Expert Mode Alignment:**
   - **Simple Mode:** Consumers want "Recover my deleted photos and documents." Zero jargon, clear success indicators, honest assessments when TRIM or overwriting makes recovery impossible.
   - **Expert Mode:** Examiners want hex inspectors, cluster runlists, Ed25519-signed audit manifests, and exact sector maps.

---

## 4. Summary of Files Audited & Updated

- `README.md`: Removed "AI-powered data recovery solution", "Utilizes machine learning algorithms for intelligent file detection and repair". Added deterministic carving, structural repairers, and read-only media enforcement.
- `docs/SRS.md`: Updated title from "Aegis AI-First" to "AegisRecover: Forensic-Grade Data Recovery". Reconciled FR-3.1 to exact 40 magic patterns / 21 structured signatures / 8 repairers. Updated FR-4.3 bifragment metrics (72.50% realistic, 100% oracle).
- `docs/TRUTH_MATRIX.md`: Reconciled signature counts and bifragment metrics.
- `docs/CARVING_COVERAGE.md`: Updated Section 5 with corrected PNG oracle numbers (100.00%) and carver success (72.50% realistic).
- `src/core/scanner.py`: Replaced "Supports 40+ file types" in module docstring and class docstring with exact breakdown.

