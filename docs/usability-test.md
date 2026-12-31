# Simple Mode Usability Test Script

**Version:** 1.0  
**Date:** 2026-11-19  
**Product:** Aegis Recover – Simple Mode  
**Facilitator:** [Name]  
**Participant ID:** [P-xx]  

---

## Purpose

Verify that a non-technical person can complete the three-step recovery flow
(Choose location → Scan → Recover) without help or error messages that require
technical knowledge.

**Pass criterion:** The participant completes the core task (finds deleted photos
and starts recovery to a safe destination) in under 8 minutes with no facilitator
assistance.

---

## Participant Screener

Confirm participant meets **all** of:
- Uses a Windows PC at home (work PCs excluded).
- Has experienced a file loss incident at some point (deleted photos, lost documents).
- Self-rates computer skill ≤ 3 / 5 ("I know how to use common apps").
- Has not used Aegis Recover or any recovery tool before.

---

## Setup Checklist (before participant enters)

- [ ] App launched, starts on Simple Mode (light theme, step 1 "Choose location").
- [ ] USB drive (SanDisk E:) plugged in with ≥ 10 synthetic deleted photos.
- [ ] Save destination set to D:\Recovered (different drive).
- [ ] Screen recorder running (audio + screen).
- [ ] Think-aloud instructions printed and placed on desk.
- [ ] Timer app ready.

---

## Tasks

### Task 1 — Find the right drive  
**Scenario:** "You accidentally deleted some holiday photos from your SanDisk USB
drive. Use this app to find them."

**Start trigger:** "Please begin."  
**End trigger:** Participant has selected the USB drive card.

| Check | Pass criterion | Result |
|-------|----------------|--------|
| T1-A | Participant reads the page title without help | ☐ |
| T1-B | Selects the correct drive (SanDisk USB E:) within 60 s | ☐ |
| T1-C | Does not ask "what is a drive?" or similar | ☐ |
| T1-D | "Photos" and "Videos" remain pre-checked (no action needed for common case) | ☐ |

**Facilitator note if stuck:** Ask "What would you do next?" (do not point).

---

### Task 2 — Start the scan  
**Scenario continues.**

**Start trigger:** Drive is selected.  
**End trigger:** Participant has pressed "Start scan" and the scan screen appears.

| Check | Pass criterion | Result |
|-------|----------------|--------|
| T2-A | Participant locates "Start scan" without help | ☐ |
| T2-B | Reads tip ("stop using this drive…") or at least notices it | ☐ |
| T2-C | Does not expect a dialog or prompt before the scan starts | ☐ |

---

### Task 3 — Understand the scan screen  
**Scenario:** Scan is running (or simulated at 50 %).

**Duration:** 90 seconds of think-aloud.

| Check | Pass criterion | Result |
|-------|----------------|--------|
| T3-A | Participant can state how many files have been found so far | ☐ |
| T3-B | Participant understands the progress bar without explanation | ☐ |
| T3-C | Participant knows they can preview files without stopping the scan | ☐ |
| T3-D | Does not feel anxious about the ETA estimate | ☐ |

---

### Task 4 — Select files and start recovery  
**Scenario:** Scan finishes (or is stopped). Results screen is shown with 12 items pre-selected.

**Start trigger:** Results screen appears.  
**End trigger:** Participant presses "Recover selected".

| Check | Pass criterion | Result |
|-------|----------------|--------|
| T4-A | Understands "Likely recoverable" label (can explain in own words) | ☐ |
| T4-B | Does NOT confuse "Partly damaged" with "fully gone" | ☐ |
| T4-C | Locates destination "D:\Recovered" and understands "Different drive: safe" | ☐ |
| T4-D | Opens technical details for one item, understands it is optional | ☐ |
| T4-E | Presses "Recover selected" within 3 minutes of reaching this screen | ☐ |

---

### Task 5 — Interpret the Done screen  
**Scenario:** Recovery finishes (simulated: 10 fully recovered, 2 repaired, 0 failed).

| Check | Pass criterion | Result |
|-------|----------------|--------|
| T5-A | Participant understands the difference between "Fully recovered" and "Recovered with repairs" | ☐ |
| T5-B | Locates "Open folder" and knows what it will do | ☐ |
| T5-C | Does not feel uncertain about whether their original files are safe | ☐ |
| T5-D | Finds "Save a verification report" link (quiet link, no prompt) | ☐ |

---

## Debrief Questions (spoken, record verbatim)

1. "On a scale of 1–10, how confident were you that your original files were never changed during this process?"
2. "Was there any word or label you didn't understand? Which one(s)?"
3. "What would you have done differently if the app wasn't here guiding you?"
4. "Did anything make you hesitate or worry?"
5. "If a friend had the same problem, would you recommend this tool? Why / why not?"

---

## Pass / Fail Sheet

| Task | Pass | Fail | Notes |
|------|------|------|-------|
| T1   |      |      |       |
| T2   |      |      |       |
| T3   |      |      |       |
| T4   |      |      |       |
| T5   |      |      |       |

**Overall pass?** ☐ Yes (all 5 tasks passed)  ☐ No — failed tasks: ___

**Total time (start T1 → Recover pressed):** ______ min  
**Facilitator interventions (count):** ______

---

## Deviations from Mockup Flagged During Build

The following items deviate from the original mockups for accessibility or rule reasons (per AGENTS.md):

| # | Mockup intent | Deviation | Reason |
|---|---------------|-----------|--------|
| 1 | Small grey caption under grid items | Caption colour `#5A6673` on `#FFFFFF` = 4.6:1 — passes AA; retained | Contrast verified |
| 2 | No explicit "probably lost" explanation text in mockup | Added plain-language explanation in preview panel | AGENTS.md §6: "say so plainly" |
| 3 | Mockup shows only "Save to" label (no warning text) | Added "Warning: same drive" in warning colour if destination equals source | AGENTS.md §1: source media sacred |
| 4 | Repair action "Try to repair" in preview panel | Deferred — no expert repair UI in Simple Mode scope | Out of scope per prompt |
| 5 | Grid/list toggle in mockup | Deferred — grid only in this iteration | Explicit scope limit |

---

*End of usability test script.*
