# Shanhe Ancient China Character Pack

This folder contains the project-specific character direction and implementation plan for 《山河守望》.

## Goals

- Reuse Ara's existing CC0 MakeHuman base mesh, morph targets, skin system, rig and animation/export pipeline.
- Add original ancient-Chinese character presets and garment/hair options without replacing the base human generator.
- Keep the source tool MIT-licensed and retain the upstream copyright/license notice.
- Keep third-party asset provenance explicit. Do not add an asset unless its license and source are recorded.

## Visual target

- Stylized 3D, grounded adult proportions (roughly 7–8 heads tall), slightly enlarged head, not chibi.
- Warm natural skin tones and readable facial features.
- Commoner / village soldier clothing inspired by historical Chinese cross-collar robes: right-over-left visual overlap, cloth belt, layered collar, loose sleeves and natural hem.
- Black hair with a practical tied-back topknot or short tied hair; no modern fades, cornrows or western hairstyles for these presets.
- Designed for a 2.5D elevated 45-degree isometric game camera and transparent sprite renders.

## Initial preset set

1. `shanhe_villager_male`: adult male villager, undyed linen robe, cloth belt, simple tied hair.
2. `shanhe_soldier_male`: adult male village guard, muted indigo/earth robe, reinforced outer layer, practical tied hair.
3. `shanhe_hero_male`: adult male village chief hero, cleaner layered robe, restrained trim, topknot.

## Implementation sequence

1. Map existing garment and hairstyle IDs to their actual mesh builders and parameter schema.
2. Add original preset definitions using only already-supported IDs as a safe first pass.
3. Add dedicated ancient-Chinese garment mesh builders (cross-collar overlap, broad natural sleeves, cloth belt and robe skirt panels) using the existing garment geometry utilities.
4. Add tied-hair/topknot geometry using the existing hair mesh conventions.
5. Add UI choices and tests only after the geometry APIs are verified.
6. Verify typecheck, character export, rig retention and animation compatibility.

## License and provenance

The upstream repository's root LICENSE states MIT for repository source and CC0 1.0 for the downloaded MakeHuman base mesh, targets, skins and proxies. This does not automatically license every external media or optional downloaded asset. Keep the upstream LICENSE and `scripts/ASSETS_LICENSE.txt`, and audit each additional asset before distribution.

## Non-goals

- Do not copy another game's character art, costume design, textures or animation.
- Do not replace the existing human body with primitive-sphere assemblies.
- Do not bundle GPL-only Blender add-on code into the game runtime.
