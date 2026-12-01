# Unreal Engine 5 port

The Unreal project lives in `Documents/Unreal Projects/Reclaimed` (UE 5.8, Blueprint-only, built on the
First Person template). The city is the same baked world as the Godot game, converted by these tools.

| Step | Command | What it does |
| --- | --- | --- |
| 1 | `node tools/ue/export_ue.mjs` | Converts `game/level` into `ue_export/`: meshes (vertex colours copied into UV2/UV3), instance transforms in Unreal space, material definitions, colliders, markers, sun presets |
| 2 | `python tools/ue/uerun.py tools/ue/ue_import.py all` | Inside the running editor: imports textures, builds the master materials (Custom HLSL ports of the Godot shaders in `tools/ue/hlsl/`), material instances and Nanite meshes |
| 3 | `python tools/ue/uerun.py tools/ue/ue_build_level.py all` | Builds `/Game/Reclaimed/Maps/City`: architecture, instanced props / plants / trees / grass, hidden box colliders, sun + sky atmosphere + height fog + clouds, Lumen post process, player start |
| 3b | `python tools/ue/fetch_hires.py`, then re-run steps 1–3 | 4K / 2K Poly Haven scans (architecture, ground, plants, props) replace the 1K Godot textures |
| 3c | `python tools/ue/clutter.py`, then `uerun.py tools/ue/ue_clutter.py all` | ~340 CC0 scanned junk / dumped-furniture props scattered around the trash placements, with collision |
| 3d | `blender --background --python tools/ue/vehicles_blender.py -- ue_export/vehicles`, then steps 1–3 | Modelled van, box truck and bus with burnt-out wreck variants (half of each placement becomes a wreck) |
| 4 | `python tools/ue/shots.py` | Renders review screenshots from the cinematic camera angles into `screenshots/ue/` |

`uerun.py` talks to the editor through the Python plugin's remote execution (enabled in the project config),
so the editor must be open. Coordinates: glTF / Godot `(x, y, z)` metres become Unreal `(x, z, y) * 100` cm.

Master materials (`/Game/Reclaimed/Materials`): `M_Weathered` (architecture + props: rain streaks, grime, moss,
wet bands, car paint), `M_Glass` (interior-mapped windows), `M_Ground` (overgrown asphalt with puddles), `M_Water`,
`M_Foliage` / `M_Bark` / `M_Grass` (wind), `M_Marking`, `M_Litter`, `M_Cage`, `M_PropGlass`, `M_Unlit`.

## Gameplay

`BP_GameDirector` (placed in the City map) runs the game, written through the Unreal MCP Blueprint DSL:
find the 4 fuel cans → fuel the relay generator → broadcast on the radio → the camera cranes up over
the canal and the "Signal sent" screen shows time and distance; press E to keep exploring. Interaction
is look-at + distance (E key), like the Godot version. `WBP_HUD` shows the objective, distance to the
next target, the interaction prompt, fading toasts and the ending. Footsteps and birdsong are played
by the director; wind, leaves, rumble and canal water are AmbientSound actors.
`uerun.py tools/ue/ue_gameplay.py all` imports the sounds and places cans, generator, radio, lights,
ending camera, ambience and the director. `tools/ue/pie_test.py` plays the chain inside a PIE session.
`WBP_Menu` is the main / pause menu (Tab or Esc): time of day (golden hour, bright afternoon, misty
morning), graphics quality, fullscreen, field of view, volume, quit. The director also handles sprint with
stamina (Shift, HUD bar), the flashlight (F) and grass-vs-hard footsteps from a 100×100 grid baked from the
Godot overgrowth map (`uerun.py tools/ue/ue_gameplay.py extras`).

Movement and camera: V toggles first / third person (`ThirdPersonCam`, `bp/tp_fns.py`); the body is the template
mannequin until a new character arrives (the warrior was removed on 2026-10-26). Left click swings (`Melee`, sound + `MeleeHit` for the dogs to
come). SPACE jumps, or climbs over waist-to-chest-high obstacles in front of the
player (`TryMantle` / `UpdateMantle`). The menu's time of day has a Night option: moonlight, darker fog, night
ambience and owls, and the flashlight switches on by itself. Footsteps pick water splashes in puddles
(`puddlegrid.json`) and the canal, grass on overgrown cells, and concrete everywhere else.

Sound: `python tools/ue/process_audio.py` builds every WAV in `ue_export/audio` from CC0 Freesound recordings
in `raw-assets/freesound` (footsteps sliced from real takes, seamless ambience loops, generator, radio, owls).

## Expansion, interiors and survival

- Walk-in buildings (`tools/citygen/src/world/interiors.js`): about a quarter of the buildings in the explorable
  city have floor slabs, a scissor stair core to the roof, rooms with doorways, scanned Poly Haven furniture,
  broken-out windows (masked shard atlas) and box/OBB collision with gaps at doors and balcony doors. The tower
  just east of the avenue at z 72–91 (Godot) is the climbable skyscraper (~128 m).
- Districts (`tools/citygen/src/world/districts.js`, layout in `layout.js`): overgrown park with pond, playground
  and collapsed glasshouse (west), flooded harbour with container quay, gantry cranes, sunken boats and a drowned
  street (east), industrial zone with halls, warehouses, chimney, water tower and rail yard (south), and a
  subway line under the avenue with two stations (stairs on the sidewalks).
- Canal: concrete steps down to the water, drain outfalls, flanged rusty pipes you can walk on, reeds, lily pads,
  floating rubbish, murky water (`hlsl/water.hlsl`), collision for the walls/bed, invisible walls round the map.
- Crouch: C toggles, Left Ctrl holds.
- Survival (BP sources in `tools/ue/bp/survival_*.py`, Unreal side `ue_gameplay.py survival`): health, hunger,
  thirst and flashlight battery bars; 4,000+ searchable furniture / containers / boxcars (E); backpack (I) with
  number keys to eat, drink, bandage, fit batteries and craft (bandage, water filter, metal pipe, base kit); B sets
  up a base (bedroll + crate) where you can sleep until morning and respawn if you black out.
- Incremental import after a re-bake: `uerun.py tools/ue/ue_update.py <changed static_XX.glb ...>`, then
  `ue_build_level.py statics|instances|colliders`, `ue_gameplay.py place|extras|survival`, and
  `python tools/ue/make_grids.py` for the footstep grids. Rebuild materials only on `/Engine/Maps/Entry`.

The explorable city spans about 980 × 610 m: the old centre with its ring road and southern districts, plus the park, harbour, industrial zone and subway. Every
side of a building gets windows; only small sheds keep blank walls.

### Lighting and look notes (from the play-through)
- Dark, low-albedo assets (the old warrior atlas, the rat scan, the bins) turn pale grey under Unreal's default
  Specular 0.5 / roughness 0.5, because they mirror the bright overcast sky. Give them low specular and high
  roughness: `M_Rat` is matte, the bins get RoughMul 1.5 (`export_ue.mjs`).
- Lumen gives the big merged building meshes almost no bounce light inside, so closed rooms were pitch black at
  noon. The PostProcess volume sets `lumen_skylight_leaking` to 0.1 (`ue_build_level.py`). The Lumen surface
  cache atlas is 8192 (`Config/DefaultEngine.ini`).
- Rats: `ue_gameplay.py animals` builds `M_Rat` on the Entry map and scales the 15 cm scan up ×2.4.
- Fuel can 2 was moved off the west subway entrance to Godot (-11.9, 74.5) (`bake.js` markers).
- "Jelly" vegetation: `hlsl/foliage_vs.hlsl` bends tall trees (Height > 2 m) at 30% of their Bend. Trunks no
  longer flex. Shrub/hedge wind now ramps over at least 0.75 m instead of their tiny stored Heights, which made
  whole bushes slide as one lump. Lumen's surface cache was also oversubscribed (lighting swam frame to frame).
  The atlas is now 8192.

### Map, bins, menu (2026-10-26)
- City map: `python tools/ue/make_map.py` draws a paper field map from the layout (`layout.js` through node), the
  building footprints (level.json tall boxes, walk-in buildings, the halls in `districts.js`) and labels into
  `ue_export/map/city_map.png`. `uerun.py tools/ue/ue_map.py` imports it as `UI/T_CityMap` and builds `UI/M_Map`
  (UI material, `hlsl/map.hlsl`): `MI_Minimap` (round, heading-up, objective markers pinned to the rim, north tick)
  and `MI_BigMap` (the whole sheet, M). Player / base / objectives come from `UI/MPC_Map`, written each frame by the
  director's `MapTick` (`bp/map_fns.py`); `MapToggle` + the HUD's `ShowMap` (`bp/map_hud.py`) open the full map.
- Bins: `blender -b -P tools/ue/bins_blender.py -- <root>` builds `wheelie_bin.glb` (green / grey, lid shut or ajar,
  baked scuffed plastic) and `dumpster_hq.glb` (front-load, scanned green_metal_rust, ribbed black lids, open or
  closed) into game/assets/models and the baker's public folder. `props.js` mixes them into sidewalks, back yards
  and alleys (`clutter('wheelie')`, `dumpster()`: open ones heaped with bags). Re-import changed templates with
  `ue_update.py --templates=name,...`.
- Shed roofs: the underside sheet of each sawtooth bay sits 6 cm below the top sheet (it z-fought and flickered).
- 54 material instances had lost their parent (clutter props such as the painted cabinet, the car paint): re-parented
  to `M_Weathered` / the matching master. If a prop renders flat grey, check its MI parent first.
- Menu: mouse sensitivity slider (director `Sensitivity` / `ApplySens`; the character's `Aim` multiplies look input
  by the director's `LookSens`), up-to-date controls help. Slider bars are 3 px: at the editor's small viewport the
  UI renders at about half scale and 2 px lines vanish.

### Vehicles, wall plants, walls (2026-10-27)
- Vehicles: `blender -b -P tools/ue/cars_blender.py -- <root> [sedan hatch van truck bus]` lofts each body, cuts
  wheel arches, insets glass, adds lamps / bumpers / mirrors / plates / interior, fits the scanned tyre and rusted rim,
  and bakes one 2K weathered atlas per kind (rust at sills / arches / edges, roof blisters, dirt, streaks, moss) with a
  re-baked paint per colour plus a burnt wreck -> `veh_<kind>.glb`. `props.js` `vehicle()` picks the closest paint
  (1 in 8 burnt). The old procedural sedans / vehicles_blender.py vans are no longer used.
- Wall plants: `python tools/ue/make_leaf_atlas.py` (clean photo-leaf atlas) then
  `blender -b -P tools/ue/vines_blender.py -- <root>` -> `vines_3d.glb`: hanging vines (`hang_<len>_<k>`, Hang wind
  from the top) and dense ivy mats (`ivy_<s|m|l>_<k>`) made of folded leaf cards on stems. `vegetation.js` places one
  per vine / ivy spot instead of the old flat strips.
- Walls: architecture materials project their textures in world space along each wall (`WorldUV`, no seams between
  pieces or floors), at real scale (peeling paint 2.2 m per repeat), and `Patchy` limits cracks / peeling to patches
  with clean paint between (`hlsl/weathered.hlsl`, `export_ue.mjs` PATCHY).

### Abandoned interiors (2026-10-27)
- `python tools/ue/fetch_interior_tex.py` downloads the CC0 Poly Haven finishes at 2K (decrepit wallpaper, plaster
  fallen off to brick, stained / mouldy paint, cracked ceiling plaster; old planks, damaged laminate, dirty tiles,
  worn linoleum, dirty carpet, checker tiles, garage concrete). `interiors.js` picks a wall + floor finish per storey
  from its room type (`FINISH`), and `decay()` drops heaps of fallen plaster with loose chunks in the rooms.
- Shader (`weathered.hlsl`, `Damp` / `Dust`): brown tide-marked water stains and black mould on walls and ceilings,
  dust and grit on floors. World-space wall UVs now use the true face normal (ddx / ddy), and patterned finishes
  (bricks, stripes, blocks) skip the anti-tile rotation. Interior textures are never-stream (seen up close).
- Off-screen `shots.py` renders don't drive texture streaming and show Lumen noise indoors; judge interiors in PIE.

### Walkable stairs and packaging (2026-10-27)
- Canal stairs (`ground.js` `stairs()`): steps sit 0.3 m proud of the sloped canal wall, with landings and one ramp
  collider along the flight. The canal wall colliders had the wrong angle (`atan2(drop, run)` instead of
  `atan2(run, drop)`), which left invisible near-flat shelves 2-3.5 m down; the low pipe is cut where it crosses the stairs.
- Subway (`districts.js`): the tunnel walls now have a doorway (visual + collider) at each entrance passage
  (`passageSpan()`), the passage wall no longer crosses the bottom of the stairs, and the outer end of the passage is
  walled off. Verified in PIE: street -> stairs -> landing -> platform and back.
- Packaging: no Visual Studio on this PC, so the build uses the prebuilt UnrealGame exe. Every project plugin is
  `TargetAllowList: ["Editor"]` in Reclaimed.uproject (a game-target plugin that is off by default would demand a
  C++ build). `Config/DefaultGame.ini` holds the Shipping packaging settings (cooks `/Game/Reclaimed`). Command:
  `RunUAT.bat BuildCookRun -project=<uproject> -noP4 -platform=Win64 -clientconfig=Shipping -cook -stage -pak -iostore
  -compressed -prereqs -archive -archivedirectory="C:\Users\badfo\Documents\Reclaimed Game" -unattended -nocompileeditor`
  `DefaultGame.ini` also needs the GameFeatureData Asset Manager rule, or the cook fails with 2 errors. The game runs
  as `UnrealGame-Win64-Shipping`; a desktop shortcut "Reclaimed" points at `Reclaimed Game\Windows\Reclaimed.exe`.
  Re-run the command after any change in the editor to refresh the build (cook takes about 2 min once DDC is warm).

### Pole wires, interior stairs, log clean-up (2026-11-02)
- Wires (`props.js` `wires()`): every conductor now hangs from a real insulator. `POLE_ANCHORS` holds the insulator
  tops of the three Poly Haven pole presets (top crossarm x3, lower arm x2, cable clamp), and poles are turned so
  their crossarms run across the line (they used to run along it, so the wires floated beside the poles). Canal
  crossarms put their long side over the canal; north poles moved to z -66.5 to clear the facades. Cables across
  streets and service drops are ray-cast against building walls and end in a small bracket; a cable with no wall
  at both ends is skipped. Street poles are only chained within one street.
- Interior stairs (`interiors.js`): steps are a 25 cm stepped slab (`STAIR_T`) instead of solid blocks down to the
  storey floor, which hung into the head room of the flight below (the camera clipped into the stair above).
  Walk-tested ground -> roof in a 34 m building.
- `ue_build_level.py`: instance and collider actors get a static root (a movable root made PIE log 178
  "AttachTo ... is not static" warnings and drop the attachment). `WBP_Menu` is focusable (UIOnly focus error).
- Texture streaming pool raised to 6000 MB (`[SystemSettings]` in DefaultEngine.ini, capped to VRAM): the
  3000 MB default overflowed in the city. After re-importing statics or restarting the editor, let mesh
  compilation finish before judging PIE (meshes still building are not drawn).
- Editor layout lives in `%LOCALAPPDATA%\UnrealEngine\Editor\EditorLayout.json` (5.8), not only EditorLayout.ini;
  delete it with the editor closed to get the stock layout back.

### ODM gear (2026-11-02)
- `bp/odm.py` (Game Director functions FireHook / OdmTick / OdmPhysics / OdmCables): hold **Q** / **R** to fire and
  hold the left / right hook at the crosshair (70 m), **Space** while hooked burns gas (boost towards the hooks and
  reels the ropes in), WASD steers in the air. Each rope is inextensible: outward velocity is cancelled and drift past
  the rope length pulled back (pendulum), speed capped at 45 m/s, gas refills on the ground. Velocity changes go
  through CharacterMovement AddImpulse (velocity change), not physics constraints (those break the character).
- Cables: `ue_odm.py` spawns two thin cylinders (tags odml / odmr) that OdmCables stretches hips -> hook.
- Tests: `OdmSetTest` / `OdmSetTestBoost` hold the hooks / gas from a script (the keys can't be held from Python).
  Verified in PIE: two hooks at 12 m on a facade, gas pulls the player 26 m up to them in ~1 s.

### Feral dogs (2026-11-02)
- Assets: Fab "Animal Variety Pack" (Protofactor, free; added to the project through the Epic launcher, imported for
  5.5) at `/Game/AnimalVarietyPack` - its listing names 5 animals but it also ships a Wolf with 29 clips.
- `python tools/ue/uerun.py tools/ue/ue_dogs.py create|defaults|spawn`: BP_FeralDog (SK_Wolf turned -90 so it faces
  +X, single-node animation), its `Anims` / `Barks` lists, and 9 packs of 2-4 (27 dogs) at rubbish spots 60 m+ from
  the player start, 50 m+ apart, grey or pale coats (the dark coat's emissive red eyes looked fantastical).
- `bp/dog.py`: roam near the den -> growl + charge within 20 m (6 m/s; run clip 445 cm/s root speed, played faster)
  -> bite every 1.1 s in reach (8% health via director HurtPlayer) -> give up past 45 m. The player's swing (LMB,
  2.6 m, facing the dog) staggers / knocks back; 3 hits kill. Ground-follow + wall steering by traces.
  Verified in PIE: a pack chased, bit the player down to a blackout, then went home.

### Game Animation Sample character (2026-11-02)
- Reclaimed is now a C++ project (minimal module in `Source/Reclaimed`, Visual Studio 2022 installed) so the
  motion-matching plugins (PoseSearch, Chooser, MotionWarping, AnimationWarping, Mover...) can ship. Packaging now
  passes `-build` to BuildCookRun. Editor build: `Build.bat ReclaimedEditor Win64 Development -Project=...`.
- The Fab "Game Animation Sample" project lives in `Documents\Unreal Projects\GameAnimationSample`; its content was
  copied into Reclaimed (same paths, no overlaps), plus its plugins, gameplay tags, NetworkPrediction ini and the
  DataDrivenConsoleVariableSettings block.
- City uses GM_Sandbox; `DDCvar.PawnClass` defaults to 0 = SandboxCharacter_CMC (motion-matched locomotion,
  crouch on C, vault / mantle / climb on Space, third-person camera). Visual overrides come from GM_Sandbox
  `VisualOverrides_Soft` (DDCvar.VisualOverride).
- IMC_Sandbox: removed the sample's M / N / J / R / LMB / E / LeftControl bindings (they clashed with map, ODM,
  melee, interact). Director tick no longer runs the old MantleTick / CrouchTick / V camera; Sprint only drains /
  refills stamina (`bp/sprint_stamina.py`).

### Weapons groundwork (2026-11-02, in progress)
- `Source/ReclaimedEditor` (editor module): `ReclaimedAnimTools.AddUpperBodySlot(anim_bp, slot, branch_bone)`
  splices Slot + LayeredBoneBlend before the AnimGraph output. Applied to SandboxCharacter_CMC_ABP: slot
  "UpperBody" (DefaultGroup) from spine_01, so weapon montages drive the arms while motion matching drives legs.
- `/Game/Reclaimed/Anims/RTG_UE5_to_UEFN` + 68 template pistol / rifle anims retargeted to the UEFN skeleton in
  `/Game/Reclaimed/Anims/Weapons` (*_UEFN). Lyra gun meshes / materials copied to `/Game/Weapons` (Pistol, Rifle,
  Generic/Materials).
- Next: weapon BP (equip / aim / fire / reload montages on UpperBody, hits on dogs), MetaHuman Ada heroine
  (MetaHumans sample downloading to Documents\Unreal Projects\MetaHumans, 5.7 assets), Kallari / Shinbi
  (claimed, still to "Add to project") for knife, punch and roll.

### Heroine and guns (2026-11-03)
- Heroine: `python tools/ue/uerun.py tools/ue/ue_heroine.py` - Ada (Fab "MetaHumans" sample, a 5.7 project in
  Documents\Unreal Projects\MetaHumans; MetaHumans/Ada copied in, MetaHumans/Common only where missing so the
  sample's newer Kellan files win) on a copy of BP_Kellan (Body runs ABP_GenericRetarget off the pawn). Added to
  GM_Sandbox VisualOverrides_Soft, DDCvar.VisualOverride default = its index (6).
  The player is currently the default UEFN mannequin (the pawn's own mesh): DDCvar.VisualOverride default = -1. Set it back to 6 for the heroine.
- Retargeter `RTG_UE5_to_UEFN`: a new IKRetargeter has NO ops - `add_default_ops()` then `auto_map_chains`,
  `create_retarget_pose` + `auto_align_all_bones` on the target, or the batch outputs reference poses.
- Guns: `ue_weapons.py` places the Lyra pistol / rifle (tags gunp / gunr; Lyra's Weapons/{Pistol,Rifle,Generic}
  meshes, materials, textures and Audio/Sounds/Weapons + its Classes / Concurrency / Attenuation / Modulation
  copied in). `bp/guns.py`: G cycles unarmed / pistol / rifle, X reloads, LMB fires (pistol 12 + 36 semi, rifle
  30 + 90 auto) or punches unarmed (`MeleeHit`). Clips play with PlaySlotAnimationAsDynamicMontage on the
  "UpperBody" slot (montage assets' slot can't be set from Python). Grip offsets tuned in PIE. `bp/crosshair.py`
  shows the HUD centre dot while armed. Dogs take hits through BP_FeralDog.TakeHit (no more LMB polling in the dog).
- DSL pitfalls hit today: a bound variable named `t` compiles as constant 0; `select` between asset / enum literals
  makes a string (branch with if/else); hand-written dot products inside larger expressions get typed as vector
  ops (use Math|Vector|DotProduct / GetPointDistancetoLine); pure nodes re-evaluate on each use, so store values
  in variables before changing their inputs (ReloadGun `Take`).
- Knife / strikes / roll (2026-11-03): `ue_melee_anims.py kallari shinbi` auto-characterises an IK rig per Paragon
  hero and retargets Kallari's dagger combo (Attack_Melee_A/B/C), evades and Shinbi's palm strikes
  (PrimaryMelee_B/C/D_Slow) into /Game/Reclaimed/Anims/Melee. `knife_blender.py` builds the combat knife
  (Kallari's dagger is baked into her body mesh), `ue_weapons.py` imports it (tag knife). guns.py: Weapon 3 = knife
  (G cycles 0 -> 3 -> 1 -> 2), MeleeHit plays the 3-hit combo on UpperBody (knife 0.5 / strike 0.34 damage),
  RollTick (Left Alt) plays the evade on DefaultSlot and launches 7.5 m/s forward.
- Cook gotcha: IK batch-retargeted blend spaces (AO_*_UEFN) came out with dangling samples and failed the cook
  ("BlendSpace ... has a sample with no/invalid animation"); they're unused, removed (copies in
  Saved/RemovedAssets) and the retarget batch now takes only sequences and montages. EditorAssetLibrary.delete_asset
  reported True but left the files on disk - check the folder.
- Weapon scale (2026-11-03): Lyra's guns are oversized for Ada - pistol actor scale 0.78 (~19 cm), rifle 0.85
  (~82 cm), set in ue_weapons.py (Equip keeps world scale). `bp/hud_weapon.py`: bottom-right readout
  "WEAPON  mag / spare  |  ODM GAS nn%" (a "\n" literal stays literal in the DSL, hence the bar).
- Packaged-build key test (computer-use on Reclaimed-Win64-Shipping.exe): G cycles, LMB fires, X reloads, Alt
  rolls, HUD ammo updates. Q+Space together can't be sent by the tool (one held key per action); ODM was verified in
  PIE. Shipping writes no log; one launch closed by itself with only a Windows RADAR_PRE_LEAK (high-memory) event.

### Missing-building fix (2026-11-03)
- "Invisible" tower: its facade meshes (s444-s474) were stale. On the 11-02 re-import Interchange put all of
  static_19.glb (19 meshes) and static_21.glb (1 mesh) into single assets named after the file, so the level kept
  the 10-27 versions of those meshes (another building's shape) and the tower's AC units / plants floated in air.
  Fixed with `split_statics.mjs` (one glb per mesh, named after it) + `ue_import_split.py`. **After every statics
  import run `check_statics.py`** (bounds vs source + misnamed static_NN assets).
- Nanite streaming pool must stay < 2048 MB (setting 2048 crashed the editor: "must be smaller than the largest
  allocation supported").

### Heroine, HUD and bug sweep (2026-11-04)
- Night (`ue_night.py`, `bp/audio_bp2.py` ApplyTime): NightPP fixes the exposure (auto exposure undid any darkness) and turns
  skylight leaking off, so rooms are black without the flashlight. The moon stays an atmosphere light with the sky scaled
  to 4% and the sky light raised to 40, which keeps some ambient in the street shadows. Moon disc and stars are far meshes
  (tag `nightsky`). `MPC_Time.InteriorMul` dims the windows' fake interiors. Values live in both ue_night.py and ApplyTime.
- Decay (`abandon.py`, then `ue_abandon.py`, then `ue_build_level.py colliders`): roof sheets, beams, racks, a dead vehicle,
  plants and stains in the sheds; fallen and tilted furniture, plaster, planks, rubble and litter in rooms. Tagged `g:abandon`.
  Furniture instances have their origin at the base, and `floor_at` finds the slab under a point; don't derive floors from
  instance heights. Plain cubes need `UseVColor` 0 (`MI_Abandon_*`) or they turn green. Run after `north.py`.
- North ground (`ue_north_scan.py`, `north.py`, `ue_north.py`, then `ue_build_level.py colliders`, `make_map.py`,
  `ue_map.py`): North Quarter (west, copies of real building rows with interiors and loot), Scrapyard (east), Allotments
  (behind the relay row), with its own overgrowth map on the city's asphalt. Tagged `g:north`, replaced on re-runs, and
  nothing is re-baked. Only rows whose outer walls are in their own rectangle can be copied: `OPEN_SIDED` lists one that
  isn't. After a re-export run `open_map.py`, then `north.py`. Check new rows from both ends in the game.
- Solid-looking building rows are one mesh per material across a row, so a single building can't be copied alone.
- First person: V switches views (`bp/first_person.py`, the tpcam actor is the head camera). She is hidden and the
  weapon is a view model without arms, because the pistol hold puts her hand against the camera.
- Strikes: `ue_strike_anims.py` authors the stabs and punches by IK (the Paragon combos wrung her waist on the UpperBody
  slot). Re-running rewrites the clips in place; deleting them would break the director's references.
- Vaulting uses the sample's hurdle clips. `open_map.py` also replaces the 3 m box over the south barricade with one
  collider per barrier. Wolves spread round the player (`bp/dog.py` Move: ring goal plus separation); bites do 5%.
- Stance: the sample's idle is a broad male stance (feet 56 cm apart on her). A Stride Warping op in RTG_UEFN_to_Ada
  (`WarpSplay` 0.68, legs only, before Run IK Rig) brings them to 35 cm. Grass is brighter in shade (`hlsl/grass_ps.hlsl`).
- Running / torso: `ue_heroine_rtg.py` gives Ada her own retargeter (RTG_UEFN_to_Ada) and Body 1.06 scale;
  `ue_heroine_outfit.py` recolours the shirt and lining. Guns: `GunAlign` in `bp/guns.py` holds them at the right hand
  along the controller's aim every frame; `ue_weapons.py` sets the sizes and gunmetal colour.
- HUD and map: `bp/hud_modern.py` + `ue_hud_style.py`. The map is drawn dark by `make_map.py` and shown as is by
  `hlsl/map.hlsl` (`ue_map.py`). The tone-mapped paper version looked dark in PIE but oversaturated in the packaged
  game, so check UI colours in the packaged build. UI colours are linear: they show lighter on screen than their values.
- `ThirdPerson` is now set at BeginPlay and no longer cleared by the ending: while false, searching only reached
  2.6 m from the *camera* and the look-at cone was tight. `LootTick` measures its 2.6 m from her, not from the camera.
- The crosshair always shows (hooks and searching need it). Survival's "sprinting" threshold is 5.5 m/s (her run is
  5 m/s, which drained hunger and thirst at the sprint rate). Sprint stops at zero stamina (`bp/sprint_stamina.py`).
- `HeroFade` hides her when the camera is within 70 cm of her head.
- **Climbing** (`bp/climb.py`): the sample's traversal only works on LevelBlock_Traversable actors, so hold-Space climb
  and vault use their own traces on the city colliders and play the sample's clips from their second half.
- **SafetyNet** (`bp/climb.py`): below z -14 m she returns to the last ground she stood on (below KillZ the pawn is
  destroyed and the game stops responding); a toast marks the map edge.
- **Whole map walkable**: 3 m invisible walls capped both canal walkways at x = +-186 m, which sealed off all the ground
  north of the canal that the map shows. Removed in `citygen/props.js`, and in the export by **`open_map.py` (run it
  after every `export_ue.mjs`, then `ue_build_level.py colliders`, `ue_build_level.py instances barrier`,
  `ue_open_map.py`)**, which also adds the ramp out of the harbour basin (a pit with no exit).
- `reach.py` floods the colliders from the start and draws what can be reached. It marks the subway as a trap
  because its grid is too coarse for the stairs; they were walked both ways in PIE.
- Never rebuild colliders or instances during PIE: `spawn` returns None and the script can save a map without them.

## Character and combat changes (2026-11-06)
- ODM gear removed from the game: director functions and variables, gas HUD, cable actors and help text. `bp/odm.py` and `ue_odm.py` are no longer part of the build; do not run them.
- Story (`bp/story.py`, props by `quest_props_blender.py` + `ue_quest.py`): after the generator, Stage 2 runs Quest 0-6: radio,
  amplifier (Scrapyard), battery pack (factory hall), cable (North Quarter flat), mast on the tall tower's open roof (12770; the top floor
  is 12420), back to the radio, then a 70 s hold within 20 m while zombies more than 45 m away are moved to the bridge ends in waves of 3
  every 12 s. Then StartEnding as before. Run order: `bp/story.py`, then `bp/fp_arms.py` (FPPlace calls FlashTick) and `bp/map_fns.py`
  (MapTick calls QuestTick). StoryJump(S, Q) skips ahead for tests. Props avoid the loot spots' query boxes (`free_spot`). Stamina is gone:
  Sprint only keeps walk as the default, and the bar is collapsed.
- Muzzle flash (actor tag `mflash`, `hlsl/flash.hlsl`) shows when loaded ammo drops; the crosshair is a dot plus four ticks that open as
  you fire (WBP_HUD.SetCross).
- Weapon look: `ue_hold_fix.py` edits the hold clips in place (head upright, left hand grips the rifle), then re-run `ue_fire_anims.py`. `ue_strike_anims.py` also writes MM_Knife_Hold, looped by KnifeHold. In `bp/fp_arms.py`, FPPlace sets the arms under the camera per weapon (keep them from moving forward: the chest enters the view), KnifeView has a separate first-person tilt, and in third person GunAlign keeps guns level because the holds have no aim up / down. The knife's palm offset was measured on the mannequin's hand: re-measure it if the character changes. Test cameras must not be the `tpcam` actor: it is the first-person camera.
- First person: `ue_fp_arms.py` + `bp/fp_arms.py` (run after `guns.py`, `first_person.py`, `sprint_stamina.py`). Real arms copy the player's pose, so hold, fire, reload and stab clips show in first person.
- Firing: `ue_fire_anims.py` authors MM_Rifle_Shot / MM_Pistol_Shot (hold pose + recoil). The sample's Fire clips are additive and dropped the aim when played on the slot. Shoot blends: in 0.02, out 0; GunTick hold blend in 0.01. Author clips at 30 fps: 60 crashes the editor (AnimCompressionTypes.cpp assert).
- Stabs: `ue_strike_anims.py` targets raised, and the free arm guards.
- Movement: WASD now walks (2 m/s), Shift sprints (7 m/s, stamina). The run gait is no longer used.
- read_graph_dsl output is not always re-writable (it can print a HUD call as Variables|Default|Set...). Edit big graphs node by node.

## Zombies (2026-11-07)
Two cleaned Tripo models (evacuee, vest), rigged and animated by script, placed as hordes in the City map (tags `dog`, `zombie`). The two child zombies were removed on request (2026-11-08): `ue_zombies.py remove_kids` deletes their actors and assets. Order to rebuild:
1. `blender -b --factory-startup -P tools/ue/zombie_clean_blender.py -- <ids>`: weld, scale, 15-18k tris, clean UVs, bake colour + normal.
2. `blender ... -P tools/ue/zombie_mask_blender.py -- <id>:<chin>` then `python tools/ue/zombie_filter.py <ids>`: removes the fish-scale pattern, fills unpainted black patches.
3. `blender ... -P tools/ue/zombie_rig_blender.py -- <ids> --preview`: fits a skeleton per body, skins it, authors clips (Idle, Menace, Groan, Shamble, Lurch, Grab, Stagger, Collapse), exports `ue_export/zombies/<id>/SK_<id>.fbx`. `meta.json` holds the clip speeds. `python tools/ue/zombie_contact.py <id>` makes a preview sheet.
4. `python tools/ue/uerun.py <abs path>/ue_zombies.py import`, then `mats`, `direct`, `audio`, `bps`, `spawn`.
- `bp/dog.py` now reads tunable variables instead of constants. BP_Z_* are children of BP_FeralDog, so guns and melee work through the tag `dog` and the BP_FeralDog cast. **After re-running `bp/dog.py`, run `ue_zombies.py dogs` once if the variables are new** (they would otherwise be 0), and save BP_FeralDog and BP_GameDirector: the script compiles but does not save.
- `GroundZ` lifts the actor to chest height so the director's shot test (origin + 45 cm, 55 cm radius) hits people, not just dogs; the mesh is offset down by the same amount on each placed actor.
- `still=True` in zombie_rig_blender.py keeps a model's arms down (it was for the children, whose arms were fused to their clothes).
- `DROP` in zombie_clean_blender.py removes stray shells by edge-connected piece (the evacuee's skull scraps, the vest zombie's pale hair strips); vertex islands miss them because they touch at single welded points.
- Dead zombies get up at home after `RespawnT` (240 s) once the player is over 40 m away; dogs have 0 and stay dead.
- Torso fix: `SandboxCharacter_CMC_ABP` LayeredBoneBlend BlendDepth is 5 on spine_01, set through ObjectTools `set_properties` on `Node`. BlendDepth 0 put the whole twist on one joint.

## Saving and voices (2026-11-08)
- Saving: `ue_save.py` (BP_ReclaimedSave, NEW GAME button styling), then `bp/save_game.py` (director SaveProgress / LoadProgress, menu
  SetStarted), then `bp/menu_graph.py` (click events: CONTINUE loads, NEW GAME deletes slot "reclaimed" and reopens City, Quit saves).
  `menu_graph.py` no longer rewrites the help line unless `HELP = True`. Autosave: BeginQuest (toast from step 1), fuel cans, every 60 s
  on the ground in QuestTick (not during the hold or the ending), quit. Nothing saves before the title menu is closed (`Started`).
  Saved: story stage and step, found cans (bitmask of destroyed `Cans`), inventory, searched loot, ammo, needs, base bed and crate,
  respawn point, time of day (director `TimeNow`, set by ApplyTime), view mode, weapon, position and heading. A save in the hold resumes
  at Quest 5, one in the ending resumes after it.
- New menu buttons need `UMGToolSet.BindToEventProperty` (OnClicked, widget name, /Script/UMG.Button) before `write_graph_dsl` can
  write `(event OnClicked(<widget>))`; the DSL cannot create that event itself.
- Voices: `python tools/ue/process_creatures.py` cuts the CC0 Freesound takes (sources listed in its docstring, files
  `raw-assets/freesound/z_*`, `w_*`, `p_*`) into `ue_export/audio`; `ue_creature_audio.py` imports them and fills the lists. Run
  `bp/dog.py` first. Creatures (BP_FeralDog and every BP_Z_*) have SndPain / SndIdle / SndAlert / SndAttack / SndDeath, played by
  `Voice(Role, Vol)`: idle every GroanEvery s (zombies 9, wolves 24, within 35 m), alert on spotting you, attack on each lunge, pain on a
  hit, death on the killing hit. The player: HurtPlayer grunts (at most every 0.45 s), PlayerSounds (from QuestTick) breathes on most
  jumps and plays the GASP sneaker landing after 0.35 s in the air.
- In the DSL, statements after an `(Utilities|IsValid x (:"Is Valid" ...) (:"Is Not Valid"))` inside an `if` never run on the valid
  path. Play a sound without the check: a None sound does nothing.


## Hero characters (2026-11-08)
Six Tripo exports for the character-pick menu, sources in `raw-assets/heroes/<id>_source.glb` (black_fighter, anime_girl, man_fighter,
blond_fighter, hero6 = red hood, desert_survivalist). Not in the game yet: next steps are rigging and the menu.
1. `blender -b --factory-startup -P tools/ue/hero_inspect_blender.py -- <ids>`: counts, pieces, textures, raw renders (`screenshots/heroes/inspect_*`).
2. `blender ... -P tools/ue/hero_clean_blender.py -- <ids>` -> `ue_export/heroes/<id>/<id>.glb` + basecolor.png, orm.png, clean.blend, stats.json.
   Welds (about 60k -> 27k vertices), copies Tripo's normals back onto the welded mesh, drops zero-area faces and specks under 2 mm,
   scales to the heights in `HEROES` (1.62-1.86 m to the top of the hair) with the feet at the origin, keeps Tripo's 4K atlas and UVs,
   roughness from the colour (ORM), material double-sided.
3. `blender ... -P tools/ue/hero_preview_blender.py -- <src|clean> <ids>` then `python tools/ue/hero_sheet.py <ids>`: studio renders.
   `hero_backface_blender.py -- <src|clean> <ids>` paints back faces red (single-sided hair strands and coat flaps: why double-sided).
- Do not re-bake the colour onto new UVs (blurs eyes and lashes), clear normals after welding (faceted hair), or bake AO on the
  Tripo atlas (blotchy across its ~7000 patches). Tripo hands have fused fingers; cleanup can't separate them.

## Navigation (2026-11-08)
- `python tools/ue/uerun.py <abs>/tools/ue/ue_nav.py place` adds NavBounds_City (street and subway level, -9 m to +15 m) and `build` rebuilds the
  navmesh (about 6 s). RecastNavMesh: AgentRadius 30, NavMeshResolutionParams AgentMaxStepHeight 60 (set through ObjectTools; the
  plain property is protected). `info` runs a test path.
- `bp/dog.py` Move follows navmesh paths (re-planned every 0.45-0.8 s in a chase, 1.5-2.5 s otherwise, at the end of Move because IsValid
  only exists as a branching macro). An unreachable goal ends the path at a wall: they stop there (`Stuck`) instead of walking
  through. Bites and lunges need a clear line of sight to the player.
- Only about 14 of the 50 enterable buildings connect to the street on the navmesh (door gaps and plinths); zombies crowd the walls of
  the others. Widening the doorway gaps in `tools/citygen/src/world/interiors.js` would open more of them.

## Finishers (2026-11-08)
A killing blow on a zombie or dog that is close by may become a slow-motion finisher, chosen by weapon and target.
`FinChance` on BP_GameDirector is 0.75, and there are 6 s between finishers.

| Move | When | Player | Victim |
|---|---|---|---|
| A Wall Pin | knife, wall 1–3 m behind the zombie | MM_Fin_A: hooks the collar, spins it into the wall, knife to the back of the head | FinA: spun to the wall, slides to its knees |
| B Knee Breaker | knife or fists (no wall, or the step is blocked) | MM_Fin_B / MM_Fin_B_Fist: kick to the knee, grabs the hood, one strike down | FinB: kneels, head yanked back, falls on its face |
| C Shove and Shoot | pistol, zombie within 4.5 m | MM_Fin_C: left-hand shove, shot | FinC: stumbles back, head snaps, falls on its back |
| E Forearm Catch | dog, knife or fists | MM_Fin_E: forearm up, turned by the weight, knife in the side | wolf JumpBite caught at chest height, then Death |
| F Mid-Air Shot | dog, pistol or rifle, within 6.5 m | aim hold and the shot clip | leaps from at least 3.3 m, shot at the top of the leap |

A rifle kill on a zombie stays a normal kill.

Pieces:
- `ue_finisher_anims.py`: the player clips (`/Game/Reclaimed/Anims/Finishers`). They play on the ABP's `FullBody` slot, which sits just before the output pose, so they override everything.
- `zombie_rig_blender.py`: FinA, FinB and FinC. They are Anims slots 10–12 in `ue_zombies.py` CLIPS.
- `ue_finisher.py`: creates BP_FinTicker and places it, puts the `fincam` CameraActor in the level, and sets FinChance.
- `bp/finisher.py`: the director functions.
  - TryFinisher(At) finds the victim by position; these tools can't pass an actor into a function.
  - FinStart chooses the move and checks there is room. It falls back from A to B if the step is blocked, and to a normal kill if anything stands between the two bodies.
  - FinGo lines the bodies up, switches to a third-person body, cuts to the camera and locks input.
  - FinisherTick runs slow motion around the blow and moves the dog through its leap.
  - FinEnd restores the first- or third-person view and the weapon.
- `bp/dog.py`:
  - TakeHit hands a killing hit to TryFinisher first; Hurt is the old TakeHit.
  - Claim and PlayClip let the director take over the victim.
  - HurtPlayer does nothing while Finishing.

Run order after changes: `ue_finisher_anims.py`, `ue_finisher.py`, `bp/finisher.py`, `bp/dog.py`.

For screenshots, set `FinTest` to 1 on the director's defaults to play finishers 5x slower. Set it back to 0.

DSL notes:
- A cast ends the flow, so statements after one never run: put casts last.
- Function parameters can only be plain types (bool, int, float, string, Vector, and so on).

## Night hordes (2026-11-08)
While it is night (the `Night` flag, which `ApplyTime` sets from the menu's time setting or a save), `HordeTick` counts down.
- **Timing:** the first wave comes 45 s into the night, then one every 100–150 s.
- **Who comes:** each wave takes idle zombies more than 30 m away and `Summon`s them to random navmesh points 15–26 m from the player, from which the player can be reached. The points are chosen behind the camera, so they never pop in on screen.
- **What they do:** they arrive hunting.
- **Size:** waves grow 6, 8, 10, then 12. Each wave makes three passes of one random try per zombie (HordePass); a single pass often filled only one or two places.
- **Warning:** a toast ("a horde is closing in") and a slowed distant moan announce each wave.
- **Reset:** morning (sleeping) resets the count.

Files:
- `bp/horde.py`: HordeTick and Horde on the director, driven by BP_FinTicker.
- `bp/dog.py`: `Summon(At)`.
- `ue_horde.py`: SndHorde, the zombie moans.

Run order: `bp/dog.py`, `bp/horde.py`, `bp/finisher.py` (the ticker graph), then `ue_horde.py`.

## Scavengers (2026-11-08)
Armed survivors made from the Kellan MetaHuman: body, face, hoodie, cargo pants, shoes, hair, beard and eyebrows, with the Lyra rifle in the right hand. `ue_scavengers.py` places 5 camps of 3 on the navmesh, 50–150 m from the player start.

They are `BP_Scavenger`, a child of BP_FeralDog with the same AI, tagged `dog` and `human`:
- The `dog` tag means the player's guns and melee hit them.
- The `human` tag means no finishers, no hordes, and their attack is a gunshot.

How they fight:
- They hold a 9 m ring round the player and fire from up to 15 m, only with a clear line of sight.
- They fire every 2.2 s. Hit chance is 60% minus 1 point per 40 cm of distance. Each hit costs 4% health and shows "You've been shot!".
- A camp of three takes about 45 s to kill a player standing in the open.
- They have 1.4 HP and get back up after 300 s if the player is far away.

Clips:
- The rifle clips (UEFN, plus the UE5 mannequin's death through RTG_UE5_to_UEFN) are retargeted with the sample's `RTG_UEFN_to_Metahuman_nrw`.
- The walk and jog carried their travel on the pelvis. `inplace` removes it; the clips stood for 290 cm/s and 593 cm/s.
- The hoodie's cloth simulation is off.

Stages: `ue_scavengers.py anims`, `inplace`, `bp`, `spawn`.

BP_FeralDog's BeginPlay leader-poses every skeletal mesh tagged `follow` to the body, and attaches the one tagged `grip` to `hand_r`, keeping its relative transform.

Warnings:
- The Body is BP_FeralDog's own component. The subobject tools return the parent's template for it, so setting its mesh in the child turns every wolf into Kellan. The body mesh and offset go on each placed actor (`dress`), as with the zombies.
- Rifle grip offsets (GRIP_LOC/GRIP_ROT) are first guesses; they look right at play distance.

## MenuStage fix (2026-11-08)
The live `SpawnStage` graph had lost its spawn branch: only the IsValid check was left. So `StageHero` read an empty MenuStage at every start, which was the "Accessed None ... MenuStage" error. It was rewritten from `bp/home.py`'s code.

`bp/home.py` itself currently has a syntax error near `EnsureHomeW`, from work in progress in another session. Fix that before running it whole.

## Performance (2026-11-08, editor in front, PIE, RTX desktop)
| Scene | Frame time |
|---|---|
| Start point, day | 21–26 ms (about 40–45 fps) |
| Night, 7 zombies hunting | 26–31 ms |
| Night, 24 zombies hunting (three waves) | 30–32 ms (about 32 fps) |
| Facing an engaged scavenger camp of three | 23–25 ms |

PIE in the editor is slower than the packaged Shipping game. With the editor in the background, PIE drops to 3 ticks a second (333 ms frames), so measure only with it in front.

## Day-night clock (2026-11-08)
`bp/clock.py`: `Hour` runs all the time. A day lasts `DayLen` seconds on the director; 0 means 1200, a 20-minute day. Night is about 7.5 minutes of it.

`ApplyClock` (every 0.5 s) blends what the four fixed presets used to switch:
- the sun's height and bearing (up 05:30, down 19:45);
- sun and moon light, sky light, sky brightness and the night post-process exposure;
- lit interiors, stars and moon, and clouds;
- fog, with a mist around 07:00;
- day and night ambience.

Night fades in over 19:00–20:00 and out over 05:15–06:15, both while the sun is still up. An earlier curve faded the night exposure out before sunrise, and the street went darker than the night itself. `Night` (hordes, owls) is on while `NightF` is over 0.5.

Toasts warn at 18:00, at nightfall and at dawn. The bottom-right readout shows the time (`WeaponHud`), with "NIGHT" during the night.

`ApplyTime(I)` sets the hour for each preset:

| Preset | Hour |
|---|---|
| Golden hour | 18:00 |
| Afternoon | 14:00 |
| Misty morning | 07:00 (also used by sleeping) |
| Night | 22:00 |

`TimeNow` keeps the nearest preset, so a save loads into the same part of the day. `SetClock(H)` jumps to an hour.

`ClockTick` is driven by BP_FinTicker (the `bp/finisher.py` ticker graph). Run `bp/clock.py`, then `bp/finisher.py`.

When testing a fast day (`DayLen` 96), auto exposure lags and dawn and dusk frames look darker than they are. Hold an hour with `SetClock` to judge the lighting.

## Presentation fixes (2026-11-09)
- **Scavengers removed** from the City map, at the user's request. The assets and `ue_scavengers.py` remain; nothing places them.
- **Home page.**
  - The live `ShowHome`, `LeaveHome` and `SpawnStage` graphs had lost everything after an IsValid check, so the game never showed the home screen. `bp/home.py` also failed to parse because of two missing `)`.
  - Fixed and re-run. `ShowHome` now also hides the old menu widget, which had been drawn over the home page.
  - Leaving the home page destroys the menu stage. It had been left standing at the spawn as a glowing second figure.
- **Heroes in game.** Pressing Play puts the picked hero on the pawn (ApplyHero). `bp/hero_body.py`: FindHeroBody also takes the hero's mesh component, "Manny", so guns and the knife sit in the hero's hand.
- **Clock.** A fresh game starts at 15:00 (`ClockInit`). The packaged build had shown 00:00 because the broken start-up flow never left the menu state.
- **Roll** (`bp/roll.py`). The Game Animation Sample's landing roll (MM_Roll, root motion on) plays from 1.05 s to 2.15 s on the FullBody slot and carries the character about 4 m. It replaces the Paragon Kallari evade.
- **Zombies and dogs** (`bp/dog.py` Move).
  - Speed eases (FInterpTo) and heading turns smoothly (RInterpTo); snapping every frame made them jitter against obstacles.
  - They wait below a player standing more than 1.1 m above them within 4.5 m.
- **Looks** (`ue_looks.py`).
  - Duckweed on the canal is broken into fine olive fronds; it had been bright green sheets.
  - Windows (`hlsl/glass.hlsl`): darker rooms by day, a softer reflection, and star-shaped shard holes for broken panes.
  - Painted lily pad texture (`lily_texture.py`), and the lily materials' translucency turned down.
  - Window shards in walk-in buildings get a duller sheen.
- **If the editor crashes,** it reopens with a "Restore Packages" dialog. Send it WM_CLOSE (that is Skip Restore) when the editor was launched minimized.
- **Home page view** (`bp/home.py` ShowHome, `ue_stage_light.py`).
  - The game is no longer paused behind the home page: paused, the view never left the character's own camera, so the home page showed a low view of the grey mannequin or of the world origin.
  - The player can't be hurt while the home page is up (`HurtPlayer` checks `HomeOpen`).
  - The player's body is hidden on the home page, since it spawns between the stage camera and the hero.
  - The stage key light is off and the rim light is down to 20 cd; the spotlights burned the hero out white in the packaged build.
  - The stage camera is centred on the hero, 3.65 m back.
- **Verified in the packaged game (2026-11-09):**
  - home page with Wren; Survivors roster preview (Cole);
  - Play → Wren in third person with the HUD clock running (18:05 → 18:38);
  - walking, the new roll, first person (no mannequin arms), weapon cycling.
  - The knife does not show in first person.
- **Second round (2026-11-09, early morning)**
  - **Legs** (`ue_hero_legs.py`). The hero retargeters' stride-warp splay goes back to 1.0, and thighs and calves are auto-aligned to the mannequin's in the retarget pose. The heroes had stood knock-kneed.
  - **Torso twist** (`bp/strafe.py`). With a gun out (strafe), the body turns with the camera (`bUseControllerRotationYaw`). Before, the aiming upper body swung round on the hips while the legs lagged in turn-in-place.
  - **Run** (`bp/run.py`). Walk by default; holding Left Shift jogs (the sample's run). It used to sprint, which looked far too fast on the heroes.
  - **Guns** (`bp/gungrip.py`). The grip sits 10 cm ahead of the hero's wrist and 6 cm down; the guns had floated above the hands.
  - **Weapon light and shots** (`bp/gunlight.py`, `ue_gunsounds.py`).
    - With a gun out, the flashlight shines from the gun hand along the aim at 900 lm, and drawing a gun at night switches it on.
    - Shots play a random recorded crack (2D) plus a random exterior tail, in place of the Lyra MetaSound presets. Those need sound-modulation classes the project doesn't have.
  - **Not fixed:** the heroes' fingers and faces. Their rigs have no finger bones, so the fused, splayed fingers are in the AI-generated meshes themselves. Fixing them needs new or repaired models.
- **Third round (2026-11-09, 4 am)**
  - **Torso spin, real fix.** The Game Animation Sample's Offset Root Bone let the hips lag the aiming upper body. `a.AnimNode.OffsetRootBone.Enable=0` is now in DefaultEngine.ini [SystemSettings]. Turning a full 360° standing with a gun keeps the shoulders within about 15° of the feet; it had reached 113°.
  - **Gun walk and jog.** `DDCvar.StrafeStyle` default 1 → 0, set in the DataDrivenConsoleVariableSettings. Style 1 is the sample's crouched tactical strafe gait, which looked like lunging on the heroes; style 0 is an upright walk and jog with the gun held.
  - **Stance.** Hero stride-warp splay 0.85 (`ue_hero_legs.py`); 1.0 looked wide-legged and 0.7 knock-kneed. `warp_forwards` made no visible difference.
  - **Director tick group.** `ue_director_tick.py` sets TG_PostUpdateWork, so GunAlign runs after animation and the gun no longer trails the hand while walking.
  - **Testing.** The scratchpad's `drive.py` registers a Slate post-tick callback that feeds `add_movement_input` each frame, to film walking in PIE. Keep the editor in front, or PIE drops to 3 ticks a second.
- **Characters removed (2026-11-09, user's request).** The six AI-generated heroes and the MetaHuman Ada are out of the game; their files are kept. The player and the home screen stage are the sample's Quinn (`BP_Quinn`), set by `ue_ada_only.py`.
  - The Survivors button is hidden.
  - The saved hero pick is clamped to the list, so old profiles still load.
  - FindHeroBody also accepts Quinn's "SkeletalMesh" component.
- **Aiming rework (2026-11-09, the user's choices: lowered gun, aim on right-click, quick smooth turn)** (`ue_lowready.py`, `bp/aim.py`). This replaces the gun-up-always setup that twisted the torso when the view turned and jerked it on every shot.
  - **Not aiming (third person):** the gun is carried at low ready (MF_*_LowReady). There's no strafing, and she walks and runs normally, facing where she goes, while the camera turns freely.
  - **Aiming:** hold right mouse; first person always aims. The ADS hold plays, with strafe and the sample's WantsToAim (its aim camera), and the sample turns her smoothly to face the aim.
  - **Firing:** a click raises the gun first and the shot is queued until it is up (0.12 s); the gun stays up 1.2 s after the last shot.
  - **Shots:** they kick the gun in the hand and the view up, and play no upper-body clip.
  - **Who sets what:** SetWalkDefault owns the input state each frame; AimTick runs from BP_FinTicker.
  - **Tested in the editor:** carrying, a 180° camera turn left the body still with 2° of twist; aiming, the body follows the aim with at most 14° of twist.
- **New player character (2026-11-09): Theo, `stylized_human`.** A 1.8 m cleaned model with real fingers.
  - Pipeline: `hero_grid_blender.py` / `hero_grid_overlay.py` measuring sheets, then a JOINTS entry in `hero_rig_blender.py`, then `hero_sleeves_blender.py`, then `ue_heroes.py stylized_human`, `ue_hero_legs.py`, and `ue_ada_only.py`, which now sets him as the one survivor ("THEO VANCE").
  - `hero_sleeves_blender.py` re-weights jacket sleeves along the arm. The line-of-sight weights mixed forearm and upper arm 10 cm above the elbow and tore black flaps out at the elbows. It re-exports in centimetres as the rig script does; without that the skeleton came in at 1/100 and he vanished.
  - Re-importing over an existing hero mesh broke him as well. Delete the hero's SK, Skeleton, IK, RTG and BP first, then run `ue_heroes.py`.
  - Packaging while the game runs: build without `-archive`, then `tools/ue/archive_build.ps1` once the game is closed.
- **Back to Ada (2026-11-09).** The user found Theo (`stylized_human`) not clean, so `ue_ada_only.py` makes the MetaHuman Ada (BP_Heroine) the one survivor again; Theo's files are kept. `ue_heroine_fuzz.py` hides Ada's peach-fuzz groom, which drew a gold grid over her face on the home screen stage.
- **Ada's stance (2026-11-09).** `ue_heroine_arms.py 6` pushes her hand IK goals 6 cm outward (Offset Goals op in RTG_UEFN_to_Ada). The mannequin animations had put her hands inside her hips. Rotating the upper arms in the retarget pose does nothing here, because her arm IK pins the hands to the source's hand positions.
- **Ada's legs and stride (2026-11-09, the user's choices).** `ue_heroine_legs.py` removes the three causes of her knock-knees and crouched lunge:
  - leg Blend-to-Source 1 → 0, so her feet are no longer pinned to the bigger mannequin's foot positions;
  - stride-warp splay 0.68 → 1.0;
  - the 1.06 body scale → 1.0.
  `ue_move_speeds.py 160 400` sets a natural walk and a Shift jog; it was 200 and 500. `ue_heroine_arms.py -3` keeps her hands just beside her thighs.
- **Weapons and performance pass (2026-11-09).**
  - **Guns** (`bp/aim.py` GunAlign) ride on the hero's right hand at a fixed offset measured from Ada's hand while aiming, so the grip stays in her palm whether she is lowered, walking or aiming. Before, the pistol floated under her hand when lowered.
  - **Knife combo** (`bp/melee.py`): the Paragon Kallari dagger slashes, Attack_Melee_A/B/C_UEFN at 1.15x. The straight-arm stabs read as punches.
  - **Weapon light:** 900 → 250 lm (`bp/gunlight.py`).
  - **Fixed:** shots called AddControllerPitchInput on the controller (a runtime error on every shot, and no view kick); the home, roster and menu widgets are focusable (`ue_widget_focus.py`).
  - **Performance:**
    - Zombies and dogs tick at 8 Hz beyond 30 m and 2 Hz beyond 60 m (`bp/dog.py` EventTick).
    - Crowd separation looks up BP_FeralDog by class, not by tag (which walked every actor in the city).
    - Animation update-rate optimisation is on all their meshes (`ue_anim_lod.py`).
    - PIE frame times, editor in front: day start 19.5 → 12.7 ms; 24-zombie horde 27 → 19.5 ms. Halving the resolution changed nothing, so the bottleneck is CPU, not GPU.

## Game modes, FPS counter, graphics and zombie variety (2026-11-09)
- **HORDE SURVIVAL and NIGHT HUNT** (`bp/modes.py`, picked on the home screen, `bp/home.py` PlayMode 2 / 3). `GameMode` on the director: 0 story / free roam, 1 survival, 2 hunt. ModeTick runs from BP_FinTicker.
  - **Survival:** the clock is frozen at 22:00. Waves of 4 + 3 x wave infected (36 at most) are brought in out of sight (SurvPass). Besides idle zombies more than 30 m away, it raises corpses that have lain 6 s where the camera can't see them (`BP_FeralDog.Raise`, `bp/dog.py`). A wave is cleared when nothing has hunted for 2.5 s, or after 150 s. Then there are 20 s to breathe, with spare ammo and a quarter of health back. Dying ends the run: the best wave is kept, and the run starts again from wave 1. The night hordes (`bp/horde.py`) are off in this mode.
  - **Night hunt:** starts at 20:15. An amber light column (`ue_modes.py`: ExtractBeacon + ExtractLight, tag `extract`, M_Beacon) is put on the navmesh 130-220 m away and on the map (MapTick marker O0). Reach it (4.5 m) before 05:15, about 7.5 minutes of game time, with the night hordes hunting. The best time is kept. Dying or the dawn ends the run.
  - **Records:** BestWave / BestHunt are saved in the profile slot (`BP_ReclaimedSave`) and shown on the mode cards.
  - **HUD:** the bottom-right readout adds `WAVE n - m LEFT` or `EXTRACT n m`.
  - **Script order:** `bp/dog.py`, `bp/modes.py`, `bp/map_fns.py`, `bp/horde.py`, `bp/clock.py`, `bp/home.py`, `bp/finisher.py`, then `ue_modes.py` (City map open). `bp/modes.py` replaces `bp/survival_fns.py`'s CheckDeath; re-run modes.py after survival_fns.py. The director's mode variable is `WaveN` (a variable named `Wave` would not create).
- **FPS counter:** F3 toggles a smoothed FPS readout on the HUD (ModeTick / WeaponHud). Console stats are off in Shipping.
- **Graphics setting persists:** ApplyQuality now saves GameUserSettings.ini, and the menu opens on the saved level (`bp/menu_graph.py`).
- **Zombie and dog variety** (`bp/dog.py` BeginPlay / Move): each one gets its own pace (0.84-1.16 x its speeds, with the clip rate following the speed so the feet still plant) and size (0.95-1.05), and every looping clip starts at a random point, so a crowd never walks in step.
- **HUD mode line** (`bp/hud_mode.py` + `ue_hud_mode.py`): WBP_HUD.ModeText, in amber on the weapon box's second line, carries the wave, the extraction distance and the FPS counter. Appended to the weapon line, they were clipped.
- **First person with Ada's own body** (`bp/fp_body.py`). The mannequin FP_Arms were gone, so the gun floated in first person. Now first person shows Ada's body with her Face (and its grooms) hidden in game, so her own hands hold the guns and the knife. The camera sits 18 cm ahead and 58 cm up (`bp/first_person.py` UpdateFPCam; it was 12 / 66). The knife uses her third-person grip in both views.
- **Random nav points:** `GetRandomReachablePointinRadius` is a pure node in these graphs, so each use drew a new point. HordePass, SurvPass, StartHunt and the survival-death retire store the point in `Cand` once and use only that.
- **Survival death:** the wave's hunters are sent 20-70 m away and go idle (`BP_FeralDog.Retire`), so the restart isn't a spawn kill.
- **Help line:** now reads SHIFT jog, RIGHT CLICK aim, F3 FPS counter.

## Inspection pass (2026-11-11)
- All 21 blueprints under /Game/Reclaimed compile clean; a play-test (home screen, story continue, free roam, walk, jump, roll, all
  weapons in both views, a zombie fight, a kill) logged no Blueprint runtime errors.
- Frame rate in PIE at the Epic setting, editor in front: alley 70 fps, park 74, night 78. Nothing needed optimising.
- **Night was pitch black in shadow** (alleys, under trees): NightPP had skylight leaking 0. `ue_grade.py` sets exposure 3.9 and
  leaking 0.25 (same values now in `ue_night.py`), so shapes read in shadow while the night stays dark. Raising exposure alone only
  blew out the moonlit patches.
- Day volume: contrast 1.06, saturation 1.08 (`ue_grade.py`).
- Characters checked close up in play: Ada, zombie_vest and the wolf are clean; zombie_evacuee has a small hole inside the ear,
  visible only from a few centimetres.
- Test helper: PIE can be stopped between turns by the user; the scratchpad `closeup2.py` moves an idle creature to the alley for shots.
- **Packaging was broken** by the showcase-video work: `/Game/Reclaimed/Cine` and the editor-only MovieRenderPipeline plugin. `DefaultGame.ini`
  now has `DirectoriesToNeverCook=/Game/Reclaimed/Cine`, and the RunUAT command needs `-IgnoreCookErrors`: two of the plugin's own preview
  widgets (UI_MovieGraphImagePreview, UI_MovieGraph_PreviewWindowBannerMessage) still fail to cook. Check the log shows only those two.
  (Adding `/MovieRenderPipeline` to NeverCook is itself a cook error.) Packaged build of 2026-11-11 verified: home screen, story continue,
  night look, 53 fps at night with F3.
- `open_application` on the game starts a second copy if one is already running; clicks then go astray. Launch it once.

## Weapon hands, knife removed (2026-11-11)
- **Hands on the guns.** Ada's hand IK goals had a 3 cm outward offset (`ue_heroine_arms.py -3`, added for her idle stance), which pulled
  both hands off the grips: crossed wrists on the pistol in first person, the rifle's support hand floating. `ue_heroine_arms.py 0` puts
  them back on the mannequin's hand positions; pistol and rifle are held two-handed in both views.
- **Knife removed** at the user's request (`bp/no_knife.py`, `bp/aim.py` GunTick). The level's knife actor is deleted; G cycles fists,
  pistol, rifle; a save holding the knife loads with fists; Equip and KnifeView no longer touch the knife. The knife clips stay on disk,
  unreachable. Fists keep their punches; knife-only finishers can't trigger.
- `ue_heroine_fingers.py` (finger chains OneToOne vs Interpolated) made no visible difference; left at Interpolated.
- DSL: `#` comments inside a graph code string fail ("Statement must be a list").

## Walk and run (2026-11-11)
- **Crossed feet when walking.** Ada's hips are narrower than the mannequin's, so the stride-warp put both feet on one line.
  `ue_heroine_stride.py 1.0 6` gives each foot a 6 cm sideways offset (and limits the stride warp to the legs; the arm chains were in it).
- **Run too fast and unnatural.** `ue_move_speeds.py 150 360`: walk 150 cm/s, Shift jog 360 (was 160 / 400). 310 was worse: it falls
  between the sample's walk and run clips, and she ran crouched with high heel kicks.
- Filming: the scratchpad `walktest.sh` sets the director default `DemoJog` to force the jog in PIE and puts it back to false.

## Showcase video (2026-11-11)
- **Output:** `ue_export/cine/out/Reclaimed_Showcase_4K.mp4`. 3840x2160, 30 fps, H.264, 3:45, game audio only.
- **Autopilot** (`bp/demo.py`, off unless the director's `DemoShot` > 0): Ada walks a route in first person (`DemoFPAll`), draws the pistol when something hunts her, holds fire until it is close (`DemoShootR`, so finishers trigger), and the video flashlight is dimmed to 70 lm.
- **Scripts in `tools/ue/cine/`:**
  - Shots are set in `shots.json` / `apply_shot.py`; drone flights in `drones.json` / `drone.py`.
  - `render_shots.sh` renders with Movie Render Queue: PIE executor, real game mode via SoftGameModeOverride, Epic scalability (Cinematic hung the GPU).
  - `edit.py` cuts the shots to `edl.json` with dissolves, grade and loudness. It reuses finished intermediates, so a killed run can resume.
- **Requirements:** the editor must run with `-deterministicaudio` for MRQ to record sound, and MovieRenderPipeline is enabled (editor-only).
- **Left out for glitches:** the wolf fights (support hand floats off the pistol in first person; night wolves blow out to white); corpses that settle into a raised face-down pose later in the fights.
