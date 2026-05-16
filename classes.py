from __future__ import annotations
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import TypedDict, TypeAlias, ClassVar

PersonId:      TypeAlias = str
GoldAmount:    TypeAlias = float
DayNumber:     TypeAlias = int
BondLevel:     TypeAlias = float
ResourceStock: TypeAlias = dict[str, float]
SkillMap:      TypeAlias = dict[str, float]

class PersonSnapshot(TypedDict):
    id:         str
    name:       str
    age:        float
    occupation: str
    health:     float
    happiness:  float
    wealth:     float
    traits:     list[str]
    role:       str
    district:   str

class ChronicleEntry(TypedDict):
    tick:          int
    population:    int
    avg_happiness: float
    avg_health:    float
    treasury:      float
    gdp:           float
    stability:     float
    food:          float
    water:         float
    events:        list[str]
    deaths:        list[str]
    games:         list[str]
    faction_events:list[str]

class CrisisData(TypedDict):
    type:      str
    days_until:int
    active:    bool
    severity:  float

class Terrain(Enum):
    PLAINS="plains"; FOREST="forest"; MOUNTAIN="mountain"; RIVER="river"

class District(Enum):
    FARMING="farming"; MARKET="market"; CIVIC="civic"
    MILITARY="military"; HEALING="healing"; SLUMS="slums"

class BuildingKind(Enum):
    EMPTY="empty"; HOUSE="house"; FARM="farm"; MARKET="market"; SCHOOL="school"
    TAVERN="tavern"; BARRACKS="barracks"; HOSPITAL="hospital"; WORKSHOP="workshop"
    HALL="hall"; MINE="mine"; TEMPLE="temple"

class Occupation(Enum):
    FARMER="farmer"; MINER="miner"; CRAFTSMAN="craftsman"; MERCHANT="merchant"
    SOLDIER="soldier"; DOCTOR="doctor"; TEACHER="teacher"; STUDENT="student"
    PRIEST="priest"; UNEMPLOYED="unemployed"; CRIMINAL="criminal"

class Trait(Enum):
    COOPERATIVE="cooperative"; AGGRESSIVE="aggressive"; ALTRUISTIC="altruistic"
    SELFISH="selfish"; CHARISMATIC="charismatic"; CAUTIOUS="cautious"
    INNOVATIVE="innovative"; LOYAL="loyal"

class Resource(Enum):
    FOOD="food"; WATER="water"; WOOD="wood"; STONE="stone"
    GOLD="gold"; MEDICINE="medicine"; KNOWLEDGE="knowledge"

class EventKind(Enum):
    FESTIVAL="festival"; MARKET_BOOM="market_boom"; MARKET_CRASH="market_crash"
    CRIME_WAVE="crime_wave"; PLAGUE="plague"; DROUGHT="drought"; FIRE="fire"
    GOOD_HARVEST="good_harvest"; BRAWL="brawl"; DISCOVERY="discovery"

class SpecialRole(Enum):
    NONE="none"; HERO="hero"; VILLAIN="villain"

class CrisisType(Enum):
    DROUGHT="drought"; PLAGUE="plague"; FAMINE="famine"
    CRIME="crime_wave"; COLLAPSE="collapse"

PRODUCES: dict[Occupation, ResourceStock] = {
    Occupation.FARMER:    {Resource.FOOD.value:8.0, Resource.WATER.value:1.0},
    Occupation.MINER:     {Resource.STONE.value:4.0, Resource.GOLD.value:0.5},
    Occupation.CRAFTSMAN: {Resource.WOOD.value:3.0, Resource.STONE.value:1.0},
    Occupation.MERCHANT:  {Resource.GOLD.value:2.0},
    Occupation.DOCTOR:    {Resource.MEDICINE.value:3.0},
    Occupation.TEACHER:   {Resource.KNOWLEDGE.value:3.0},
    Occupation.STUDENT:   {Resource.KNOWLEDGE.value:1.0},
    Occupation.SOLDIER:   {},
    Occupation.PRIEST:    {Resource.KNOWLEDGE.value:0.5},
    Occupation.UNEMPLOYED:{Resource.FOOD.value:0.5},
    Occupation.CRIMINAL:  {},
}
DAILY_WAGE: dict[Occupation, float] = {
    Occupation.FARMER:12.0, Occupation.MINER:16.0, Occupation.CRAFTSMAN:18.0,
    Occupation.MERCHANT:25.0, Occupation.DOCTOR:32.0, Occupation.TEACHER:20.0,
    Occupation.STUDENT:4.0, Occupation.SOLDIER:14.0, Occupation.PRIEST:10.0,
    Occupation.UNEMPLOYED:3.0, Occupation.CRIMINAL:9.0,
}
BUILDING_ICONS: dict[BuildingKind, str] = {
    BuildingKind.EMPTY:".", BuildingKind.HOUSE:"H", BuildingKind.FARM:"F",
    BuildingKind.MARKET:"$", BuildingKind.SCHOOL:"S", BuildingKind.TAVERN:"T",
    BuildingKind.BARRACKS:"B", BuildingKind.HOSPITAL:"+", BuildingKind.WORKSHOP:"W",
    BuildingKind.HALL:"A", BuildingKind.MINE:"M", BuildingKind.TEMPLE:"X",
}
DISTRICT_BUILDINGS: dict[District, list[BuildingKind]] = {
    District.FARMING: [BuildingKind.FARM, BuildingKind.MINE],
    District.MARKET:  [BuildingKind.MARKET, BuildingKind.WORKSHOP, BuildingKind.TAVERN],
    District.CIVIC:   [BuildingKind.HALL, BuildingKind.SCHOOL, BuildingKind.TEMPLE],
    District.MILITARY:[BuildingKind.BARRACKS],
    District.HEALING: [BuildingKind.HOSPITAL],
    District.SLUMS:   [BuildingKind.HOUSE, BuildingKind.TAVERN],
}
DISTRICT_ACTIONS: dict[District, list[str]] = {
    District.FARMING: ["fund_harvest","craft","buy","sell"],
    District.MARKET:  ["buy","sell","craft","bid","auction_status","negotiate"],
    District.CIVIC:   ["invest","withdraw","build","organize_watch","negotiate"],
    District.MILITARY:["recruit_militia","organize_watch","build"],
    District.HEALING: ["heal","craft","donate"],
    District.SLUMS:   ["expose","inspire_hero","encourage","talk"],
}
GLOBAL_ACTIONS: list[str] = [
    "observe","scout","talk","encourage","nearby","move","player","status",
    "news","list","find","investigate","journal","finances","craft","use_item",
]

RECIPES: dict[str, dict] = {
    "healing_potion":    {"inputs":{Resource.MEDICINE:80,  Resource.KNOWLEDGE:30},
                          "crisis":"plague",     "desc":"Heals 3 random citizens by 40hp",
                          "stat":"heal_group",   "val":40.0},
    "water_cache":       {"inputs":{Resource.WATER:150,    Resource.WOOD:80},
                          "crisis":"drought",    "desc":"Stores 300u water against drought",
                          "stat":"water_reserve","val":300.0},
    "food_cache":        {"inputs":{Resource.FOOD:400,     Resource.WOOD:60},
                          "crisis":"famine",     "desc":"Stores 400u food against famine",
                          "stat":"food_reserve", "val":400.0},
    "fortification_kit": {"inputs":{Resource.STONE:200,    Resource.WOOD:120},
                          "crisis":"crime_wave", "desc":"Halves crime wave damage for 7 days",
                          "stat":"crime_resist", "val":0.5},
    "medicine_stockpile":{"inputs":{Resource.MEDICINE:120, Resource.KNOWLEDGE:50},
                          "crisis":"plague",     "desc":"Adds 120u medicine to town stock",
                          "stat":"med_boost",    "val":120.0},
    "militia_arms":      {"inputs":{Resource.STONE:150,    Resource.WOOD:100},
                          "crisis":"crime_wave", "desc":"Militia +20 strength for 10 days",
                          "stat":"mil_boost",    "val":20.0},
    "scholars_tome":     {"inputs":{Resource.KNOWLEDGE:250,Resource.WOOD:50},
                          "crisis":"",           "desc":"Hero abilities doubled for 5 days",
                          "stat":"hero_boost",   "val":2.0},
    "trade_goods":       {"inputs":{Resource.GOLD:60,Resource.WOOD:40,Resource.STONE:20},
                          "crisis":"",           "desc":"Worth +100g at next auction",
                          "stat":"auction_gold", "val":100.0},
}

AUCTION_POOL: list[dict] = [
    {"name":"Merchant's Ledger",   "cat":"tool",     "desc":"+15 trade skill (permanent)",       "stat":"trade",      "val":15.0, "crisis":"",          "bid":80},
    {"name":"Healer's Satchel",    "cat":"tool",     "desc":"heal costs 0g for 10 days",         "stat":"free_heal",  "val":10.0, "crisis":"plague",    "bid":100},
    {"name":"Captain's Horn",      "cat":"tool",     "desc":"organize_watch 30% cheaper",        "stat":"watch_disc", "val":0.30, "crisis":"crime_wave","bid":90},
    {"name":"Scholar's Quill",     "cat":"tool",     "desc":"+20 diplomacy (permanent)",         "stat":"diplomacy",  "val":20.0, "crisis":"",          "bid":110},
    {"name":"Commander's Badge",   "cat":"tool",     "desc":"+20 leadership (permanent)",        "stat":"leadership", "val":20.0, "crisis":"crime_wave","bid":95},
    {"name":"Ancient Plow",         "cat":"artifact", "desc":"Farms produce 25% more food",       "stat":"farm_boost", "val":1.25, "crisis":"famine",    "bid":150},
    {"name":"Alchemist's Furnace", "cat":"artifact", "desc":"Hospital makes 2x medicine",        "stat":"med_prod",   "val":2.0,  "crisis":"plague",    "bid":180},
    {"name":"Water Purifier",       "cat":"artifact", "desc":"Wells produce 50% more water",      "stat":"water_prod", "val":1.5,  "crisis":"drought",   "bid":160},
    {"name":"Trade Charter",        "cat":"artifact", "desc":"Market prices 10% better",          "stat":"price_disc", "val":0.9,  "crisis":"",          "bid":120},
    {"name":"Builder's Blueprint", "cat":"artifact", "desc":"Building costs 25% less",           "stat":"build_disc", "val":0.75, "crisis":"",          "bid":130},
    {"name":"Noble Signet",         "cat":"influence","desc":"+25 reputation (one use)",           "stat":"rep_boost",  "val":25.0, "crisis":"",          "bid":200},
    {"name":"Sealed Letter",        "cat":"influence","desc":"Silence a villain for 5 days",       "stat":"silence",    "val":5.0,  "crisis":"crime_wave","bid":160},
    {"name":"Spy's Dossier",       "cat":"influence","desc":"Reveals villain's next 3 actions",  "stat":"reveal",     "val":3.0,  "crisis":"",          "bid":140},
    {"name":"Council Writ",         "cat":"influence","desc":"+0.15 stability instantly",          "stat":"stability",  "val":0.15, "crisis":"collapse",  "bid":170},
]

FIRST_NAMES: list[str] = [
    "Aldric","Brynn","Cara","Dante","Elena","Finn","Gemma","Hadwin","Iris","Jasper",
    "Kira","Leon","Mira","Nolan","Opal","Pierce","Quinn","Rosa","Silas","Tara",
    "Una","Victor","Wren","Asha","Brennan","Cleo","Elio","Fiona","Gareth","Hana",
    "Ivan","Jade","Luna","Marc","Nadia","Owen","Petra","Remy","Sage","Theo",
]
LAST_NAMES: list[str] = [
    "Ashford","Blackwood","Crane","Dusk","Ember","Frost","Gale","Hawke","Irwin",
    "Jarrow","Kael","Lorne","Merrow","Nash","Oldham","Pike","Quill","Raven",
    "Stone","Thorn","Vale","Yore",
]

def cell_district(x: int, y: int, w: int, h: int) -> District:
    if x < w*0.4:
        return District.FARMING if y < h*0.5 else District.SLUMS
    elif x < w*0.7:
        return District.MARKET if y < h*0.5 else District.CIVIC
    else:
        return District.MILITARY if y < h*0.5 else District.HEALING

_CLAMPED_ATTRS: dict[str, tuple[float, float]] = {
    "health":    (0.0, 100.0),
    "happiness": (0.0, 100.0),
    "energy":    (0.0, 100.0),
}

@dataclass
class Cell:
    x: int; y: int
    terrain: Terrain = Terrain.PLAINS
    building: BuildingKind = BuildingKind.EMPTY
    building_level: int = 1
    district: District = District.CIVIC

    def icon(self) -> str:
        return BUILDING_ICONS.get(self.building, "?")

@dataclass
class Person:
    id: PersonId; name: str; age: float
    occupation: Occupation; home: tuple[int,int]; work: tuple[int,int]
    health: float = 75.0; happiness: float = 60.0; energy: float = 80.0
    wealth: GoldAmount = 50.0; income: GoldAmount = 12.0; expenses: GoldAmount = 9.0
    traits: list[Trait] = field(default_factory=list)
    skills: SkillMap = field(default_factory=dict)
    role: SpecialRole = SpecialRole.NONE
    special_ability: str = ""
    relationships: dict[PersonId, float] = field(default_factory=dict)
    log: list[str] = field(default_factory=list)
    silenced_until: DayNumber = 0

    def __setattr__(self, name: str, value: object) -> None:
        if name in _CLAMPED_ATTRS:
            lo, hi = _CLAMPED_ATTRS[name]
            value = max(lo, min(hi, float(value)))
        object.__setattr__(self, name, value)

    def is_hero(self) -> bool:    return self.role == SpecialRole.HERO
    def is_villain(self) -> bool: return self.role == SpecialRole.VILLAIN

    def cooperativeness(self) -> float:
        s = 0.5
        if Trait.COOPERATIVE  in self.traits: s += 0.20
        if Trait.ALTRUISTIC   in self.traits: s += 0.15
        if Trait.SELFISH      in self.traits: s -= 0.20
        if Trait.AGGRESSIVE   in self.traits: s -= 0.15
        if self.is_hero():    s += 0.20
        if self.is_villain(): s -= 0.30
        return max(0.0, min(1.0, s))

    def record(self, msg: str) -> None:
        self.log.append(msg)
        if len(self.log) > 20: self.log.pop(0)

@dataclass
class Economy:
    treasury: GoldAmount = 600.0
    tax_rate: float = 0.10
    prices: ResourceStock = field(default_factory=dict)
    stock:  ResourceStock = field(default_factory=dict)
    gdp: float = 0.0; gini: float = 0.35; corruption: float = 0.10

    def price(self, r: Resource) -> float:
        return self.prices.get(r.value, 5.0)
    def add(self, r: Resource, v: float) -> None:
        self.stock[r.value] = max(0.0, self.stock.get(r.value, 0.0) + v)
    def consume(self, r: Resource, v: float) -> float:
        have = self.stock.get(r.value, 0.0)
        used = min(have, v)
        self.stock[r.value] = have - used
        return used
    def get(self, r: Resource) -> float:
        return self.stock.get(r.value, 0.0)

@dataclass
class Military:
    soldiers: int = 0; strength: float = 30.0
    morale: float = 0.75; equipment: int = 1
    boost_until: DayNumber = 0; boost_amount: float = 0.0

    def power(self, tick: DayNumber = 0) -> float:
        s = self.strength
        if tick > 0 and tick <= self.boost_until: s += self.boost_amount
        return self.soldiers * s * self.morale * self.equipment

@dataclass
class CraftedItem:
    name: str; effect_stat: str; effect_value: float
    uses: int = 1; crisis_type: str = ""; description: str = ""; category: str = "crafted"

@dataclass
class AuctionLot:
    slot: int; name: str; category: str; description: str
    effect_stat: str; effect_value: float; crisis_type: str
    base_bid: GoldAmount; current_bid: GoldAmount = 0.0
    current_bidder: str = ""; won_by: str = ""; won_bid: GoldAmount = 0.0

    def to_dict(self) -> dict:
        return {
            "slot":self.slot, "name":self.name, "cat":self.category,
            "desc":self.description, "effect_stat":self.effect_stat,
            "effect_value":self.effect_value, "crisis_type":self.crisis_type,
            "base_bid":self.base_bid, "current_bid":round(self.current_bid, 1),
            "current_bidder":self.current_bidder,
            "won_by":self.won_by, "won_bid":round(self.won_bid, 1),
        }

@dataclass
class AuctionState:
    day_open: DayNumber; day_close: DayNumber
    lots: list[AuctionLot] = field(default_factory=list)
    closed: bool = False

    def to_dict(self) -> dict:
        return {
            "day_open":self.day_open, "day_close":self.day_close,
            "closed":self.closed, "lots":[l.to_dict() for l in self.lots],
        }

@dataclass
class Investment:
    amount: GoldAmount; day_in: DayNumber; day_matures: DayNumber
    rate: float = 0.05; returned: bool = False

    def expected_return(self) -> GoldAmount:
        return round(self.amount * (1 + self.rate), 1)

@dataclass
class Crisis:
    type: CrisisType; days_until: int; severity: float = 1.0
    active: bool = False; resolved: bool = False; days_active: int = 0

    WARNINGS: ClassVar[dict[CrisisType, list[str]]] = {
        CrisisType.DROUGHT:  ["Well water levels are dropping.",
                              "Farmers report dry soil. Rain hasn't come."],
        CrisisType.PLAGUE:   ["Several citizens look feverish.",
                              "A foul smell spreads near the hospital."],
        CrisisType.FAMINE:   ["Food stores are depleting faster than usual.",
                              "Beggars have appeared at the market gates."],
        CrisisType.CRIME:    ["Petty theft is on the rise.",
                              "Citizens report feeling unsafe at night."],
        CrisisType.COLLAPSE: ["Citizens question the council openly.",
                              "Tax collectors are being harassed."],
    }
    CRISIS_ITEMS: ClassVar[dict[CrisisType, list[str]]] = {
        CrisisType.DROUGHT: ["water_cache","Water Purifier"],
        CrisisType.PLAGUE:  ["healing_potion","medicine_stockpile","Healer's Satchel","Alchemist's Furnace"],
        CrisisType.FAMINE:  ["food_cache","Ancient Plow"],
        CrisisType.CRIME:   ["fortification_kit","militia_arms","Captain's Horn","Sealed Letter","Commander's Badge"],
        CrisisType.COLLAPSE:["scholars_tome","Council Writ"],
    }

@dataclass
class Faction:
    name: str; occ_values: list[str]
    cooperativeness: float = 0.55; power: float = 100.0
    history: list[dict] = field(default_factory=list)

    def mood(self) -> str:
        if self.cooperativeness > 0.65: return "trusting"
        elif self.cooperativeness > 0.40: return "cautious"
        else: return "hostile"

    def to_dict(self) -> dict:
        return {
            "name":self.name,
            "cooperativeness":round(self.cooperativeness, 2),
            "power":round(self.power, 1),
            "mood":self.mood(),
            "history":self.history[-3:],
        }

@dataclass
class Rival:
    name: str; goal: str
    gold: GoldAmount = 300.0; reputation: float = 30.0; district: str = "market"
    day_arrived: DayNumber = 0; days_active: int = 0
    log: list[str] = field(default_factory=list)
    silenced_until: DayNumber = 0

    def to_dict(self) -> dict:
        return {
            "name":self.name, "goal":self.goal,
            "gold":round(self.gold, 1), "reputation":round(self.reputation, 1),
            "district":self.district, "days_active":self.days_active,
            "log":self.log[-5:],
        }

@dataclass
class Town:
    name: str; width: int; height: int
    grid: list[list[Cell]] = field(default_factory=list)
    population: list[Person] = field(default_factory=list)
    economy: Economy = field(default_factory=Economy)
    military: Military = field(default_factory=Military)
    stability: float = 0.75
    tick: DayNumber = 0
    events: list[str] = field(default_factory=list)
    news: list[str] = field(default_factory=list)
    chronicle: list[ChronicleEntry] = field(default_factory=list)
    factions: list[Faction] = field(default_factory=list)
    crisis: Crisis | None = None
    auction: AuctionState | None = None
    rival: Rival | None = None
    rival_arrive_day: DayNumber = 20
    active_effects: dict[str, int] = field(default_factory=dict)
    artifacts: dict[str, float] = field(default_factory=dict)

    def cell(self, x: int, y: int) -> Cell | None:
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.grid[y][x]
        return None

    def avg_happiness(self) -> float:
        return sum(p.happiness for p in self.population) / len(self.population) if self.population else 0.0

    def avg_health(self) -> float:
        return sum(p.health for p in self.population) / len(self.population) if self.population else 0.0

    def avg_wealth(self) -> float:
        return sum(p.wealth for p in self.population) / len(self.population) if self.population else 0.0

    def heroes(self) -> list[Person]:
        return [p for p in self.population if p.is_hero()]

    def villains(self) -> list[Person]:
        return [p for p in self.population if p.is_villain()]

    def by_id(self, pid: PersonId) -> Person | None:
        for p in self.population:
            if p.id == pid or p.id.startswith(pid):
                return p
        return None

    def find(self, query: str) -> list[Person]:
        exact = next((p for p in self.population if p.id == query), None)
        if exact:
            return [exact]
        q = query.lower()
        return [p for p in self.population if q in p.name.lower()]

    def citizens_in(self, district: District | str) -> list[Person]:
        d = district if isinstance(district, str) else district.value
        return [p for p in self.population
                if self.cell(*p.work) and self.cell(*p.work).district.value == d]

    def push_news(self, msg: str) -> None:
        self.news.append("[Day " + str(self.tick) + "] " + msg)
        if len(self.news) > 200: self.news.pop(0)

    def effect_active(self, key: str, tick: DayNumber | None = None) -> bool:
        if key not in self.active_effects: return False
        return (tick or self.tick) <= self.active_effects[key]

    def set_effect(self, key: str, lasts_days: int) -> None:
        self.active_effects[key] = self.tick + lasts_days

    def snapshot(self) -> dict:
        occ_count: dict[str, int] = {}
        for p in self.population:
            occ_count[p.occupation.value] = occ_count.get(p.occupation.value, 0) + 1
        grid_data = [
            [{"x":c.x,"y":c.y,"terrain":c.terrain.value,"building":c.building.value,
              "icon":c.icon(),"level":c.building_level,"district":c.district.value}
             for c in row] for row in self.grid
        ]
        people_data: list[PersonSnapshot] = [
            {"id":p.id,"name":p.name,"age":round(p.age),"occupation":p.occupation.value,
             "health":round(p.health,1),"happiness":round(p.happiness,1),
             "wealth":round(p.wealth,1),"traits":[t.value for t in p.traits],
             "role":p.role.value,
             "district":(self.cell(*p.work).district.value if self.cell(*p.work) else "?")}
            for p in sorted(self.population, key=lambda x: x.wealth, reverse=True)[:40]
        ]
        crisis_data: CrisisData | None = None
        if self.crisis and not self.crisis.resolved:
            crisis_data = {
                "type":self.crisis.type.value, "days_until":self.crisis.days_until,
                "active":self.crisis.active, "severity":round(self.crisis.severity, 2),
            }
        return {
            "tick":self.tick, "name":self.name, "width":self.width, "height":self.height,
            "population":len(self.population),
            "avg_happiness":round(self.avg_happiness(), 1),
            "avg_health":round(self.avg_health(), 1),
            "avg_wealth":round(self.avg_wealth(), 1),
            "stability":round(self.stability, 3),
            "treasury":round(self.economy.treasury, 1),
            "gdp":round(self.economy.gdp, 1),
            "gini":round(self.economy.gini, 3),
            "corruption":round(self.economy.corruption, 3),
            "tax_rate":round(self.economy.tax_rate, 3),
            "resources":{k:round(v,1) for k,v in self.economy.stock.items()},
            "prices":{k:round(v,2) for k,v in self.economy.prices.items()},
            "military":{"soldiers":self.military.soldiers,
                        "power":round(self.military.power(self.tick),1),
                        "morale":round(self.military.morale,2)},
            "occupation_counts":occ_count,
            "heroes":[p.name for p in self.heroes()],
            "villains":[p.name for p in self.villains()],
            "grid":grid_data, "people":people_data,
            "news":self.news[-50:],
            "chronicle":self.chronicle[-40:],
            "factions":[f.to_dict() for f in self.factions],
            "crisis":crisis_data,
            "auction":self.auction.to_dict() if self.auction and not self.auction.closed else None,
            "rival":self.rival.to_dict() if self.rival else None,
            "active_effects":self.active_effects,
            "artifacts":self.artifacts,
        }
