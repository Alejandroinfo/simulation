# Town Simulation — The Envoy

A single-town, agent-based simulation where you play as a diplomatic envoy sent to stabilize a struggling settlement. The town runs on its own — citizens work, factions scheme, crises brew — and you intervene through a terminal interface, making decisions that ripple through the simulation day by day.

---

## What is this

The town of Aldenmoor (or whatever you name it) has 150 citizens, 5 competing factions, a brewing crisis, a rival envoy with their own agenda, and an economy that lives and dies by production and consumption of 7 resources. None of it waits for you.

You start in the civic district with 500 gold and a reputation of 40 out of 100. From there, you decide what matters: do you invest in the treasury, build bonds with citizens, craft preparation items against the coming drought, or spend your days exposing the villain siphoning wealth from the market? Every action costs time. Every day the crisis clock ticks closer.

The simulation is not a puzzle with a solution. It is a system that responds to what you do and what you ignore.

---

## Files

```
classes.py      All data models: enums, dataclasses, global tables
engine.py       Simulation: town generator + Engine that runs each day
player.py       Player actions and their mechanical effects
cli.py          Terminal interface with tab autocomplete
dashboard.html  Live visual dashboard (reads world_state.json every 2s)
world_state.json  Auto-generated snapshot, shared between CLI and dashboard
```

---

## Setup

```bash
# Clone or download the five .py files and dashboard.html into one folder

# Start the simulation
python cli.py

# Optional: custom town
python cli.py --name "Awesome Ville" --population 120 --seed 7

# Optional flags
--width   10   (grid width, default 10)
--height  10   (grid height, default 10)
```

To use the visual dashboard alongside the terminal, open a second terminal in the same folder and run a local server:

```bash
python -m http.server 8080
```

Then open `http://localhost:8080/dashboard.html` in a browser. It refreshes automatically every 2 seconds as you play.

---

## Districts

The town is divided into six zones. Your position determines what actions you can take.

| District | Buildings | Actions available here |
|---|---|---|
| **farming** | farms, mines | fund_harvest, craft, buy, sell |
| **market** | market, workshop, tavern | buy, sell, craft, bid, auction, negotiate |
| **civic** | hall, school, temple | invest, withdraw, build, organize_watch, negotiate |
| **military** | barracks | recruit_militia, organize_watch, build |
| **healing** | hospital | heal, craft, donate |
| **slums** | houses, tavern | expose, inspire_hero, encourage, talk |

Some actions work anywhere: `observe`, `scout`, `talk`, `nearby`, `move`, `investigate`, `craft`, `use_item`.

Move with:
```
move market
move healing
move farming
```

---

## Core loop

A typical session looks like this:

```
run 10              → skip to day 10, see what happened
status              → read the current situation
nearby              → see who's around and what you can do here
investigate         → get intel on the crisis, rival, hostile factions
scout               → find the villain, identify shortages
move slums
talk elena          → build a bond (partial name works, tab completes)
expose elena        → if you found her as a villain via scout
move civic
invest 200          → 5% return in 5 days
move farming
craft scholars_tome → prepare for the coming collapse
use_item scholars   → double hero effectiveness for 5 days
```

---

## Citizens

The town has 150 citizens at start. Each has:

- Health, happiness, energy (0–100)
- Wealth that accumulates or erodes daily
- An occupation that determines what they produce and where they work
- 2–3 personality traits (cooperative, aggressive, altruistic, selfish, etc.)
- Skills (farming, medicine, combat, trading, etc.) that affect production quality
- A district where they work, matching their occupation

One citizen is designated a **hero** at generation — they quietly improve stability and happiness around them each day. One is a **villain** — they steal wealth and erode stability each day unless silenced or exposed.

You never see IDs. You refer to citizens by name:

```
talk marc           → finds Marc Nash (or asks which Marc if there are several)
encourage pierce
heal kira
expose mira
inspire_hero elena
```

If a name is ambiguous:
```
[town]> talk marc
  Multiple matches for 'marc':
  1. Marc Irwin [HERO] (teacher)
  2. Marc Vale (teacher)
  3. Marc Stone (farmer)
  Pick a number: 1
```

---

## Resources

Seven resources circulate through the economy:

| Resource | Who produces it | Why it matters |
|---|---|---|
| food | farmers | consumed daily by every citizen; shortage = health loss |
| water | farmers, partially | consumed daily; drought drains it to zero |
| wood | craftsmen | crafting ingredient |
| stone | miners | crafting ingredient, building cost |
| gold | merchants, miners | wages, investments, auction bids |
| medicine | doctors | consumed by sick and elderly; plague burns through it |
| knowledge | teachers, students | crafting ingredient for preparation items |

Resources are not just counters. They feed into crafting, which feeds into crisis preparation, which determines how bad things get when the clock runs out.

---

## Crafting

Recipes consume town resources and produce items you carry. Use `craft` to see what's available:

```
[town]> craft
  [✓] healing_potion — Heals 3 random citizens by 30hp (helps vs plague)
      needs: medicine:5, knowledge:2
  [ ] water_cache — Stores 200u water against drought (helps vs drought)
      needs: water:100, wood:20
  [✓] food_cache — Stores 160u food against famine (helps vs famine)
      needs: food:80, wood:15
  [✓] fortification_kit — Halves crime wave damage (helps vs crime_wave)
      needs: stone:20, wood:15
  [✓] militia_arms — Militia +20 strength for 10 days (helps vs crime_wave)
      needs: stone:15, wood:10
  [✓] scholars_tome — Hero abilities doubled for 5 days
      needs: knowledge:30, wood:5
  ...
```

`[✓]` means the town has enough resources right now. `[ ]` means it doesn't.

Craft an item:
```
craft water_cache     → costs 2 days, consumes resources from town stock
use_item water        → applies the effect immediately
```

The key insight: `investigate` tells you what crisis is coming. The crisis type determines which items help. Crafting is how you convert idle resources into resilience before the damage hits.

---

## Crisis system

One crisis is always brewing. You can see it with `investigate`:

```
[town]> investigate
  APPROACHING: collapse in 8 days (severity: 1.1)
    Prepare: scholars_tome, Council Writ
    Use 'craft' to make preparation items.
```

The crisis clock counts down. At 8 days remaining, warning signs start appearing in the news feed ("Tax collectors are being harassed."). At 0, the crisis activates and deals damage for 5 consecutive days, then resolves and a new one begins.

**Crisis types and what hurts:**

| Crisis | Effect during 5-day phase | Best preparation |
|---|---|---|
| drought | drains water supply to 25% | water_cache, Water Purifier artifact |
| plague | random citizens lose 10–30 HP | healing_potion, medicine_stockpile |
| famine | drains food, everyone loses HP | food_cache, Ancient Plow artifact |
| crime wave | lowers stability, steals wealth | fortification_kit, militia_arms |
| collapse | increases corruption, drains stability | scholars_tome, Council Writ artifact |

The severity multiplier (0.8–1.4) scales all damage. You can see it in `investigate`.

---

## Factions

Five factions form from occupation groups:

- **Farmers Guild** — farmers and miners
- **Merchants Circle** — merchants
- **Craftsmen Union** — craftsmen
- **Scholar Society** — teachers, students, priests
- **Military Order** — soldiers and doctors

Every 3 days the engine runs a round of the iterated prisoner's dilemma between two random factions. Each faction decides to cooperate or defect based on their current cooperativeness score and recent history — if someone defected against them last time, they're less likely to cooperate this time.

You can broker peace:
```
move civic
negotiate farmers merchants
```

A successful negotiation raises cooperativeness for both parties. It requires good diplomacy skill and reputation. The faction panel in the dashboard shows current mood (trusting / cautious / hostile) and the last interaction.

---

## Rival Envoy

Between day 15 and 25, a rival envoy arrives with 300 gold and a hidden agenda:

- **destabilize** — spreads discontent among citizens daily
- **enrich** — skims from the town treasury
- **compete** — builds their own reputation to undermine yours

The rival bids at every auction, always 10% above the current highest bid. If they win items like Sealed Letter or Spy's Dossier, they use them against you.

Check on them:
```
rival               → see their goal, gold, recent actions
investigate         → included in the intel report
expose_rival        → requires bonds with at least 3 citizens; silences them for 8 days
```

You can't expose the rival without witnesses. Building bonds through `talk` and `encourage` first is not optional — it's groundwork.

---

## Auctions

Every 10 days an auction opens with 3–5 items from a pool of 14. It runs for 3 days. Citizens bid automatically each day. The rival bids aggressively.

```
[town]> auction
  === AUCTION — closes Day 24 (1 day left) ===
  [1] Water Purifier (artifact)
      Wells produce 50% more water
      Current bid: 160g by nobody | Base: 160g
  [2] Builder's Blueprint (artifact)
      Building costs 25% less
      Current bid: 132g by ~Gareth Frost | Base: 130g
  [3] Council Writ (influence)
      +0.15 stability instantly
      Current bid: 142g by nobody | Base: 170g
  ...

bid 1 175           → outbid for the Water Purifier
claim               → collect items you won after auction closes
```

Items fall into three categories:

- **Tools** — permanent boosts to your skills (trade, diplomacy, leadership)
- **Artifacts** — placed in the town, boost production permanently (Ancient Plow: +25% food)
- **Influence** — one-use items (Noble Signet: +25 reputation; Sealed Letter: silences a villain)

Artifact effects persist as long as you hold them. If the rival wins one, they don't benefit — but you lose the option.

---

## Investments

```
move civic
invest 300          → locked for 5 days, returns 315g (5%)
finances            → see your ledger
withdraw            → collect if matured (full return) or early (80% back)
```

Investments also contribute to town stability and reduce corruption slightly while they're active. They're not just passive income — they're a civic signal.

---

## Key commands

```
run <N>             Advance N days
step                Advance 1 day with full event detail
status              Full town overview
nearby              Who's here, what you can do in this district
observe             Detailed town survey (1 day)
scout               Active search: villains, hero candidates, shortages (1 day)
talk <name>         Build bond with a citizen (1 day)
move <district>     Travel to another district (free)
investigate         Crisis intel, rival activity, hostile factions (1 day)
craft               List all recipes with availability
craft <recipe>      Craft an item (2 days)
use_item <name>     Apply a crafted item from inventory (1 day)
donate <res> <N>    Give resources to town (reputation boost)
invest <N>          Lock gold for 5 days at 5% return [civic]
negotiate <f1> <f2> Broker faction peace [civic or market]
expose <name>       Reveal a villain publicly (2 days)
inspire_hero <name> Elevate a citizen to hero status (needs bond ≥ 0.6, rep ≥ 55)
auction             See active auction lots
bid <slot> <N>      Place a bid
claim               Collect auction winnings
expose_rival        Silence the rival (needs 3 bonded witnesses)
build <building>    Construct a building in current district (3 days)
journal             Your action history with outcomes
chronicle [N]       Detailed log of a specific day
diff <a> <b>        Compare two days side by side
grid                Visual district map
list [occupation]   Browse citizens
person <name>       Full profile of one citizen
news [N]            Last N news items
finances            Investment ledger
player              Your stats and inventory
help                All commands
```

Tab autocomplete works on: citizen names, resources, districts, recipes, buildings, faction names.

---

## Dashboard panels

The dashboard (`dashboard.html`) shows the same state the CLI operates on, updated every 2 seconds.

**Main column (left):**
- Vitals strip — happiness, health, stability, treasury at a glance
- Action panel — chips for every action available in your current district; crisis-relevant actions are highlighted in yellow
- Resources table — stock, price, and surplus/ok/LOW status per resource
- Occupations — bar chart of how many citizens work each job
- District map — color-coded grid; your current district is outlined
- Citizens table — top 30 by wealth with HP, joy, role
- Happiness sparkline — trend from the chronicle

**Sidebar (right):**
- Envoy — your skills, active perks, crafted items, investments, recent actions
- Crisis — type, days remaining, progress bar, list of helpful items; hidden when no crisis is imminent
- Auction — live bids on each lot, commands to bid; hidden when no auction is active
- Factions — cooperativeness bar and last interaction for each faction
- Crafting — all 8 recipes with ✓/✗ based on current town stock; crisis-relevant recipes marked with ★
- Rival — appears when the rival has arrived; shows goal, gold, recent actions
- Specials — active heroes and villains
- News — last 15 events, color-coded by type

---

## How the simulation runs

Each day (`step`) executes in this fixed order:

1. **Production** — every citizen produces resources based on occupation, skill, and building quality
2. **Consumption** — every citizen consumes 1 food + 1 water; shortages cause health loss
3. **Economy** — wages calculated, taxes collected, prices adjusted by supply/demand ratio, Gini index updated
4. **Faction game** — every 3 days, two factions play a round of iterated prisoner's dilemma
5. **Random events** — 12% chance of a random event (festival, drought, plague, market crash, etc.)
6. **Heroes and villains** — heroes improve stability and happiness; villains steal and erode stability
7. **Crisis clock** — countdown decrements; warnings appear at ≤8 days; active crisis deals daily damage
8. **Auction** — opens on tick%10==1; citizen AI bids; rival bids; closes at day_close
9. **Rival** — takes one action per day according to their goal
10. **Aging** — citizens age; those over 50 slowly decline; health ≤ 0 means death
11. **Chronicle** — snapshot saved for diff, sparkline, and history

Your actions happen between steps. `run 10` advances 10 full cycles. Single commands like `talk`, `invest`, or `craft` advance only the days their action costs.

---

## Architecture

```
classes.py
│  Enums: Terrain, District, BuildingKind, Occupation, Trait,
│         Resource, EventKind, SpecialRole, CrisisType
│  Dataclasses: Cell, Person, Economy, Military, CraftedItem,
│               AuctionLot, AuctionState, Investment, Crisis,
│               Faction, Rival, Town
│  Global tables: PRODUCES, DAILY_WAGE, RECIPES, AUCTION_POOL,
│                 DISTRICT_ACTIONS, DISTRICT_BUILDINGS
│  Helper: cell_district(x, y, w, h) → District
│
engine.py
│  generate_town(name, width, height, population_size, seed) → Town
│  Engine.step()  → runs one full simulation day
│  Engine.run(N)  → runs N days, returns chronicle entries
│
player.py
│  ActionResult  → what every action returns (success, narrative, days_spent)
│  Player        → gold, reputation, skills, inventory, investments, bonds
│  Actions       → all playable commands, each returning ActionResult
│
cli.py
│  TownCLI(cmd.Cmd) → one do_X method per command
│  _resolve(query)  → name disambiguation with interactive list
│  _print(result)   → advances engine, prints narrative, exports JSON
│  _export()        → writes world_state.json after each action
│
dashboard.html
   load()           → fetch world_state.json every 2 seconds
   render(data)     → dispatches to panel-specific render functions
   renderActionPanel() → district-aware action chips with crisis highlights
   renderCrafting()    → ✓/✗ calculated from live resource stock
```

---

## Example session

```
> python cli.py --name "Millhaven" --seed 13

run 15
  → Day 11: AUCTION — 4 items up for bid (closes Day 14)
  → Day 13: WARNING — Well water levels are dropping.
  → Day 15: RIVAL — Brennan Vale has arrived (goal: enrich)

investigate
  → Drought in 6 days (severity: 1.3)
  → Prepare: water_cache, Water Purifier
  → Rival: Brennan Vale, skimming from treasury

move farming
craft water_cache
  → Costs 2 days. Town loses 100 water + 20 wood.

move market
auction
  → [3] Water Purifier — current bid: 148g by nobody
bid 3 155
  → Bid placed. Closes tomorrow.

run 1
  → Auction closed. The Envoy won Water Purifier for 155g.

claim
  → Water Purifier claimed. Wells now produce 50% more water.

move slums
talk brennan
  → Bond: 0.15. He seems nervous. Something unsettles you.

scout
  → SUSPECT: Elena Oldham (merchant) in market — traits: selfish, aggressive

run 6
  → Day 22: CRISIS — DROUGHT has struck Millhaven!
  → (Water Purifier reduces drought damage by 50%)
  → Day 24: CRISIS OVER — The drought has passed.

move civic
invest 250
negotiate farmers merchants
  → Brokered agreement. Both factions more cooperative.

expose_rival
  → Need bond with 3 citizens first. Currently: 1.
```

---

## Tips

**Build bonds early.** `talk` costs only 1 day and a bond above 0.6 unlocks `inspire_hero` and makes `expose_rival` possible. Most late-game actions depend on trust built in the first 15 days.

**`investigate` before `craft`.** Don't spend resources on random preparation. Investigate first, see what crisis type is coming, then craft exactly what helps.

**Watch the auction for crisis-specific items.** Each item in the pool has a `crisis_type` tag. The dashboard highlights them. The rival is also watching.

**Move to the right district.** You cannot `invest` in the market or `heal` in the military district. `nearby` shows what's available where you are.

**The rival arrives between day 15 and 25.** You have that window to build 3+ bonds before they show up. Prioritize bonds if you plan to silence them.

**Factions punish repeated betrayal.** A faction that has been defected against twice in a row will stop cooperating entirely. `negotiate` is more effective before relations collapse than after.

**Early withdrawal from investments costs 20%.** The 5-day lock is real. Don't invest money you might need for an auction that opens in 2 days.
