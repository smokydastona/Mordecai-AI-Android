# Mordecai AI — Upstream Pixel UI Research and Licensing

**Branch:** main  
**Baseline commit:** `39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`  
**Purpose:** Record inspected upstream references, applicable concepts, license boundaries, and safe reuse decisions for the Lantern & Iron pixel-art overhaul.

## Method

Each repository was inspected at its latest default-branch commit. The README, license, relevant implementation directories, example assets, and design documentation were read. Source-code licenses were separated from artwork, font, icon, and texture licenses. Assets with unknown or incompatible provenance were rejected.

## Inspected repositories

| # | Repository | Commit SHA | Default branch |
|---|------------|------------|----------------|
| 1 | Shattered Pixel Dungeon | `f04c9b092c9ebd8f7b2bb1e23fc67c30a39c3200` | master |
| 2 | Emberpath Idle | `f0262b76e593ef7e597ec45bed029e48e7de996a` | main |
| 3 | Pixel UI Fantasy Free | `1b321ac44c8e55f89ba9aeae92f7b4feff5c2df1` | main |
| 4 | RPGUI | `048859e6e1a73bd8f5615555609db098beba4e9c` | master |
| 5 | Pixelorama | `9d7d2427a1c8e96d2982795df99a01bd693c3f70` | master |
| 6 | Mindustry | `40da0047a1b78bd11d384ca5ea82e5722b84e0b5` | master |
| 7 | Papercade | `0423f3d9b0dae3d7e59e2c2fc4387fe9bed76fa6` | main |
| 8 | Arcanum UI | `b9decea7c0e3c154a4cd4c06c4fb07806805803d` | main |
| 9 | Pixelarticons | `c9ecc2da61afde85dbe539025e3d931c6152ad75` | master |
| 10 | NES.css | `b1cc9944aae3274461c747d7ad1cab31df45e78c` | develop |

## Comparison matrix

| Source | Feature | Applicable Mordecai surface | Technical adaptation | License | Asset provenance | Implementation status |
|--------|---------|-----------------------------|----------------------|---------|------------------|-----------------------|
| Shattered Pixel Dungeon | Inventory grids, HUD composition, touch navigation, pixel typography, status indicators, scalable interfaces, modal windows | Home dashboard, chat, models, inventory-like lists | Reimplement layout/interaction concepts independently in Compose; do not copy GPL source | GPLv3 (source `LICENSE.txt`) | Source code GPLv3; artwork uses a separate license from source code | Concepts only; no source or artwork copied |
| Emberpath Idle | Art-direction documentation, atlas generation, original asset workflows, nine-slice-like frames, atmospheric backgrounds, animation conventions | Avatar frames, panel borders, workshop backgrounds, loading indicators | Adapt Godot animation/atlas conventions to Android sprite sheets and Compose Canvas | Project source license; `ASSET_LICENSES.md` separates CC0 third-party art, project-authored art, and AI-generated project art | Third-party: CC0 1.0 (doomsphere charset, Sideview Fantasy); project-authored and AI-generated under project license | Concepts and workflow only; no third-party assets reused |
| Pixel UI Fantasy Free | `slices.json`, PNG frames, Godot theme definitions, button-state assets, progress bars, tabs, inventory slots, tooltips | Panels, buttons, progress bars, tabs, tooltips, nine-slice rendering | Adapt nine-slice metadata and button-state conventions to Compose pixel components | CC BY 4.0 (artwork) | Artwork by heyheythere; attribution required: "Pixel UI Fantasy Free by heyheythere - https://heyheythere.itch.io/pixel-ui-fantasy-free - CC BY 4.0" | Technical reference only; no CC BY artwork imported without separate attribution decision |
| RPGUI | Themed inputs, windows, buttons, progress bars, notification styling | Web dashboard, settings panels, dialogs | Adapt CSS class theming architecture to Mordecai web theme tokens | zlib | Default theme uses public-domain graphics by Buch (opengameart.org/users/buch) | Concepts only for web surfaces |
| Pixelorama | Reproducible pixel-editing workflows, palette management, sprite animation authoring, layers, exported image atlases | Asset production pipeline, avatar sprite sheets | Treat as art-production tool, not Android runtime dependency | MIT (software) | Orama Interactive and contributors | Tooling reference only; no runtime dependency added |
| Mindustry | Dense mobile interface layout, technical status visualizations, navigation, compact buttons, responsive HUD | Coding workspace, terminal, diagnostics, devices/Hive | Adapt dense HUD and status visualization concepts to Compose; do not transplant game rendering infrastructure | GPLv3 | Source GPLv3 | Concepts only; no source or rendering infrastructure copied |
| Papercade | Design tokens, character-oriented page composition, dialogue elements, progress indicators, hand-drawn/pixel combinations | Onboarding, chat, history, model cards | Adapt token-driven theming and character-oriented layout to Compose and web | MIT (code), CC BY 4.0 (art), OFL (fonts) | Code MIT; art CC BY 4.0; fonts OFL | Token and layout concepts only; no art imported |
| Arcanum UI | Surface tokens, semantic status tokens, border treatments, typography, dark fantasy components, responsive behavior, font-scale accessibility | All Compose screens and web dashboard | Adapt CSS custom-property token model and accessibility font scale to Compose tokens and MordePi CLI | MIT (code), SIL OFL 1.1 (bundled fonts) | Arcanum 2D RPG; fonts under SIL OFL 1.1 | Token architecture and a11y font-scale concept adapted |
| Pixelarticons | MIT-licensed free icon set, 1036 icons on strict 24×24 grid, SVG paths, no anti-aliasing | Navigation, dialogs, notifications, settings, overlays | Curate Mordecai icon catalog from free icons; custom-design missing icons | MIT (free set) | Gerrit Halfmann; free set MIT; premium icons NOT covered | Safe to reuse free icons with MIT attribution |
| NES.css | Pixel-border construction, focus states, buttons, inputs, notification panels, accessibility | Web dashboard, settings, notifications | Prefer original Mordecai-branded web theme over wholesale NES.css defaults | MIT (code), CC (docs) | B.C.Rikko; current default branch is `develop`, HEAD `b1cc9944...` | Border/focus concepts only; no wholesale default application |

## License decisions

- **Rejected for direct copying:** Shattered Pixel Dungeon (GPLv3 source), Mindustry (GPLv3). Concepts may be reimplemented independently; no source or artwork copied.
- **Rejected for direct artwork import:** Pixel UI Fantasy Free (CC BY 4.0 artwork) — used as a nine-slice technical reference only. Any future import would require the exact CC BY 4.0 attribution line and separate approval.
- **Approved for concept/reference use:** Emberpath Idle (workflow and animation conventions), Pixelorama (art production tool), RPGUI (web theming architecture), Papercade (token model), Arcanum UI (token and a11y architecture), NES.css (border/focus concepts).
- **Approved for reuse:** Pixelarticons free set (MIT) — only the 1036 free icons; premium icons excluded. Papercade bundled fonts (SIL OFL 1.1) may be considered for typography with OFL compliance.

## Upstream objectives notes

### Shattered Pixel Dungeon
Investigated inventory grids, HUD composition, touch navigation, pixel typography, status indicators, scalable interfaces, and modal windows. Used primarily as a source of interaction and layout techniques. No GPL source copied.

### Emberpath Idle
Investigated art-direction documentation (`ART_DIRECTION.md`), atlas generation, original asset workflows, nine-slice-like frames, atmospheric backgrounds, and animation conventions. Separated licensed third-party art (CC0 doomsphere and Sideview Fantasy) from project-authored and AI-generated work per `ASSET_LICENSES.md`.

### Pixel UI Fantasy Free
Investigated `slices.json`, PNG frames, Godot theme definitions, button-state assets, progress bars, tabs, inventory slots, and tooltips. Nine-slice conventions are an important technical reference. Actual artwork reuse requires CC BY 4.0 attribution and is not adopted here without a separate decision.

### RPGUI
Investigated themed inputs, windows, buttons, progress bars, and notification styling. Architecture used as inspiration for Mordecai web-based surfaces.

### Pixelorama
Investigated reproducible pixel-editing workflows, palette management, sprite animation authoring, layers, and exported image atlases. Treated as an art-production tool, not an Android runtime dependency.

### Mindustry
Investigated dense mobile interface layout, technical status visualizations, navigation, compact buttons, and responsive HUD concepts. No game rendering infrastructure transplanted into Compose.

### Papercade
Investigated design tokens, character-oriented page composition, dialogue elements, progress indicators, and hand-drawn/pixel visual combinations. Distinguished MIT code from CC BY 4.0 graphics and OFL fonts.

### Arcanum UI
Investigated reusable surface tokens, semantic status tokens, border treatments, typography, dark fantasy components, and responsive behavior. Applied relevant ideas to Compose and web interfaces, including the independent accessibility font scale.

### Pixelarticons
Investigated the MIT-licensed free icon set. Creating a curated Mordecai icon catalog from verified free icons. Premium icons explicitly excluded.

### NES.css
Investigated pixel-border construction, focus states, buttons, inputs, notification panels, and accessibility. Preferring an original Mordecai-branded web theme over wholesale application of NES.css defaults.

## Provenance record

Full asset provenance is maintained in `docs/design/ASSET_PROVENANCE.md`. Every imported or adapted asset must carry origin, author, license, source path, SHA-256, modification history, and intended use.

## Implementation status

No upstream source code or artwork has been copied into Mordecai. This document is a reference baseline for Phase 2 (design system) and Phase 4 (icon and asset overhaul). **Phase 1 status:** Complete — all ten upstream repositories inspected at current default-branch SHAs; license and provenance matrix recorded.
