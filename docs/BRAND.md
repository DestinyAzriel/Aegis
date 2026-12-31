# Aegis Recover Brand Identity ("Cut A, floating bar")

Single-colour geometric brand mark for **Aegis Recover**.

## 1. Geometry (`viewBox="4 7 56 54"`)
Two filled shapes only — **no strokes, no clip paths, no second colour**:

- **Body:** `M6.875 58L23.53 12.59L39.38 9.62L57.125 58H46.474L32 18.53L17.526 58Z`
- **Floating Bar (> 24 px):** `M25 41H39V47H25Z`
- **Small-size Floating Bar (<= 24 px and 16 px icon frame):** `M27 40H37V47H27Z` (wider gaps to prevent anti-aliased bleed)

## 2. Colours (Single Colour Only)
| Context | Hex | Usage |
|---|---|---|
| Light backgrounds | `#16293F` | Primary ink on `#FFFFFF` / `#F3F5F8` |
| Dark backgrounds | `#EEF3FA` | Primary ink on `#12161C` / `#16293F` |
| Mono / Print / Stamps | Single ink | Same artwork rendered in one ink colour |

## 3. Lockups & Placement
- **App header:** `24–28 px` mark + `"Aegis Recover"` (`15 px` SemiBold, `10–12 px` gap), vertically centred, left-aligned to page margin.
- **Horizontal lockup:** Mark + `"Aegis"` (`IBM Plex Sans` 600, `-0.01em`, ~`0.55 ×` mark height) + `"DATA RECOVERY"` (`IBM Plex Sans` 500, `+0.3em`, muted). Exported SVGs outline text paths.
- **Splash screen:** Mark centred inside the circular light disc (`85 px` inside `154 px` disc, ~`55%` of disc diameter).
- **App icon:** Rounded square (`22%` corner radius), `#16293F` fill, `#EEF3FA` mark at `56%` of icon height, optically centred. Windows `app_icon.ico` contains `16, 24, 32, 48, 64, 128, 256 px` frames (small-size bar for `16` and `24`).

## 4. Clear Space & Misuse Rules
- **Clear space:** `2 ×` bar height (~`12` viewBox units) on all sides.
- **Minimum size:** `16 px`.
- **Do NOT:**
  - Add green or any second colour to the mark.
  - Connect the floating crossbar to the A legs.
  - Stretch, rotate, outline, or add drop shadows / gradients.
  - Place `#16293F` navy on dark navy backgrounds.
