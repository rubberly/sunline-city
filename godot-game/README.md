# Sunline City — Godot version

The browser game's island rebuilt in Godot 4.7 (Forward+). The world layout comes from the browser game (`world.json`: terrain heights, coast, roads, highways, buildings, mountains), so both versions share the same map.

**Play:** double-click `Play Sunline City.bat` (Godot 4.7.2 in `Downloads\godot`).

| Key | Action |
|---|---|
| WASD | move |
| Shift | run |
| Space | jump |
| Mouse (click to capture) | look |
| F | fly camera on/off (Space up, Ctrl down) |
| Esc | release the mouse |

What's in it so far:
- Terrain shader: stylized grass with colour drift, dirt patches, triplanar rock cliffs with strata, beach sand, swamp mud, paved downtown, all with normal maps
- Mountains and beaches built into the height map, heightmap collision
- Ocean with drifting ripples, depth colour (turquoise shallows to deep blue) and shoreline foam
- Downtown grid roads, countryside roads, highways on pillars
- Downtown buildings with facades, suburban houses with pitched roofs, towers, public buildings
- ~6,300 stylized trees with wind, a field of grass blades around the player
- Sky, sun shadows, SSAO, glow, fog, ACES tone mapping

Screenshot mode for testing: `Godot_v4.7.2-stable_win64_console.exe --path godot-game -- shot=out.png pos=x,y,z look=x,y,z frames=150`
