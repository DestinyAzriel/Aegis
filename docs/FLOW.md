# AegisRecover Simple Mode Session Flow State Machine

**Date:** 2026-11-23  
**Status:** Canonical Flow Specification  
**Architecture:** Finite State Machine with Riverpod StateNotifier  

---

## 1. State Invariants & Definitions

The Simple Mode user session is modelled as a strict finite state machine (`SessionState`). Ad-hoc navigation and unguarded enum mutations are replaced by formal state transitions.

```
       ┌──────────┐
       │   Idle   │◄─────────────────────────────────────┐
       └────┬─────┘                                      │
            │ selectLocation(loc, cats)                  │
            ▼                                            │
   ┌─────────────────┐                                   │
   │ LocationChosen  │                                   │
   └────────┬────────┘                                   │
            │ startScan(recoveryId)                      │ cancelScan()
            ▼                                            │
     ┌─────────────┐                                     │
     │  Scanning   ├─────────────────────────────────────┤
     └──────┬──────┘                                     │
            │ scanComplete() / viewResults()             │
            ▼                                            │
   ┌──────────────────┐                                  │
   │   ScanComplete   │                                  │
   └────────┬─────────┘                                  │
            │ selectItems()                              │
            ▼                                            │
    ┌───────────────┐  backToScan()                      │
    │   Selecting   ├────────────────┐                   │
    └───────┬───────┘                │                   │
            │ startRestore()         ▼                   │
            │ (requires >= 1)   ┌─────────────┐          │
            ▼                   │  Scanning   │          │
   ┌─────────────────┐          └─────────────┘          │
   │   Recovering    │                                   │
   └────────┬────────┘                                   │
            │ restoreFinished(result)                    │
            ▼                                            │
     ┌────────────┐  startOver()                         │
     │    Done    ├──────────────────────────────────────┘
     └──────┬─────┘
            │ recoverMore()
            ▼
    ┌───────────────┐
    │   Selecting   │
    └───────────────┘
```

---

## 2. State Transition Matrix

| Current State | Target State | Trigger Method | Conditions / Prerequisites | Allowed? |
|---|---|---|---|---|
| `Idle` | `LocationChosen` | `selectLocation(loc, cats)` | `loc != null` and `cats.isNotEmpty` | **YES** |
| `Idle` | `Scanning` | `startScan(...)` | None | **FORBIDDEN** (Throws `StateError`) |
| `Idle` | `Selecting` | `openResults(...)` | None | **FORBIDDEN** (Throws `StateError`) |
| `Idle` | `Done` | `finishRestore(...)` | None | **FORBIDDEN** (Throws `StateError`) |
| `LocationChosen` | `Idle` | `clearLocation()` | User deselects location | **YES** |
| `LocationChosen` | `Scanning` | `startScan(recoveryId)` | `recoveryId.isNotEmpty` returned by `POST /api/recoveries` | **YES** |
| `LocationChosen` | `Scanning` | `startScan("")` | Empty recovery ID | **FORBIDDEN** (Throws `StateError`) |
| `LocationChosen` | `Recovering` | `startRestore(...)` | Pre-scan | **FORBIDDEN** (Throws `StateError`) |
| `Scanning` | `ScanComplete` | `markScanComplete(items)` | Backend reports `stage == 'completed'` | **YES** |
| `Scanning` | `Selecting` | `viewResults()` | User clicks "View results" while scanning | **YES** |
| `Scanning` | `Idle` | `cancelScan()` | User confirms cancel in dialog | **YES** |
| `Scanning` | `Done` | - | Skipping selection/restoration | **FORBIDDEN** (Throws `StateError`) |
| `ScanComplete` | `Selecting` | `proceedToSelection()` | Auto or user interaction | **YES** |
| `Selecting` | `Scanning` | `backToScan()` | Back button from results view | **YES** (preserves items & filters) |
| `Selecting` | `Recovering` | `startRestore(dest)` | `selectedItemIds.isNotEmpty` and destination validated | **YES** |
| `Selecting` | `Recovering` | `startRestore(dest)` | `selectedItemIds.isEmpty` | **FORBIDDEN** (Disabled button + `StateError`) |
| `Recovering` | `Done` | `finishRestore(response)` | Verified `RestoreResponse` from backend | **YES** |
| `Recovering` | `Done` | - | Optimistic navigation without API response | **FORBIDDEN** |
| `Done` | `Selecting` | `recoverMore()` | User clicks "Recover more" | **YES** |
| `Done` | `Idle` | `startOver()` | User clicks "Start new recovery" | **YES** |
| Any State | `Error` | `fail(message)` | Unrecoverable error | **YES** |
| `Error` | Previous State | `dismissError()` | User acknowledges error | **YES** |

---

## 3. UI Invariant Guards

1. **"Start scan" Button Guard:**
   - Disabled whenever `selectedLocation == null` OR `selectedCategories.isEmpty`.
   - Never transitions without awaiting `POST /api/recoveries` and receiving a 200 OK with non-empty `recovery_id`.
   - Network failure displays an error banner in-place; never falls back to fake scan progression.

2. **"Recover selected" Button Guard:**
   - Disabled whenever `selectedItemIds.isEmpty`.
   - Label explicitly states why: "Select the files you want to recover".
   - Shows file count and total size in tabular figures.

3. **Done Screen Integrity:**
   - `SessionDone` carries:
     - `totalRequested`: must be $\ge 1$.
     - `fullyRecovered`: count of intact files written.
     - `repairedCount`: count of partially damaged files written.
     - `failedCount`: count of files that could not be restored.
     - `reportPath`: absolute path to audit report.
   - "0 of 0 files recovered" is impossible by construction because `startRestore()` forbids zero selection.
   - Status badge:
     - `allOk`: Green check icon.
     - `someFailed`: Amber warning icon + breakdown list with error reasons.
     - `allFailed`: Red error icon + plain-language cause and next steps.
     - `cancelled`: Neutral indicator.

4. **Navigation & Step Strip:**
   - Step 1 (Choose location): Always navigable via Back or Step Strip.
   - Step 2 (Scan): Navigable back to Step 1 only after confirmation: "Stop the scan and go back? (Keep scanning / Stop and go back)".
   - Step 3 (Results): Back button returns to Scan view. Selection and filters are preserved.
   - Step 4 (Done): "Recover more" button navigates back to Step 3.
   - Keyboard Shortcuts:
     - `Alt+Left`: Trigger Back action.
     - `Esc`: Dismiss active dialogs (Cancel confirmation, Welcome dialog).


---

## 4. Professional Mode Navigation & Role Flow

Professional Mode (`ProShell` + `ProWorkspaceNotifier`) preserves the active session and case across `Simple | Professional` mode switches via `appModeProvider`:

1. **Tabs (`ProTab`):**
   - `Cases` (`ProCasesView`): Create, open, list, or archive forensic cases and inspect attached read-only evidence sources.
   - `Evidence` (`ProEvidenceView`): Lazy filesystem/unallocated tree + virtualised artifact table (Table / Gallery / Timeline switch) + 5-tab inspector (`Preview | Hex | Metadata | Strings | Provenance`).
   - `Live scan` (`ProLiveScanView`): Tiled LOD `SectorMapCanvas`, throughput chart, pipeline stage list, Pause/Resume/Stop controls, latest finds, and read-error strip.
   - `Timeline` (`ProTimelineView`): MACB (`$SI` / `$FN`) and USN event timeline with event-type filters and click-through to `Evidence` artifact inspection.
   - `Audit` (`ProAuditView`): Paged chain-of-custody table with signed checkpoint rows, live `Independent verification` checks, red `TAMPERED` alert banner, `Verify again`, `Export verifier bundle`, and `Export JSONL`.
   - `Reports` (`ProReportsView`): Template/section/format builder with live HTML preview and sandboxed PDF/HTML/CSV generation.
2. **Role Invariants (`ProRole`):**
   - **Examiner:** Full access to scan control, artifact restore, case creation, audit verification, and report generation.
   - **Auditor:** Read-only across `Evidence`, `Audit`, and `Reports` verification; mutating actions (scan, restore, case creation, report generation) are disabled with an explicit reason.
3. **Global Shortcuts:**
   - `Ctrl+K`: Command palette for switching tabs, toggling Simple/Professional mode, switching themes, and triggering verification.
   - `F1`: Keyboard shortcuts help overlay.
