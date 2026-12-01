# RECLAIMED

A first-person exploration game set in an abandoned, overgrown city: brick alleys with fire
escapes, a Kowloon-style canal lined with balconies and pipes, and an avenue swallowed by trees
and grass. Twelve years after the evacuation the radios still hiss. Find four cans of fuel, start
the relay generator on the canal bridge and send a signal.

Built with **Godot 4.7** (Forward+ / Vulkan). No Unreal Engine.

## Play

Double-click **`build/Reclaimed.exe`** (keep `Reclaimed.pck` next to it). Windows 10/11 with a
Vulkan-capable GPU is required; the game targets 60 fps at 1440p on an RTX 5060 Ti with the High preset.

| Key | Action |
| --- | --- |
| WASD | move |
| Shift | sprint (stamina) |
| Space | jump |
| C / Ctrl | crouch |
| E | interact / pick up |
| F | flashlight |
| P | photo mode (hide HUD) |
| F11 | fullscreen |
| Esc | pause menu and settings |

The menu has three times of day (golden hour, bright afternoon, misty morning), four graphics
presets, field of view, mouse sensitivity, volume and invert-Y. Settings are saved per user.

## What makes it look the way it does

* Scanned assets from Poly Haven (CC0): trees, shrubs, ferns, grass, props, a modular fire escape,
  electricity poles, a covered car, AC units, roller shutters, and 2K PBR texture sets.
* HDRI skies with the sun clamped out and re-created as a shadow-casting directional light (8K, 4 cascades,
  soft PCSS penumbras).
* Volumetric fog with light shafts, screen-space reflections (puddles, water, windows), SSAO + SSIL,
  AgX tone mapping and glow.
* A baked sky-visibility map that darkens deep street canyons the way real dense cities look.
* Custom shaders: weathering (rain streaks, grime, moss on ledges and wall bases, wet bands),
  window interior mapping (fake rooms with parallax, curtains, furniture), foliage wind and shadowed
  back-lighting, reclaimed asphalt with grass, moss and mirror puddles, murky canal water, rusted car paint.
* About 100,000 instanced props and plants, 278 trees with automatic LODs, roughly 60,000 grass clumps.
* Procedural audio: wind gusts, leaves, canal water, birdsong, surface-dependent footsteps,
  generator and radio.

## Project layout

```
game/                Godot project (open game/project.godot in Godot 4.7)
  scripts/           main, level loader, materials, sky/lighting, player, game logic, UI, audio, life
  shaders/           weathered, glass interior, foliage, grass, ground, water, misc
  level/             baked level: static architecture GLBs, instanced templates, instance buffers, level.json
  assets/            Poly Haven models and textures, generated textures, skies, audio, fonts
build/               exported Windows game
engine/              Godot 4.7.2 editor + Windows export templates (tooling)
tools/
  citygen/           the procedural level generator / baker (runs once, writes into game/)
  fetch-assets.mjs   downloads the CC0 assets from Poly Haven
  merge_alpha.py     bakes foliage alpha maps into the base colour textures
  build-assets.mjs   prepares assets for the level generator
  build-godot-assets.mjs  prepares models/textures/fonts for Godot
  shots.sh           renders review screenshots from fixed cameras
raw-assets/          original Poly Haven downloads
```

## Rebuilding

```bash
npm install
node tools/fetch-assets.mjs                 # downloads Poly Haven assets
python tools/merge_alpha.py                 # needs Pillow
node tools/build-assets.mjs
node tools/build-godot-assets.mjs
npm run dev -- --port 5174                  # then open http://localhost:5174 to bake the level into game/
./engine/Godot_v4.7.2-stable_win64_console.exe --headless --path game --import
./engine/Godot_v4.7.2-stable_win64_console.exe --headless --path game --export-release "Windows Desktop" ../build/Reclaimed.exe
```

Development switches (after `--` on the command line): `--autotest` plays through the whole game and
checks movement, collision and every objective; `--shots=name@x,y,z,yaw,pitch;...` with `--shot=<dir>/x.png`
renders screenshots; `--tod=day|golden|mist` and `--quality=low|medium|high|ultra` override settings for one run.

## Credits

* Models, textures and HDRIs: [Poly Haven](https://polyhaven.com), CC0.
* Footstep recordings: Kenney "Impact Sounds" (www.kenney.nl), CC0.
* Fonts: Rajdhani and Inter, SIL Open Font License (Google Fonts).
* Engine: [Godot Engine](https://godotengine.org), MIT.
