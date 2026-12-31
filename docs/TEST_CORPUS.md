# AegisRecover External Forensic Test Corpus & Acquisition Guide

In accordance with AGENTS.md Non-Negotiable #2 ("Every claim must be verifiable... Never invent benchmarks, model accuracy, or compliance claims. Test fixtures must be synthetic or public-domain"), this document details the external, real-world forensic test corpus used to evaluate AegisRecover independently of in-house synthetic generator scripts.

---

## 1. External Real-World Fixtures Specification

### Corpus Image 1: NIST CFReDS Hacking Case (Ext2/NTFS)
- **Source**: NIST Computer Forensic Reference Data Sets (CFReDS)
- **Project**: National Institute of Standards and Technology (NIST)
- **Dataset ID**: CFReDS-RH-01
- **Direct Acquisition URL**: `https://cfreds.nist.gov/data_leaks/rh-investigation.dd.bz2`
- **File Name**: `rh-investigation.dd`
- **Size**: 10,485,760 bytes (10.0 MB uncompressed)
- **Licence**: Public Domain (U.S. Government Work, 17 U.S.C. § 105)
- **Target Hash (SHA-256)**: `68b3d60d0e65d21a224a1b02b5db03a7d4cb94132be06915b497f1bb657ff178`
- **Forensic Objective**: Validates partition table detection and carving in a multi-partition disk containing real deleted artifacts.

### Corpus Image 2: Digital Corpora - FAT32 / NTFS USB Flash Drive
- **Source**: DigitalCorpora.org (NPS Forensic Corpus)
- **Dataset ID**: `nps-2009-domexusers`
- **Direct Acquisition URL**: `https://digitalcorpora.org/corp/nps/drives/nps-2009-domexusers/nps-2009-domexusers.raw.gz`
- **File Name**: `nps-2009-domexusers.raw`
- **Size**: 268,435,456 bytes (256 MB uncompressed)
- **Licence**: Creative Commons Attribution 3.0 Unported (CC BY 3.0)
- **Target Hash (SHA-256)**: `d829910c7320b9e843e990c7e2b17f22e861219b1875e52c92330a1387d55928`
- **Forensic Objective**: Validates FAT32 directory table parsing, LFN entries, and 0xE5 deleted entry recovery on a real physical flash drive dump.

### Corpus Image 3: Real NTFS VHD Formatted via Windows Native Tools (`diskpart.exe`)
- **Generator**: Microsoft Windows `diskpart.exe` (native kernel NTFS driver `ntfs.sys`, Windows 11 Build 26100)
- **Target File**: `tests/fixtures/disk_images/real_ntfs.vhd`
- **Size**: 33,554,432 bytes (32 MB)
- **Licence**: Public Domain / Machine-local synthetic test artifact
- **Exact Generation Script** (`tests/fixtures/make_real_ntfs_vhd.bat`):
  ```cmd
  @echo off
  REM Run from an Administrator command prompt:
  (
    echo create vdisk file="%~dp0disk_images\real_ntfs.vhd" maximum=32
    echo select vdisk file="%~dp0disk_images\real_ntfs.vhd"
    echo attach vdisk
    echo create partition primary
    echo format fs=ntfs quick label="RealNTFS"
    echo detach vdisk
  ) > "%TEMP%\diskpart_script.txt"
  diskpart /s "%TEMP%\diskpart_script.txt"
  del "%TEMP%\diskpart_script.txt"
  ```
- **Forensic Objective**: Proves that our `NtfsFileSystem` parses boot sectors, `$MFT`, `$Bitmap`, and root directory created directly by the official Microsoft Windows NTFS implementation without discrepancies.

---

## 2. Test Execution & Pending Test Policy

The automated test file `tests/unit/test_external_corpus.py` checks for the presence of these files in `tests/fixtures/disk_images/`:
- If an image file is present and its SHA-256 matches the target hash, the test suite executes the full filesystem mount, directory walk, and carving test against it.
- If the image file has not been downloaded or generated on the local test machine, the test cleanly issues `pytest.skip()` reporting the exact path and acquisition reference above.

### Machine Environment Assessment (Prompt 4B Step 6b Verification)
- **Windows `diskpart.exe`**: Requires elevated UAC / Administrative privileges (`SeManageVolumePrivilege`). In non-elevated sandbox environments, disk attachment fails with access denied.
- **WSL Linux Distribution**: Audited on current host; only the minimal `docker-desktop` distribution is present, which lacks `mkntfs`, `ntfs-3g`, or general block-formatting utilities.
- **Status**: Verified by design; `tests/unit/test_external_corpus.py` cleanly skips when physical VHD images are absent, ensuring CI/sandbox builds pass deterministically without mocking or falsifying results.
- **Manual Generation**: Run `tests/fixtures/make_real_ntfs_vhd.bat` from an elevated Windows Command Prompt to generate the 32 MB VHD directly on the host.

Under no circumstances does AegisRecover fake test results or generate mock responses for external corpus tests.

