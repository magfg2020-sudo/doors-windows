# Doors and Windows

A free Blender add-on: click a wall and a door or window is there, with its opening cut into the wall.

![A yellow house with a blue door and white windows](docs/hero.jpg)

## Install

Blender 4.2 or newer.

1. Download [`doors_windows-1.0.0.zip`](release/doors_windows-1.0.0.zip) (don't unpack it).
2. Drag it into Blender, or use *Edit > Preferences > Get Extensions > ⌄ > Install from Disk*.

## Use

1. Press **N** in the 3D Viewport and open the **Doors** tab.
2. Press **Click to Place Doors** or **Click to Place Windows**.
3. Click on walls. An outline shows where the next one goes. Backspace removes the last one, Enter, right click or Esc finishes.

The add-on measures the wall thickness, stands doors on the floor and lines windows up with each other.

![Seven styles and a plain opening in a wall](docs/styles.jpg)

| Button | What it does |
|---|---|
| Click to Place Doors / Windows | Every click cuts an opening and fills it. |
| Click to Cut Openings | Cuts the wall and adds nothing. |
| Without a Wall | One at the 3D cursor. It cuts nothing. |
| Move with a Click | Puts the active one somewhere else, also on another wall. |
| Same for All Selected | Gives the settings of the active one to the others. |
| Remove and Close the Wall | The same as deleting it with X. |
| Make Plain Mesh | Ends the settings, to model on by hand. The hole stays. |

**Open** is the opening angle. Hover over it and press I to keyframe it. It works on computers without the add-on.

![A room with a glazed door standing open](docs/inside.jpg)

## Good to know

- G slides a door or window along its wall. Shift+D copies it with its own hole.
- The wall is never changed: the holes are one Boolean modifier on it.
- Walls must be mesh objects. Boxes, flat planes and walls with a Solidify modifier work. A solid block gets a recess instead of a hole.
- Sizes assume real units: 1 Blender unit is 1 m at the default unit scale.
- With 30 windows in one wall a change takes about a third of a second.
- No arched openings and no sliding doors yet.
- Your own materials in the four slots (frame, leaves, glass, metal) stay when you change settings.

The people in the pictures are from [Scale People](https://github.com/magfg2020-sudo/scale-people), another free add-on. For balconies and stairs: [Railings and Fences](https://github.com/magfg2020-sudo/railings-fences). For the roof: [Roofs](https://github.com/magfg2020-sudo/roofs). For the shelves inside: [Books on Shelves](https://github.com/magfg2020-sudo/books-on-shelves). For the terrace: [String Lights and Garlands](https://github.com/magfg2020-sudo/string-lights). New: [Paths and Paving](https://github.com/magfg2020-sudo/paths-paving) lays cobbles, bricks and slabs. New: [Curtains and Blinds](https://github.com/magfg2020-sudo/curtains-blinds) hangs curtains at your windows.

Want to do it with Blender's own tools? [Cut windows and doors into a wall](https://magfg2020-sudo.github.io/people-silhouettes/windows-in-a-wall.html), with a free .blend file.

## Tests

`bash test/run.sh` builds the zip and runs all tests in two Blender versions, with real mouse clicks. The paths to Blender are at the top of the file.

The code was written with the help of AI. License: GPL-3.0-or-later. Found a fault? [Open an issue](https://github.com/magfg2020-sudo/doors-windows/issues).
