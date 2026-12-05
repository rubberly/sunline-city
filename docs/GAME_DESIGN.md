# Sunline City: Game Design Plan (draft for approval)

Status: **approved direction (2026-12-04)**. Built so far: step 2 started (12 hand-keyed Blender clips: punch, kick, push, wave, hands up, jump, fall, knocked out, get up, stagger, bat swing, reload), step 3 (character switching) and step 4 (weapons: Gator Gear shop, fists, bat, pistol, SMG, pump shotgun, paintball gun, over-the-shoulder aiming, police shooting back). Change anything you want and I will build what we agree on.

**Decisions made:**
- **Tone:** lighthearted. Funny dialogue, over-the-top action, no gore.
- **Characters:** you can switch between all five crew members at any time.
- **Weapons:** yes. Guns and melee weapons, kept cartoon-clean: no blood, and people get knocked out rather than shown dying.

---

## 1. The pitch

**Sunline City** is an open-world crime-and-freedom game set on a sunny Gulf coast: a downtown, beach towns, swamps, the Keys and countryside hills. You can do almost anything you could do in real life. Underneath that is a story about a crew of five friends who get pulled into the city's underworld while trying to save the neighbourhood they grew up in.

It plays in the browser with no install, single-player or online with friends.

## 2. Design pillars

Every feature should serve at least one of these:

1. **Real-life freedom.** Walk, drive, fly, swim, work, rob, race, explore. Most things you'd expect to be able to do, you can.
2. **Real-world feel.** Physics, light, terrain and people behave like the real world, as tuned in the latest updates.
3. **A city that reacts.** People talk back, police respond to what you do, and your choices change your reputation and the neighbourhoods.
4. **Play together.** Everything you can do alone, you can do with friends online.

## 3. The setting (what already exists)

| Area | What's there | Story role |
|---|---|---|
| Downtown & Coral Financial District | Towers, Meridian Bank, police, hospital | Where the antagonist's money lives |
| Port Coral & Harbor Boardwalk | Second city, waterfront | The crew's home turf, under threat |
| Neighbourhoods: Willow Creek, Lakewood, Heron Point, Cypress Park, Bayview Estates, Bay Harbor | Houses you can break into, people at home | Safehouses, side jobs |
| Blackwater Swamp & Gator Bayou | Swamp, moonshine still, witch hut | Smuggling routes, hidden places |
| Sunline Keys & Gull Island | Islands, Overseas Causeway, Key Sol Bar | Late-game hideout, boat missions |
| Countryside hills | Roads over the hills, dirt jumps, trailers | Races, chases, stunts |
| Lantern Court Mall, Speedway, Gators Stadium, airport | Landmarks | Mission set pieces |

## 4. The cast

### The crew (the 5 existing characters, all playable)

**Character switching.** Hold **Tab** to open a wheel of the five faces and pick one. The camera pulls up into the sky, flies across the city and drops down onto that character, mid-way through whatever they were doing: Josh washing his car, Kate jogging the beach, Leonard chatting at the Key Sol Bar. Each character keeps their own money, car, outfit and location. While you're away, the others live their own day around the city.
- **In missions,** some jobs make you switch at key moments. For example, Sophie hacks the alarm while Josh waits in the getaway car, and you swap between them.
- **Online,** each friend takes one crew member. You can only switch to characters nobody else is playing.
- **Can't switch** during a police chase, or while in the air.

| Character | Role | Strengths | Personality |
|---|---|---|---|
| **Josh** | Driver | Best car handling, fastest stunt bonus | Cocky, loyal, always the getaway man |
| **Sophie** | Planner | Sees alarm systems, gets more from robberies | Calm, sharp, keeps the crew together |
| **Remy** | Mechanic | Upgrades cars cheaper, repairs on the go | Quiet, grew up at Sable Salvage |
| **Kate** | Runner | Sprint, climb, swim faster; best at chases on foot | Fearless, a former track star |
| **Leonard** | Talker | Calms police (lower wanted level), better prices from vendors | Smooth, the oldest, knows everyone |

Abilities are small bonuses. Any character can do everything.

### Contacts (they already phone you in the game)

- **Sal**: owner of Sable Salvage, the crew's mentor and fixer. Gives delivery and smuggling jobs.
- **Tina**: street-racing promoter who sets up races and stunt challenges.
- **Marco**: a gambler who bets you can't pull off crazy stunts.
- **Det. Ruiz**: an honest detective who needs help and later becomes your inside source.
- **Mom**: the crew's moral compass. Her errands are the gentle side jobs.

### Antagonist (new)

- **Victor Hale**: a developer buying up the Harbor Boardwalk to bulldoze it for luxury towers. He launders money through Meridian Bank and has police on his payroll.

## 5. The story: "Save the Boardwalk"

Three acts, about 15 main missions. Each act unlocks more of the map and more abilities.

### Act 1: Small Time (Port Coral, the neighbourhoods)

1. **Welcome Home**: tutorial. Drive, get Mom's groceries, meet the crew at the boardwalk.
2. **Salvage Run**: Sal's first delivery, from Sable Salvage to the Key Sol Bar. Teaches driving and the map.
3. **Eviction Notice**: Hale's men threaten the boardwalk shops. Your first chase.
4. **House Call**: a house robbery that shows Hale bribed the city council. Teaches stealth and the robbery system.
5. **Heat**: escape a 3-star police chase. Teaches the wanted system and hiding.

### Act 2: Moving Up (Downtown, swamps, hills)

6. **Swamp Route**: run smuggling boats through Blackwater Swamp for Sal.
7. **Over the Top**: Tina's race across the hill roads, finishing with a jump over a broken overpass.
8. **Inside Man**: protect Det. Ruiz's witness on the way from Gators Stadium to the station (the job exists already).
9. **Mall Rat**: steal Hale's ledgers from his office at Lantern Court Mall.
10. **Flight Plan**: fly the prop plane to photograph Hale's deal at the airport.
11. **Betrayal**: a cop on Hale's payroll ambushes the crew, and one crew member is arrested. This is the turning point.

### Act 3: The Big One (Coral Financial District, the Keys)

12. **Jailbreak**: get your friend out during a prison transfer on the Gulf Freeway.
13. **Hideout**: retreat to Gull Island and plan the job.
14. **The Meridian Job**: a multi-stage bank heist. Each crew member has a role: driver, hacker, lookout, muscle, talker.
15. **Last Stand at the Boardwalk**: expose Hale with his ledgers and the stolen money, then a final chase. The boardwalk is saved.

After the story, free roam continues with everything unlocked. Free Play (B) stays available the whole time.

## 6. Progression: what money is for

Right now money piles up with nothing to spend it on. The plan:

| Spend on | Examples | Effect |
|---|---|---|
| **Safehouses** | An apartment in each neighbourhood, a Keys beach house, a Gull Island hideout | Save point, respawn, change outfit, store cars |
| **Businesses** | Taco stand, Sable Salvage share, Key Sol Bar, car wash | Passive income every in-game day, plus business side missions |
| **Garage & cars** | Buy cars, or keep stolen ones in your garage | Cars you keep stay saved |
| **Car upgrades** (Remy's garage) | Engine, tyres, brakes, suspension, nitrous | These change the real physics numbers: power, grip, braking |
| **Outfits** | Clothing shops at the mall | The character looks change through Blender work |
| **Skills** (grow by doing) | Driving, stamina, swimming, flying, shooting | Small, steady improvements |

Prices should make the businesses worth buying after about 1–2 hours of play, and the Keys house a late-game goal.

## 7. Activities (repeatable, outside the story)

Already in the game: house robberies, store robberies, stunt jumps (4 overpasses, 12 trailers, ~9 dirt jumps), hidden places, jobs, vendors, the mall, flying, boats, races at the Speedway.

To add:
- **Street races** on the hill roads, organised by Tina with entry fees and betting.
- **Stunt challenges**: jump X metres or land Y seconds of air time. Marco bets on it.
- **Taxi / delivery / tow work**: honest money with a steady income.
- **Bounty hunting**: Det. Ruiz's side line.
- **Collectibles**: the 20+ hidden places, plus new ones such as photographs or graffiti tags.

## 7b. Weapons (lighthearted)

| Type | Weapons | Notes |
|---|---|---|
| Melee | Fists, baseball bat, golf club, pool cue | Knockdowns, no blood |
| Handguns | Pistol, revolver | Starting weapons |
| Automatic | SMG, assault rifle | Unlocked in Act 2 |
| Shotgun | Pump shotgun | Short range, knocks people and bins over |
| Fun / special | Paintball gun, stun gun, fireworks launcher | Non-lethal options that fit the tone |
| Thrown | Smoke bomb, water balloon, flash-bang | Escapes and distractions |

- **Buying:** a new original shop, *Gator Gear Sporting Goods*, with branches downtown and in Port Coral. Ammo is bought there too.
- **Aiming:** right mouse to aim with an over-the-shoulder camera, left mouse to fire, and the mouse wheel or keys 1–6 to change weapon (Q stays the radio, Tab is for character switching). Shooting from cars is allowed but less accurate.
- **Hit reactions:** people stumble, get knocked down and stay down (knocked out), or flee. Cars can be shot out (tyres, then smoke, then fire).
- **Police respond to gunfire:** firing a gun immediately adds a star, and shooting police adds two.
- **Shooting physics:** bullets travel in straight lines and hit whatever is in the way: cover works, windows break, and bins and props get knocked around once a physics engine is in.
- **Lighthearted tone:** cartoon-style hit effects (sparks, puffs of dust), no gore. Defeated enemies are "knocked out" with stars around their heads.

## 8. Police & reputation

- Keep the 5-star wanted system. Stars rise with crimes and drop when you hide or break line of sight.
- **Neighbourhood reputation (new):** helping locals (Mom's errands, stopping muggings) makes a neighbourhood friendly. People tip you off, and cops arrive slower there. Robbing your own neighbours makes them call the police faster.
- Leonard's talker ability can talk a 1-star stop down to nothing.

## 9. Online

- Your crew online: friends join as the other characters.
- Story missions can be played co-op, with each player taking a heist role.
- Shared world features (time of day, police chases) already sync.

## 10. Art & animation plan (needs Blender)

| Priority | Work | Why |
|---|---|---|
| 1 | Motion-capture clips for the 5 characters: punch, kick, sit, wave, hands up, steal, climb, jump, fall, push | Replaces stiff code-driven arm and leg poses |
| 2 | New car models (sedan, SUV, coupe, pickup, van, taxi, police) with opening doors | Cars are on screen the most |
| 3 | Outfits and looks for the crew, and varied NPCs | Character identity, less crowd repetition |
| 4 | Victor Hale, Sal, Tina, Marco and Ruiz as real characters | Needed for story cutscenes |
| 5 | Pre-baked lighting on landmarks (boardwalk, mall, bank) | Big visual improvement at low cost |

## 11. Build order (each step committed and deployed, like before)

1. Approve this plan. Blender setup and a test export.
2. Character animations (priority 1 above), including aim, shoot, reload and knocked-out poses.
3. Character switching between the five (Tab wheel, sky-camera transition, each keeps their own state).
4. Weapons: Gator Gear shop, pistol and bat first, aiming, hit reactions, police response.
5. Money sinks: safehouses, garage, car upgrades.
6. Act 1 missions, one per update.
7. New car models.
8. Act 2, then Act 3, with Blender characters for the contacts and Hale.
9. Online co-op for missions.

## 12. Questions for you

Answered 2026-12-04: lighthearted tone, switch between all five, weapons included.

Still open:
1. **Antagonist:** is Victor Hale the developer the right villain, or do you have another idea?
2. **Anything you want added or removed?**
