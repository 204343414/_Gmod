# Electro Twister PAC3 blockout v0.2

A visual-only PAC3 update of the published v0.1 blockout. This pass adds a two-handed rifle holdtype mapping, a free brushed-steel texture, a kinematic preflight page, and a spring assembly whose compressed end is mathematically tied to the moving carriage.

## PAC3 outfits

- `pac3_electro_twister_v0_2_static.txt` — static assembly and two-hand holdtype.
- `pac3_electro_twister_v0_2_auto_demo.txt` — same assembly plus the repeating visual carriage, spring, bolt-feed, rotor, status-light and small spine-recoil proxies.
- Load the auto demo:

```text
pac_load_url "https://cdn.jsdelivr.net/gh/204343414/_Gmod@cca615a0c2099fda108bf8dca9548a1dd4806535/weapons/electro_twister/pac3_electro_twister_v0_2_auto_demo.txt"
pac_wear_parts
```

The OBJ URLs inside both outfits are pinned to the asset commit shown by `--url-prefix`; `ForceObjUrl = true` is set on every `model2`. PAC3 file links are pinned to the separate outfit commit above. Don't replace these refs with `@main`.

## Two-hand grip

The weapon remains attached at the existing `right hand` PAC3 mount so v0.1 placement is not reset without an in-game reference. The rear grip target is at local X 1.65 HU; the front support is at X 12.00 HU (10.35 HU separation). A PAC3 `holdtype` maps the usual AR2 two-handed sequences (`idle_ar2`, `walk_ar2`, `run_ar2`, crouch / attack / reload family) so a compatible playermodel uses a two-hand pose. Custom playermodels may name or omit these sequences differently; validate on the target model and tune the mount/pose if needed. PAC3 does not provide reliable cross-model hand IK for these OBJ parts, so the web page visualizes targets but does not claim a game-tested hand lock.

## Spring / carriage linkage

Weapon-local +X points down the guide toward the nose. The four spring paths share one rail datum:

- Fixed spring anchor: **X = 5.25 HU**.
- Ready carriage center: **X = 19.35 HU**.
- Drawn/locked carriage center: **X = 7.80 HU** (11.55 HU pullback).
- Spring rest length: **14.10 HU**; minimum visual X scale: **0.180851**.
- PAC3 drives carriage Position and spring Scale from the same `timeex()` load envelope. Because model scaling is around the OBJ origin, the spring part's Position also shifts by `anchor_x * (1 - scale_x)`. That keeps the rear spring anchor fixed while the front collars arrive exactly at the carriage endpoint.
- At the drawn pose, the pusher face to rod-base gap is 0.12 HU. The 0.72 HU rod feed and 1.35 HU decorative helix spin remain visual proxies only; no collision, firing or damage is implemented.

`studio/index.html` is an interactive, local web preflight: adjust pullback, bolt feed, front grip and cycle time; inspect side/top views and live values. Run it with:

```bash
python3 -m http.server 4173 --bind 0.0.0.0 --directory .
```

Then open `/studio/`. `studio/verify_kinematics.py` samples the entire 3.2-second cycle and asserts spring-anchor/carriage endpoint alignment, locked pusher gap and grip separation. These are geometric/offline checks, not GMod runtime checks.

## Metal texture and licensing

`assets/textures/` contains the ambientCG Metal 009 1K Color, NormalGL and Roughness maps, plus a PNG conversion of the Color map used by PAC3. The PAC3 `material_3d` children apply the Color map and Source phong/environment reflection. The normal and roughness maps are included as source PBR data; their channels are not wired as PAC3 bump/roughness because compatibility depends on the Source material path. ambientCG assets are CC0 1.0 Universal: <https://ambientcg.com/view?id=Metal009> and <https://docs.ambientcg.com/license/>.

## Regenerate and validate

```bash
python3 build_electro_twister.py --out-dir . --url-prefix "https://cdn.jsdelivr.net/gh/204343414/_Gmod@cbf276588ad148e9e2a0a1cd851cb022aa680368/weapons/electro_twister/assets" --readme-commit "cca615a0c2099fda108bf8dca9548a1dd4806535"
python3 studio/verify_kinematics.py
python3 validate_electro_twister.py
```

The battery shell remains an unbranded visual approximation using the published CC0 envelope from [Innerscene 2S 18650 pack layout](https://www.innerscene.com/tools/library/3d-parts/2s-18650-pack-layout-33a77bb3). All other geometry is procedurally generated. No source battery mesh or real wiring is included.

## Scope and limitations

- PAC3 visual asset only: no SWEP, projectile spawning, hit/damage, real electrical design or real-world weapon construction guidance.
- The auto-demo repeats on `timeex()` and is not tied to an attack input or gameplay state.
- No GMod runtime test has been performed here. Offline checks do not verify PAC3 parsing, jsDelivr fetch in-game, target playermodel sequence names, hand alignment, proxy evaluation or rendered material appearance. Please test the outfit in GMod/PAC3 before treating it as game-validated.
