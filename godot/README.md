# Sunline City realism pipeline (Godot 4.7)

Godot is used as a tool to generate assets that the browser game loads. Nothing here ships as a Godot game.

Run a generator (from the repo root):

    Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_surfaces.gd

| Part | Script | Output |
|---|---|---|
| 1. Surfaces | `gen_surfaces.gd` | `models/tex/{asphalt,concrete,grass,sand}{,_n}.jpg` (512 px, seamless albedo + normal) |
