from __future__ import annotations
import random
from collections.abc import Generator
from classes import (
    Town, Person, Cell, Economy, Military, Faction, Crisis, CrisisType,
    AuctionState, AuctionLot, Rival, AUCTION_POOL,
    Terrain, BuildingKind, District, Occupation, Trait, Resource,
    EventKind, SpecialRole, PRODUCES, DAILY_WAGE,
    FIRST_NAMES, LAST_NAMES, cell_district,
    ChronicleEntry, DayNumber,
)

def generate_town(
    name: str = "Aldenmoor",
    width: int = 10,
    height: int = 10,
    population_size: int = 150,
    seed: int = 42,
) -> Town:
    random.seed(seed)
    town = Town(name=name, width=width, height=height)

    grid: list[list[Cell]] = []
    for y in range(height):
        row: list[Cell] = []
        for x in range(width):
            d = cell_district(x, y, width, height)
            terrains = {
                District.FARMING: [Terrain.PLAINS, Terrain.PLAINS, Terrain.FOREST],
                District.SLUMS:   [Terrain.PLAINS, Terrain.PLAINS],
                District.MARKET:  [Terrain.PLAINS, Terrain.RIVER],
                District.CIVIC:   [Terrain.PLAINS, Terrain.PLAINS, Terrain.FOREST],
                District.MILITARY:[Terrain.PLAINS, Terrain.MOUNTAIN],
                District.HEALING: [Terrain.PLAINS, Terrain.FOREST],
            }
            t = random.choice(terrains.get(d, [Terrain.PLAINS]))
            row.append(Cell(x=x, y=y, terrain=t, district=d))
        grid.append(row)

    required = [
        (BuildingKind.HALL,     District.CIVIC),
        (BuildingKind.MARKET,   District.MARKET),
        (BuildingKind.HOSPITAL, District.HEALING),
        (BuildingKind.SCHOOL,   District.CIVIC),
        (BuildingKind.BARRACKS, District.MILITARY),
        (BuildingKind.TEMPLE,   District.CIVIC),
        (BuildingKind.WORKSHOP, District.MARKET),
        (BuildingKind.FARM,     District.FARMING),
        (BuildingKind.MINE,     District.FARMING),
        (BuildingKind.TAVERN,   District.SLUMS),
    ]
    placed: set[tuple[int,int]] = set()
    for bk, district in required:
        candidates = [(x,y) for y in range(height) for x in range(width)
                      if grid[y][x].district == district and (x,y) not in placed]
        if candidates:
            x, y = random.choice(candidates)
            grid[y][x].building = bk
            grid[y][x].building_level = random.choices([1,2,3], weights=[50,35,15])[0]
            placed.add((x,y))

    optional = {
        District.FARMING: [(BuildingKind.FARM,0.35),(BuildingKind.MINE,0.15)],
        District.SLUMS:   [(BuildingKind.HOUSE,0.55),(BuildingKind.TAVERN,0.10)],
        District.MARKET:  [(BuildingKind.MARKET,0.15),(BuildingKind.WORKSHOP,0.25)],
        District.CIVIC:   [(BuildingKind.SCHOOL,0.20),(BuildingKind.TEMPLE,0.15)],
        District.MILITARY:[(BuildingKind.BARRACKS,0.40)],
        District.HEALING: [(BuildingKind.HOSPITAL,0.30)],
    }
    for y in range(height):
        for x in range(width):
            if (x,y) in placed: continue
            d = grid[y][x].district
            for bk, prob in optional.get(d, []):
                if random.random() < prob:
                    grid[y][x].building = bk
                    grid[y][x].building_level = random.choices([1,2,3], weights=[60,30,10])[0]
                    placed.add((x,y)); break
    town.grid = grid

    base = {
        Resource.FOOD:4.0, Resource.WATER:3.0, Resource.WOOD:7.0,
        Resource.STONE:9.0, Resource.GOLD:45.0, Resource.MEDICINE:22.0,
        Resource.KNOWLEDGE:18.0,
    }
    town.economy.prices = {r.value: p*random.uniform(0.85, 1.15) for r,p in base.items()}
    for r in Resource:
        town.economy.stock[r.value] = population_size * random.uniform(3.0, 6.0)

    occ_pool = (
        [Occupation.FARMER]*22 + [Occupation.MINER]*10 + [Occupation.CRAFTSMAN]*12 +
        [Occupation.MERCHANT]*8 + [Occupation.SOLDIER]*6 + [Occupation.DOCTOR]*4 +
        [Occupation.TEACHER]*5 + [Occupation.STUDENT]*9 + [Occupation.PRIEST]*3 +
        [Occupation.UNEMPLOYED]*14 + [Occupation.CRIMINAL]*3
    )
    skill_map = {
        Occupation.FARMER:["farming","endurance"], Occupation.MINER:["mining","endurance"],
        Occupation.CRAFTSMAN:["crafting","engineering"],
        Occupation.MERCHANT:["trading","negotiation"],
        Occupation.SOLDIER:["combat","tactics"], Occupation.DOCTOR:["medicine","biology"],
        Occupation.TEACHER:["teaching","academia"], Occupation.STUDENT:["academia","research"],
        Occupation.PRIEST:["rhetoric","academia"],
        Occupation.UNEMPLOYED:[], Occupation.CRIMINAL:["stealth","intimidation"],
    }
    all_skills = [
        "farming","mining","crafting","trading","negotiation","combat","medicine",
        "teaching","academia","research","engineering","rhetoric","stealth",
        "intimidation","endurance","leadership","diplomacy",
    ]
    district_cells: dict[District, list[tuple[int,int]]] = {}
    for d in District:
        district_cells[d] = [(x,y) for y in range(height) for x in range(width)
                              if grid[y][x].district == d]
    occ_district = {
        Occupation.FARMER:District.FARMING, Occupation.MINER:District.FARMING,
        Occupation.MERCHANT:District.MARKET, Occupation.CRAFTSMAN:District.MARKET,
        Occupation.DOCTOR:District.HEALING, Occupation.SOLDIER:District.MILITARY,
        Occupation.TEACHER:District.CIVIC, Occupation.PRIEST:District.CIVIC,
        Occupation.STUDENT:District.CIVIC, Occupation.UNEMPLOYED:District.SLUMS,
        Occupation.CRIMINAL:District.SLUMS,
    }
    trait_pool = list(Trait)

    for _ in range(population_size):
        age = random.randint(16, 70)
        occ = (random.choices([Occupation.STUDENT, Occupation.UNEMPLOYED, Occupation.FARMER],
                               weights=[50,30,20])[0]
               if age < 22 else random.choice(occ_pool))
        primary = skill_map.get(occ, [])
        skills = {s: min(100.0, max(0.0, random.gauss(62,14) if s in primary else random.gauss(25,18)))
                  for s in all_skills}
        base_w = DAILY_WAGE[occ]
        pid = str(random.randint(10000, 99999))
        home_d = District.SLUMS if random.random() < 0.5 else District.FARMING
        work_d = occ_district.get(occ, District.CIVIC)
        home_cells = district_cells.get(home_d, [(0,0)])
        work_cells = district_cells.get(work_d, [(0,0)])
        p = Person(
            id=pid, name=random.choice(FIRST_NAMES)+" "+random.choice(LAST_NAMES),
            age=float(age), occupation=occ,
            home=random.choice(home_cells), work=random.choice(work_cells),
            health=max(10.0, min(100.0, random.gauss(74, 14))),
            happiness=max(5.0, min(100.0, random.gauss(58, 18))),
            energy=max(10.0, min(100.0, random.gauss(76, 12))),
            wealth=max(0.0, base_w*random.uniform(8, 35)),
            income=base_w*random.uniform(0.85, 1.15),
            expenses=base_w*random.uniform(0.55, 0.85),
            traits=random.sample(trait_pool, random.randint(2,3)),
            skills=skills,
        )
        town.population.append(p)

    hc = [p for p in town.population
          if Trait.ALTRUISTIC in p.traits or Trait.CHARISMATIC in p.traits]
    hero = random.choice(hc if hc else town.population)
    hero.role = SpecialRole.HERO
    hero.special_ability = random.choice([
        "inspires courage in those around them",
        "heals the sick with extraordinary skill",
        "exposes corruption wherever it hides",
        "predicts bad harvests days in advance",
    ])
    vc = [p for p in town.population
          if (Trait.SELFISH in p.traits or Trait.AGGRESSIVE in p.traits) and p is not hero]
    villain = random.choice(vc if vc else [p for p in town.population if p is not hero])
    villain.role = SpecialRole.VILLAIN
    villain.special_ability = random.choice([
        "extorts merchants under cover of night",
        "slowly poisons the water supply",
        "recruits criminals from the shadows",
        "manipulates market prices for profit",
    ])

    town.military.soldiers = len([p for p in town.population if p.occupation == Occupation.SOLDIER])

    town.factions = [
        Faction("Farmers Guild",    ["farmer","miner"],              cooperativeness=0.65, power=200.0),
        Faction("Merchants Circle", ["merchant"],                    cooperativeness=0.55, power=300.0),
        Faction("Craftsmen Union",  ["craftsman"],                   cooperativeness=0.60, power=180.0),
        Faction("Scholar Society",  ["teacher","student","priest"],   cooperativeness=0.70, power=150.0),
        Faction("Military Order",   ["soldier","doctor"],             cooperativeness=0.75, power=250.0),
    ]

    town.crisis = Crisis(
        type=random.choice(list(CrisisType)),
        days_until=random.randint(20, 35),
        severity=random.uniform(0.8, 1.4),
    )
    town.rival_arrive_day = random.randint(15, 25)
    town.push_news(name + " was founded with " + str(population_size) + " inhabitants.")
    return town

class Engine:
    def __init__(self, town: Town) -> None:
        self.town = town
        self._deaths: list[str] = []
        self._events: list[str] = []
        self._games:  list[str] = []
        self._faction_events: list[str] = []

    def step(self) -> None:
        t = self.town; t.tick += 1
        self._deaths.clear(); self._events.clear()
        self._games.clear(); self._faction_events.clear()
        self._production()
        self._consumption()
        self._economy()
        self._faction_game()
        self._random_events()
        self._heroes_villains()
        self._advance_crisis()
        self._run_auction()
        self._rival_act()
        self._aging()
        self._record_chronicle()

    def run(self, days: int) -> Generator[ChronicleEntry, None, None]:
        for _ in range(days):
            self.step()
            if self.town.chronicle:
                yield self.town.chronicle[-1]

    def _production(self) -> None:
        t = self.town
        farm_boost  = t.artifacts.get("farm_boost", 1.0)
        med_boost   = t.artifacts.get("med_prod",   1.0)
        water_boost = t.artifacts.get("water_prod", 1.0)
        skill_for: dict[str, str] = {
            Resource.FOOD.value:"farming", Resource.WATER.value:"farming",
            Resource.STONE.value:"mining", Resource.GOLD.value:"trading",
            Resource.WOOD.value:"crafting", Resource.MEDICINE.value:"medicine",
            Resource.KNOWLEDGE.value:"academia",
        }
        for p in t.population:
            if p.energy < 10: continue
            for res_val, base in PRODUCES.get(p.occupation, {}).items():
                sk  = p.skills.get(skill_for.get(res_val, "endurance"), 30.0)
                mult = 0.5 + sk / 100.0
                wc = t.cell(*p.work)
                bm = {
                    BuildingKind.FARM:1.4, BuildingKind.MINE:1.3,
                    BuildingKind.WORKSHOP:1.2, BuildingKind.MARKET:1.2,
                }.get(wc.building if wc else BuildingKind.EMPTY, 1.0)
                if res_val == Resource.FOOD.value:      bm *= farm_boost
                if res_val == Resource.MEDICINE.value:  bm *= med_boost
                if res_val == Resource.WATER.value:     bm *= water_boost
                res = Resource(res_val)
                t.economy.add(res, base * mult * bm * random.uniform(0.85, 1.15))

    def _consumption(self) -> None:
        t = self.town
        for p in t.population:
            gf = t.economy.consume(Resource.FOOD,  1.0)
            gw = t.economy.consume(Resource.WATER, 1.0)
            if gf < 1.0: p.health -= 2.5*(1-gf); p.happiness -= 3.0
            else:         p.health = p.health + 1.2
            if gw < 1.0: p.health -= 1.5
            if p.health < 40 or p.age > 55:
                t.economy.consume(Resource.MEDICINE, 0.1)

    def _economy(self) -> None:
        t = self.town
        total = 0.0; ws: list[float] = []
        disc = t.artifacts.get("price_disc", 1.0)
        for p in t.population:
            inc  = p.income * (1.0 - t.economy.corruption*0.3) * random.uniform(0.9, 1.1) * disc
            tax  = inc * t.economy.tax_rate
            take = inc - tax - p.expenses
            p.wealth = max(0.0, p.wealth + take)
            t.economy.treasury += tax; total += inc; ws.append(p.wealth)
            if p.wealth > 200: p.happiness = p.happiness + 0.3
            elif p.wealth < 10: p.happiness = p.happiness - 0.5
        t.economy.gdp = total
        if ws and sum(ws) > 0:
            n = len(ws); s = sorted(ws)
            t.economy.gini = 2*sum((i+1)*w for i,w in enumerate(s)) / (n*sum(s)) - (n+1)/n
        for r in Resource:
            stock = t.economy.stock.get(r.value, 1.0)
            old   = t.economy.prices.get(r.value, 5.0)
            ratio = len(t.population) / max(stock, 0.1)
            t.economy.prices[r.value] = max(0.5, old*(0.92 + 0.16*ratio))

    def _faction_game(self) -> None:
        t = self.town
        if t.tick % 3 != 0 or len(t.factions) < 2: return
        f1, f2 = random.sample(t.factions, 2)
        betrayals_by_f2 = sum(1 for h in f1.history[-3:]
                              if h.get("vs") == f2.name and h.get("opponent_action") == "defect")
        betrayals_by_f1 = sum(1 for h in f2.history[-3:]
                              if h.get("vs") == f1.name and h.get("opponent_action") == "defect")
        eff_coop1 = max(0.1, f1.cooperativeness - betrayals_by_f2 * 0.12)
        eff_coop2 = max(0.1, f2.cooperativeness - betrayals_by_f1 * 0.12)
        a1 = "cooperate" if random.random() < eff_coop1 else "defect"
        a2 = "cooperate" if random.random() < eff_coop2 else "defect"
        payoffs = {
            ("cooperate","cooperate"): (3.0, 3.0),
            ("cooperate","defect"):    (0.0, 5.0),
            ("defect","cooperate"):    (5.0, 0.0),
            ("defect","defect"):       (1.0, 1.0),
        }
        pf1, pf2 = payoffs[(a1, a2)]
        f1.power = max(50, f1.power + pf1*8); f2.power = max(50, f2.power + pf2*8)
        f1.cooperativeness = max(0.1, min(0.9, f1.cooperativeness + (0.01 if a2=="cooperate" else -0.04)))
        f2.cooperativeness = max(0.1, min(0.9, f2.cooperativeness + (0.01 if a1=="cooperate" else -0.04)))
        f1.history.append({"tick":t.tick,"vs":f2.name,"action":a1,"opponent_action":a2,"gain":pf1})
        f2.history.append({"tick":t.tick,"vs":f1.name,"action":a2,"opponent_action":a1,"gain":pf2})
        outcome = (
            "both cooperated — mutual gain" if a1==a2=="cooperate" else
            "both defected — mutual loss"   if a1==a2=="defect"    else
            f1.name+" exploited "+f2.name   if a1=="defect"        else
            f2.name+" exploited "+f1.name
        )
        desc = f1.name+" vs "+f2.name+": "+outcome+" ("+str(pf1)+"/"+str(pf2)+" pts)"
        self._games.append(desc); t.push_news("[FACTIONS] "+desc)

    def _random_events(self) -> None:
        t = self.town
        if random.random() > 0.12: return
        candidates = [
            (EventKind.FESTIVAL,    3.0 + (t.avg_happiness()>65)*2),
            (EventKind.GOOD_HARVEST,2.0),
            (EventKind.MARKET_BOOM, 1.5),
            (EventKind.MARKET_CRASH,1.0 + (t.stability<0.5)*1.5),
            (EventKind.CRIME_WAVE,  1.0 + len(t.villains())*1.5),
            (EventKind.BRAWL,       1.0 + (t.avg_happiness()<40)*2),
            (EventKind.DROUGHT,     0.6 + (t.economy.get(Resource.WATER)<len(t.population))*2),
            (EventKind.PLAGUE,      0.4 + (t.avg_health()<50)*2),
            (EventKind.FIRE,        0.5),
            (EventKind.DISCOVERY,   0.8),
        ]
        kinds, wts = zip(*candidates)
        self._apply_event(random.choices(kinds, weights=wts)[0])

    def _apply_event(self, kind: EventKind) -> None:
        t = self.town; mag = random.uniform(0.8, 1.5)
        desc_map = {
            EventKind.FESTIVAL:    "A lively festival fills the streets.",
            EventKind.GOOD_HARVEST:"This year's harvest is extraordinary.",
            EventKind.MARKET_BOOM: "Merchants announce an unprecedented boom.",
            EventKind.MARKET_CRASH:"Prices collapse and panic spreads.",
            EventKind.CRIME_WAVE:  "A wave of theft shakes the town.",
            EventKind.BRAWL:       "A tavern brawl leaves several injured.",
            EventKind.DROUGHT:     "Weeks without rain drain water reserves.",
            EventKind.PLAGUE:      "A mysterious illness spreads.",
            EventKind.FIRE:        "Fire breaks out in the neighbourhood.",
            EventKind.DISCOVERY:   "A scholar announces a breakthrough.",
        }
        desc = desc_map.get(kind, "Something happens.")
        if kind == EventKind.FESTIVAL:
            for p in t.population: p.happiness = p.happiness + random.uniform(4,12)*mag
            t.economy.treasury += 50*mag
        elif kind == EventKind.GOOD_HARVEST:
            t.economy.add(Resource.FOOD, len(t.population)*4*mag)
            for p in t.population: p.happiness = p.happiness + 5*mag
        elif kind == EventKind.MARKET_BOOM:
            t.economy.treasury *= 1 + 0.15*mag
            for p in t.population: p.wealth *= 1 + 0.08*mag
        elif kind == EventKind.MARKET_CRASH:
            t.economy.treasury *= 1 - 0.12*mag
            for p in t.population:
                p.wealth *= 1 - 0.10*mag; p.happiness = p.happiness - 8*mag
        elif kind == EventKind.CRIME_WAVE:
            resist = 0.5 if t.effect_active("crime_resist") else 1.0
            t.stability = max(0.1, t.stability - 0.06*mag*resist)
            for p in random.sample(t.population, min(15, len(t.population))):
                p.wealth = max(0.0, p.wealth - random.uniform(5,25)*mag*resist)
                p.happiness = p.happiness - 5*mag
        elif kind == EventKind.BRAWL:
            for p in random.sample(t.population, min(6, len(t.population))):
                p.health = p.health - random.uniform(5,20)*mag
                p.happiness = p.happiness - 5*mag
        elif kind == EventKind.DROUGHT:
            reserve = t.active_effects.pop("water_reserve", 0)
            water_saved = min(reserve, len(t.population)*3)
            t.economy.stock[Resource.WATER.value] = max(0.0, t.economy.get(Resource.WATER)*0.25 + water_saved)
            for p in t.population: p.happiness = p.happiness - 6*mag
            if water_saved > 0: desc += " (Water Cache reduced damage!)"
        elif kind == EventKind.PLAGUE:
            for p in t.population:
                if random.random() < 0.30*mag:
                    p.health = p.health - random.uniform(10,30)
                    p.happiness = p.happiness - 8
        elif kind == EventKind.FIRE:
            bldgs = [c for row in t.grid for c in row if c.building != BuildingKind.EMPTY]
            if bldgs:
                v = random.choice(bldgs)
                desc = "Fire destroys "+v.building.value+" at ("+str(v.x)+","+str(v.y)+")."
                v.building = BuildingKind.EMPTY
            for p in random.sample(t.population, min(8, len(t.population))):
                p.health = p.health - random.uniform(3,12)*mag
                p.happiness = p.happiness - 8*mag
        elif kind == EventKind.DISCOVERY:
            t.economy.add(Resource.KNOWLEDGE, 80*mag); t.stability = min(1.0, t.stability + 0.03)
        self._events.append(desc); t.push_news(kind.value.upper()+": "+desc)

    def _heroes_villains(self) -> None:
        t = self.town
        hero_boost = 2.0 if t.effect_active("hero_boost") else 1.0
        for hero in t.heroes():
            t.stability = min(1.0, t.stability + 0.003*hero_boost)
            for nb in random.sample(t.population, min(6, len(t.population))):
                nb.happiness = nb.happiness + 0.8*hero_boost
                nb.health    = nb.health    + 0.4*hero_boost
            if random.random() < 0.04:
                t.push_news("HERO: "+hero.name+" acts — "+hero.special_ability+".")
        for v in t.villains():
            if t.tick <= v.silenced_until: continue
            t.stability = max(0.05, t.stability - 0.005)
            target = random.choice(t.population)
            stolen = min(target.wealth*0.05, 8.0)
            target.wealth -= stolen; target.happiness = target.happiness - 1.5
            if random.random() < 0.03:
                t.push_news("VILLAIN: "+v.name+" acts — "+v.special_ability+".")

    def _advance_crisis(self) -> None:
        t = self.town
        if t.crisis is None or t.crisis.resolved:
            t.crisis = Crisis(
                type=random.choice(list(CrisisType)),
                days_until=random.randint(25,45),
                severity=random.uniform(0.8,1.4),
            )
            return
        if t.crisis.active:
            c = t.crisis; c.days_active += 1
            self._apply_crisis_damage(c)
            if c.days_active >= 5:
                c.resolved = True
                t.push_news("CRISIS OVER: The "+c.type.value+" has passed.")
            return
        t.crisis.days_until -= 1
        dtl = t.crisis.days_until
        if 1 <= dtl <= 8 and random.random() < 0.45:
            warns = t.crisis.WARNINGS.get(t.crisis.type, [])
            if warns: t.push_news("WARNING: "+random.choice(warns))
        if dtl <= 0:
            t.crisis.active = True
            t.push_news("CRISIS: "+t.crisis.type.value.upper()+" has struck "+t.name+"!")

    def _apply_crisis_damage(self, c: Crisis) -> None:
        t = self.town; mag = c.severity
        if c.type == CrisisType.DROUGHT:
            t.economy.stock[Resource.WATER.value] *= 0.60
            for p in t.population: p.happiness = p.happiness - 2*mag
        elif c.type == CrisisType.PLAGUE:
            for p in t.population:
                if random.random() < 0.15*mag:
                    p.health = p.health - random.uniform(5,15)
        elif c.type == CrisisType.FAMINE:
            t.economy.stock[Resource.FOOD.value] *= 0.50
            for p in t.population:
                p.health = p.health - 1.5*mag; p.happiness = p.happiness - 3
        elif c.type == CrisisType.CRIME:
            t.stability = max(0.05, t.stability - 0.04*mag)
            for p in random.sample(t.population, min(20, len(t.population))):
                p.wealth = max(0.0, p.wealth - random.uniform(3,12)*mag)
        elif c.type == CrisisType.COLLAPSE:
            t.stability = max(0.05, t.stability - 0.06*mag)
            t.economy.corruption += 0.01*mag

    def _run_auction(self) -> None:
        t = self.town
        if t.tick % 10 == 1 and (t.auction is None or t.auction.closed):
            pool_copy = list(AUCTION_POOL); random.shuffle(pool_copy)
            chosen = pool_copy[:random.randint(3,5)]
            lots = [
                AuctionLot(
                    slot=i+1, name=x["name"], category=x["cat"], description=x["desc"],
                    effect_stat=x["stat"], effect_value=x["val"], crisis_type=x["crisis"],
                    base_bid=x["bid"], current_bid=x["bid"]*random.uniform(0.8,1.0),
                )
                for i,x in enumerate(chosen)
            ]
            t.auction = AuctionState(day_open=t.tick, day_close=t.tick+3, lots=lots)
            t.push_news("AUCTION: "+str(len(lots))+" items up for bid! Closes Day "+str(t.tick+3)+". Type 'auction' to see.")
            return
        if t.auction is None or t.auction.closed: return
        if t.tick >= t.auction.day_close:
            self._close_auction(); return
        for lot in t.auction.lots:
            if lot.won_by: continue
            wealthy = [p for p in t.population if p.wealth > lot.current_bid*1.08]
            if wealthy and random.random() < 0.25:
                bidder = random.choice(wealthy)
                bid = lot.current_bid * random.uniform(1.05, 1.18)
                if bid <= bidder.wealth*0.6:
                    lot.current_bid = round(bid,1); lot.current_bidder = bidder.name
        if t.rival and t.rival.gold > 0:
            for lot in t.auction.lots:
                if lot.won_by: continue
                if t.rival.gold > lot.current_bid*1.1 and random.random() < 0.2:
                    lot.current_bid = round(lot.current_bid*1.10, 1)
                    lot.current_bidder = "~"+t.rival.name

    def _close_auction(self) -> None:
        t = self.town
        if not t.auction: return
        for lot in t.auction.lots:
            if lot.won_by: continue
            if not lot.current_bidder:
                lot.won_by = "nobody"; continue

            if lot.current_bidder.startswith("~"):
                lot.won_by = lot.current_bidder[1:]
                lot.won_bid = lot.current_bid
                t.push_news("AUCTION: "+lot.won_by+" (rival) acquired "+lot.name+".")

            elif lot.current_bidder == "The Envoy":
                lot.won_by = "The Envoy"
                lot.won_bid = lot.current_bid
                t.push_news("AUCTION: The Envoy won "+lot.name+
                            " for "+str(round(lot.current_bid))+"g. Use 'claim' to collect.")

            else:
                winner = next((p for p in t.population if p.name == lot.current_bidder), None)
                if winner:
                    winner.wealth -= lot.current_bid
                    lot.won_by = winner.name
                    lot.won_bid = lot.current_bid
                    t.push_news("AUCTION: "+winner.name+" won "+lot.name+
                                " for "+str(round(lot.current_bid))+"g.")
                else:
                    lot.won_by = "nobody"

        t.auction.closed = True

    def _rival_act(self) -> None:
        t = self.town
        if t.rival is None:
            if t.tick >= t.rival_arrive_day:
                goal = random.choice(["destabilize","enrich","compete"])
                t.rival = Rival(
                    name=random.choice(FIRST_NAMES)+" "+random.choice(LAST_NAMES),
                    goal=goal, day_arrived=t.tick,
                    district=random.choice(["market","civic","slums"]),
                )
                t.push_news("RIVAL: "+t.rival.name+" has arrived in "+t.name+
                            " (goal: "+goal+"). Watch them.")
            return
        rv = t.rival; rv.days_active += 1
        if t.tick <= rv.silenced_until: return
        if rv.goal == "destabilize" and random.random() < 0.3:
            target = random.choice(t.population)
            target.happiness = target.happiness - random.uniform(2,7)
            t.stability = max(0.05, t.stability - 0.005)
            rv.log.append("Day "+str(t.tick)+": Spread discontent among citizens.")
        elif rv.goal == "enrich" and random.random() < 0.25:
            stolen = min(t.economy.treasury*0.02, random.uniform(15,40))
            t.economy.treasury = max(0, t.economy.treasury - stolen); rv.gold += stolen*0.8
            rv.log.append("Day "+str(t.tick)+": Skimmed "+str(round(stolen))+"g from treasury.")
        elif rv.goal == "compete" and random.random() < 0.2:
            p = random.choice(t.population)
            p.happiness = p.happiness + 5; rv.reputation = min(100.0, rv.reputation + 1)
            rv.log.append("Day "+str(t.tick)+": Won favour with "+p.name+".")

    def _aging(self) -> None:
        t = self.town
        for p in t.population:
            p.age += 1/365.0
            if p.age > 50: p.health = p.health - 0.08
        dead = [p for p in t.population if p.health <= 0]
        for p in dead:
            t.population.remove(p)
            rt = " ["+p.role.value+"]" if p.role != SpecialRole.NONE else ""
            self._deaths.append(p.name+rt+" ("+str(round(p.age))+"y)")
            t.push_news("OBITUARY: "+p.name+rt+", "+str(round(p.age))+"y, has died.")

    def _record_chronicle(self) -> None:
        t = self.town
        entry: ChronicleEntry = {
            "tick":t.tick, "population":len(t.population),
            "avg_happiness":round(t.avg_happiness(),1),
            "avg_health":round(t.avg_health(),1),
            "treasury":round(t.economy.treasury,1),
            "gdp":round(t.economy.gdp,1),
            "stability":round(t.stability,3),
            "food":round(t.economy.get(Resource.FOOD),1),
            "water":round(t.economy.get(Resource.WATER),1),
            "events":list(self._events),
            "deaths":list(self._deaths),
            "games":list(self._games),
            "faction_events":list(self._faction_events),
        }
        t.chronicle.append(entry)
        if len(t.chronicle) > 365: t.chronicle.pop(0)
