# Reference Recovery Tool Comparison

**Status:** Framework ready — live Windows reference-tool benchmark on mounted VHDXs / owner USB media is `PENDING-needs-elevation` / `PENDING-needs-owner-hardware` (non-elevated automated environment).  
**Clean-Room Rule:** Zero code, signature definitions, binaries, UI, or assets from any third-party recovery tool are ever copied into AegisRecover. Comparisons operate strictly on output recovery directories produced independently against identical source media.

---

## Comparison Procedure

1. Create elevated Windows VHDX fixtures (or read-only raw USB image via `scripts/image_usb.ps1`):
   ```powershell
   # Elevated PowerShell (Administrator)
   powershell -ExecutionPolicy Bypass -File .\scripts\make_windows_fixtures.ps1
   ```
2. Recover the target fixture/drive with AegisRecover (Simple Mode Restore or `tests/real/test_windows_fixtures.py`) into `C:\Compare\Aegis\`.
3. Recover the same read-only disk/image with an independent reference tool (for example Windows File Recovery `winfr` or TestDisk/PhotoRec) into `C:\Compare\Ref\`.
4. Run the side-by-side SHA-256 comparison script:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\compare_with_reference.ps1 `
     -AegisDir "C:\Compare\Aegis" `
     -ReferenceDir "C:\Compare\Ref" `
     -GroundTruthManifest "tests\real\manifests\exfat_manifest.json"
   ```

---

## Miss Classification Taxonomy

When an item appears in **Reference only** (matched by SHA-256 + byte size + filename), `scripts/compare_with_reference.ps1` classifies the cause strictly:

| Classification | Meaning |
| --- | --- |
| `fragmented` | Data spans multiple non-contiguous clusters after deletion where chain pointers were cleared and header/carver lacks full extent map |
| `overwritten` | One or more data clusters were reallocated/overwritten by subsequent writes (`manifest.overwritten = true`) |
| `unsupported_format` | Deleted entry corrupted beyond recovery and file format lacks deep structural carver coverage |
| `parser_gap` | Valid metadata or unfragmented raw payload was recoverable on media and represents an Aegis parser/carver defect to fix |
| `existing_file_excluded_by_default` | Reference tool exported live un-deleted files that Aegis intentionally hides in deleted-only default mode |

---

## Latest Measured Comparison Runs

| Fixture / Target | Reference Tool | Recovered by Both (SHA-256) | Reference Only (by Class) | Aegis Only | Status |
| --- | --- | --- | --- | --- | --- |
| `fat32_512mb.vhdx` | Windows File Recovery / PhotoRec | Pending elevated VHDX build | — | — | `PENDING-needs-elevation` |
| `exfat_512mb.vhdx` | Windows File Recovery / PhotoRec | Pending elevated VHDX build | — | — | `PENDING-needs-elevation` |
| `ntfs_512mb.vhdx` | Windows File Recovery / PhotoRec | Pending elevated VHDX build | — | — | `PENDING-needs-elevation` |
| Owner Physical USB (`E:`) | Owner third-party reference tool | Pre-fix baseline: 0 deleted vs reference >0 (`media_1796195147147_ca12dabf.png`). Post-fix full rescan on owner hardware pending | — | — | `PENDING-needs-owner-hardware` |
