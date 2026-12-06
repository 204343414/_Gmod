# Electro Twister PAC3 blockout v0.1

A deliberately rough, program-generated GMod/PAC3 visual prototype for the battery-powered fantasy launcher. The confirmed visual design is **four spring limbs**, a **half-cut U-channel guide with a visible rifling spiral**, a **matching helical tungsten rod**, and a **2S 18650 visual power cartridge**.

## PAC3 files

- `pac3_electro_twister_v0_1_static.txt` — static assembly for checking the silhouette and hand attachment.
- `pac3_electro_twister_v0_1_auto_demo.txt` — same blockout plus time-based PAC proxies: a 14.1 HU carriage pull-back/hold/release, a short rod feed with pitch-matched twist, spinning visual rotor, pulsing battery indicator, and a tiny `spine 1` recoil pulse plus subtle prop kick. It is an always-running visual demo, not a weapon firing loop or manual reload animation.
- `concept.svg` — side-view layout sketch.
- `build_electro_twister.py` — regenerates the OBJ meshes, PAC3 outfits and sketch.
- `manifest.json` — generated part/mesh summary.

The PAC files point to the expected public GitHub/jsDelivr path. They can be loaded once this folder (including `assets/*.obj`) has been copied into that repo and committed to the referenced branch. **This workspace has not pushed or published it yet.** If hosting elsewhere, change the model URLs in the builder's `--url-prefix` and update the import URL below.

```text
pac_load_url "https://cdn.jsdelivr.net/gh/204343414/_Gmod@main/weapons/electro_twister/pac3_electro_twister_v0_1_auto_demo.txt"
pac_wear_parts
```

The PAC3 blockout is attached to `right hand` with a first-pass transform shared by every mesh. If it is offset or rotated on your playermodel, adjust the attachment transform and send me a screenshot; this has not been in-game alignment tested.

## Geometry notes

- Local model axes: `+X` along the guide, `+Y` sideways, `+Z` up.
- The open guide and rod use a matching **1.35 HU visual helix pitch**. The spiral is decorative; PAC3 does not simulate rifling, contact or ballistics.
- The battery geometry is an original low-poly procedural approximation based on the published envelope of an unbranded 2S 18650 pack (41 x 21.5 x 65.4 mm). The reference page is CC0/public domain and allows redistribution: [Innerscene 2S 18650 pack layout](https://www.innerscene.com/tools/library/3d-parts/2s-18650-pack-layout-33a77bb3). No source mesh, cell brand label, circuitry, or real battery wiring is included here.
- All OBJ parts are simple untextured placeholders so the silhouette and component separation can be reviewed before an art pass.

## Scope and limitations

- Purely visual PAC3 assets; **no SWEP, projectile spawning, hit/damage, real electrical design, or real-world weapon construction guidance**.
- The auto-demo is a repeating `timeex()` proxy cycle so it is easy to inspect. It is not tied to an attack input; a later PAC-only pass can gate it on a button/event if desired.
- No human manual-cocking/reload animation is included, by design; the only player-bone motion is a small `spine 1` pitch pulse (1.2 degrees at peak) during the visual cycle.
- The `spine 1` alias and right-hand mount can vary by playermodel and need an in-game check.
- No GMod runtime test has been performed in this workspace. The PAC table, proxy UID references, OBJ face indices and local mesh paths are statically checked only.

## Regenerate

```bash
python3 build_electro_twister.py --out-dir . --url-prefix "https://cdn.jsdelivr.net/gh/204343414/_Gmod@main/weapons/electro_twister/assets"
```
