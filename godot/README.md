# Sunline City realism pipeline (Godot 4.7)

Godot is used as a tool to generate assets that the browser game loads. Nothing here ships as a Godot game.

Run a generator (from the repo root):

    Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_surfaces.gd

| Part | Script | Output |
|---|---|---|
| 1. Surfaces | `gen_surfaces.gd` | `models/tex/{asphalt,concrete,grass,sand}{,_n}.jpg` (512 px, seamless albedo + normal) |
| 2. Sky reflections | `gen_sky.gd` (needs a window: `--rendering-method mobile --resolution 64x64`) | `models/sky/{night,dawn,morning,noon,afternoon,sunset,overcast}_{0..5}.jpg` (256 px cube faces, three.js slot order px,nx,py,ny,pz,nz; three flips X so px holds the view toward -X) |
| 3. Pavers + water | `gen_part3.gd` | `models/tex/{brick,cobble}{,_n}.jpg` (2 m tiles), `models/tex/water_n.jpg` (ocean ripples) |
| 4. Facades | `gen_facades.gd` | `models/facade/{stucco,brick,office,glass}{,_em,_rm}.jpg` (512 px, 8 bays x 8 floors; _em = night windows, _rm = G roughness / B metalness) |
| 5. Plants | `gen_plants.gd` | `models/tex/frond.png` (RGBA palm frond, base at top), `leaves.png` (RGBA leaf cluster), `palm_bark.jpg`, `tree_bark.jpg` |
| 6. Mountains | `gen_rock.gd` | `models/tex/rock{,_n}.jpg` (neutral grey strata/cracks/lichen; the game's height colours tint it) |
| 7. Cars | `gen_car.gd` | `models/tex/tire_tread{,_n}.jpg` (wraps the tyre), `tire_wall{,_n}.jpg` (round sidewall), `plate.jpg` (plate background; the game prints 16 different plates on it) |
| 8. Forests | `gen_plants.gd` (pine, leaves_tint) | `models/tex/pine.png` (needles, ragged see-through lower edge), `leaves_tint.png` (bright leaves tinted by per-tree colours) |
| Terrain | built in the game (`terrainH`) | 16 m height grid: rolling hills + terraced cliff bands in open countryside; flat in cities, towns, farms, swamps, beaches and along roads |
| 9. Clouds | `gen_clouds.gd` | `models/tex/clouds.jpg` (R = billowy density, G = lighting: dark bellies, bright edges, self-shadow) |
| 10. Interiors | `gen_interiors.gd` | `models/tex/{parquet,marble,plaster,carpet}.jpg` (break-in houses + skyscraper lobby) |
| 11. Roofs | `gen_roofs.gd` | `models/tex/shingles.jpg` (neutral 3-tab shingles, tinted per house), `roofgravel.jpg` (flat roofs: gravel, tar seams, drains, stains) |
