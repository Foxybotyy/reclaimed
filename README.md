# RECLAIMED

An open-world survival game set in an abandoned, overgrown city, built in **Unreal Engine 5.8**.
Twelve years after the evacuation, the dead hunt in packs at night. Explore a 980 x 610 m city of
walk-in buildings, a flooded harbour, an industrial zone, a park and a canal; scavenge, fight
zombies and wolves, and get the signal out.

**Download the game and the 4K showcase video from the [Releases](../../releases) page.**

## Play (Windows)

1. Download every `Reclaimed-Windows.zip.00x` part from the latest release into one folder.
2. Join them: open a Command Prompt in that folder and run
   `copy /b Reclaimed-Windows.zip.001+Reclaimed-Windows.zip.002+Reclaimed-Windows.zip.003 Reclaimed-Windows.zip`
   (list every part you downloaded, in order), or open `.001` with 7-Zip, which joins them for you.
3. Extract `Reclaimed-Windows.zip` and run `Reclaimed.exe`.

Windows 10/11 64-bit and a DirectX 12 GPU are required (developed on an RTX 5060 Ti).

| Key | Action | Key | Action |
| --- | --- | --- | --- |
| WASD | move | Shift | jog |
| Space | jump / vault / climb | C | crouch |
| Left click | strike / fire | Right click | aim |
| G | change weapon | X | reload |
| Alt | roll | V | first / third person |
| F | flashlight | E | interact / search |
| I | backpack | 1-9 | use / craft |
| B | base | M | map |
| Tab / Esc | menu | F3 | FPS counter |

**Modes:** Story (find fuel, fix the relay mast, send the signal), Free Roam, Horde Survival
(endless night waves) and Night Hunt (reach the extraction beacon before dawn).

## Features

- Procedurally generated city (`tools/citygen`, Three.js) exported to Unreal with Nanite meshes,
  walk-in interiors, overgrowth, puddles, a canal with water, lily pads and pipes.
- Day-night clock with night hordes; flashlight and weapon light.
- Motion-matched player character (Game Animation Sample), first and third person, pistol, rifle,
  melee, rolls, vaulting and climbing.
- Zombie and wolf AI on the navmesh with cinematic finisher kills.
- Survival systems: hunger, thirst, health, battery, crafting, a base and save games.
- A scripted video pipeline (`tools/ue/cine`): autopilot gameplay, drone flights and Movie
  Render Queue in 4K.

## What is in this repository

| Folder | Contents |
| --- | --- |
| `tools/citygen` | the city generator (layout, districts, interiors, props) |
| `tools/ue` | the Unreal pipeline: import, materials (`hlsl/`), level build, and every gameplay system as Blueprint scripts (`bp/`); see `tools/ue/README.md` |
| `tools/ue/cine` | the showcase video tooling |
| `unreal` | the Unreal project file, config and C++ module |
| `legacy-godot` | the earlier Godot 4 prototype's scripts and shaders |

The Unreal `Content` folder (about 27 GB) is not included. Much of it comes from Fab/Marketplace
packs that may not be redistributed in source form: the Game Animation Sample, the MetaHumans
sample, the Animal Variety Pack and Paragon assets. The playable build in the Releases includes them
in cooked form, as their licence allows. To rebuild the project you need those packs from Fab, then
the steps in `tools/ue/README.md`.
