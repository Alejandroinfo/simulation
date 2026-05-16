from __future__ import annotations
import functools
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from classes import (
    Town, Person, Resource, Occupation, Trait, SpecialRole, DAILY_WAGE,
    BuildingKind, District, RECIPES, CraftedItem, Investment,
    cell_district, DISTRICT_ACTIONS, GLOBAL_ACTIONS,
    PersonId, GoldAmount, DayNumber, BondLevel,
)

@dataclass
class ActionResult:
    success:     bool
    narrative:   str
    gold_spent:  GoldAmount = 0.0
    days_spent:  int = 1
    tip:         str = ""

@dataclass
class Player:
    name:        str = "The Envoy"
    gold:        GoldAmount = 500.0
    reputation:  float = 40.0
    days_active: int = 0
    diplomacy:   float = 40.0
    trade_skill: float = 40.0
    leadership:  float = 40.0
    medicine:    float = 20.0
    charisma:    float = 50.0
    district:    str = "civic"
    inventory:      dict[str, float]  = field(default_factory=dict)
    crafted_items:  list[CraftedItem] = field(default_factory=list)
    investments:    list[Investment]  = field(default_factory=list)
    bonds:          dict[PersonId, BondLevel] = field(default_factory=dict)
    won_items:      list[dict]        = field(default_factory=list)
    log:            list[str]         = field(default_factory=list)
    journal:        list[dict]        = field(default_factory=list)
    active_perks:   dict[str, int]    = field(default_factory=dict)

    def record(self, msg: str) -> None:
        self.log.append(msg)
        if len(self.log) > 30: self.log.pop(0)

    def journal_entry(self, day: DayNumber, action: str, outcome: str) -> None:
        self.journal.append({"day":day, "action":action, "outcome":outcome})
        if len(self.journal) > 80: self.journal.pop(0)

    def has_perk(self, key: str, day: DayNumber) -> bool:
        return day <= self.active_perks.get(key, 0)

    def set_perk(self, key: str, lasts: int, current_day: DayNumber) -> None:
        self.active_perks[key] = current_day + lasts

    def investment_total(self) -> GoldAmount:
        return sum(i.amount for i in self.investments if not i.returned)

    def snapshot(self) -> dict:
        return {
            "name":self.name, "gold":round(self.gold,1),
            "reputation":round(self.reputation,1), "days_active":self.days_active,
            "district":self.district,
            "skills":{
                "diplomacy":round(self.diplomacy,1), "trade":round(self.trade_skill,1),
                "leadership":round(self.leadership,1), "medicine":round(self.medicine,1),
                "charisma":round(self.charisma,1),
            },
            "inventory":{k:round(v,1) for k,v in self.inventory.items() if v>0},
            "crafted_items":[{"name":ci.name,"uses":ci.uses,"desc":ci.description}
                             for ci in self.crafted_items],
            "won_items":self.won_items,
            "investments":[{
                "amount":i.amount, "day_in":i.day_in, "day_matures":i.day_matures,
                "expected":i.expected_return(), "returned":i.returned,
            } for i in self.investments],
            "bonds":{k:round(v,2) for k,v in self.bonds.items()},
            "log":self.log[-8:],
            "available_actions":DISTRICT_ACTIONS.get(District(self.district), []) + GLOBAL_ACTIONS,
            "active_perks":{k:v for k,v in self.active_perks.items()},
        }

def requires_district(
    *districts: District,
    perk_bypass: str | None = None,
) -> Callable[[Any], Any]:
    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(self: Actions, *args: Any, **kwargs: Any) -> ActionResult:
            if not self._in_district(*districts):
                if perk_bypass and self.p.has_perk(perk_bypass, self.town.tick):
                    pass
                else:
                    names = ", ".join(d.value for d in districts)
                    return ActionResult(
                        False,
                        "This action requires being in: "+names+". Use 'move <district>'.",
                        days_spent=0,
                    )
            return fn(self, *args, **kwargs)
        return wrapper
    return decorator

def _roll(skill: float, rep: float, difficulty: float = 50.0) -> bool:
    return skill*0.5 + rep*0.3 + random.uniform(0,25) - difficulty > 0

class Actions:
    def __init__(self, player: Player, town: Town, engine: Any) -> None:
        self.p = player; self.town = town; self.engine = engine

    def resolve(self, query: str) -> tuple[Person | None, str | None]:
        if not query:
            return None, "Provide a name or partial name (e.g. 'talk marc')."
        matches = self.town.find(query)
        if not matches:
            return None, "No citizen matching '"+query+"'. Try 'nearby' or 'list'."
        if len(matches) == 1: return matches[0], None
        return None, "MULTI:"+"|".join(p.name+":"+p.id for p in matches[:8])

    def _in_district(self, *allowed: District) -> bool:
        d = self.p.district
        return any(d == a.value if hasattr(a,"value") else d == a for a in allowed)

    def move(self, district_name: str) -> ActionResult:
        valid = [d.value for d in District]
        if district_name not in valid:
            return ActionResult(False, "Unknown district. Options: "+", ".join(valid), days_spent=0)
        if district_name == self.p.district:
            return ActionResult(False, "You're already in the "+district_name+" district.", days_spent=0)
        old = self.p.district; self.p.district = district_name
        nearby = self.town.citizens_in(district_name)
        top3 = sorted(nearby, key=lambda x: x.wealth, reverse=True)[:3]
        names = ", ".join(p.name for p in top3) if top3 else "nobody notable"
        avail = DISTRICT_ACTIONS.get(District(district_name), [])
        return ActionResult(
            True,
            "You move from "+old+" to "+district_name+" district. Nearby: "+names+
            "  |  Actions here: "+", ".join(avail),
            days_spent=0,
        )

    def nearby(self) -> ActionResult:
        t = self.town; d = self.p.district
        citizens = t.citizens_in(d)
        lines = ["Citizens in "+d+" district ("+str(len(citizens))+" total):"]
        for p in sorted(citizens, key=lambda x: x.wealth, reverse=True)[:8]:
            role = (" [HERO]" if p.is_hero() else " [VILLAIN]" if p.is_villain() else "")
            bond = self.p.bonds.get(p.id, 0.0)
            bond_tag = (" — ally" if bond>=0.65 else " — friend" if bond>=0.35 else "")
            lines.append("  "+p.name+role+" | "+p.occupation.value+
                         " | HP:"+str(round(p.health))+" Joy:"+str(round(p.happiness))+
                         " Gold:"+str(round(p.wealth))+"g"+bond_tag)
        avail = DISTRICT_ACTIONS.get(District(d), [])
        lines.append("")
        lines.append("Actions here: "+", ".join(avail))
        return ActionResult(True, "\n".join(lines), days_spent=0)

    def observe(self) -> ActionResult:
        t = self.town; pop = len(t.population)
        food = t.economy.get(Resource.FOOD); water = t.economy.get(Resource.WATER)
        fs = "plentiful" if food>pop*3 else ("adequate" if food>pop else "CRITICAL")
        ws = "plentiful" if water>pop*2 else ("adequate" if water>pop else "CRITICAL")
        self.p.reputation = min(100.0, self.p.reputation+0.5)
        lines = [
            "You survey "+t.name+" carefully.",
            "  Population: "+str(pop)+"  |  Happiness: "+str(round(t.avg_happiness(),1))+"/100  |  Health: "+str(round(t.avg_health(),1))+"/100",
            "  Stability: "+str(round(t.stability,2))+"  |  Corruption: "+str(round(t.economy.corruption,2)),
            "  Treasury: "+str(round(t.economy.treasury))+"g  |  GDP: "+str(round(t.economy.gdp))+"g/day",
            "  Food "+fs+" ("+str(round(food))+"u)  |  Water "+ws+" ("+str(round(water))+"u)",
        ]
        heroes = t.heroes(); villains = t.villains()
        if heroes:   lines.append("  Heroes:   "+", ".join(h.name for h in heroes))
        if villains: lines.append("  Villains: "+", ".join(v.name for v in villains))
        if t.crisis and not t.crisis.resolved and not t.crisis.active and t.crisis.days_until<=10:
            lines.append("  WARNING: "+t.crisis.type.value+" in "+str(t.crisis.days_until)+" days!")
        tip = ("Food is critically low. Try 'fund_harvest'." if food<pop
               else "Villain active. Use 'scout' then 'expose'." if villains else "")
        return ActionResult(True, "\n".join(lines), days_spent=1, tip=tip)

    def scout(self) -> ActionResult:
        t = self.town; findings: list[str] = []
        for p in t.population:
            if p.is_villain() and random.random() < 0.65:
                wc = t.cell(*p.work); d = wc.district.value if wc else "unknown"
                findings.append("  SUSPECT: "+p.name+" ("+p.occupation.value+") in "+d+
                                 " — traits: "+", ".join(tr.value for tr in p.traits))
        for p in t.population:
            if (not p.is_hero() and not p.is_villain()
                    and (Trait.ALTRUISTIC in p.traits or Trait.CHARISMATIC in p.traits)
                    and p.skills.get("leadership",0) > 55):
                findings.append("  HERO POTENTIAL: "+p.name+" (leadership: "+str(round(p.skills.get("leadership",0)))+")")
        for r in Resource:
            stock = t.economy.get(r); pop2 = len(t.population)
            if stock > pop2*5:    findings.append("  SURPLUS: "+r.value+" ("+str(round(stock))+"u)")
            elif stock < pop2*0.5:findings.append("  CRITICAL SHORTAGE: "+r.value+" ("+str(round(stock))+"u)")
        self.p.reputation = min(100.0, self.p.reputation+0.5)
        narrative = "You scout "+t.name+" thoroughly:"
        if findings: narrative += "\n" + "\n".join(findings[:6])
        else:        narrative += "  All quiet for now."
        return ActionResult(True, narrative, days_spent=1, tip="Use 'talk <name>' to approach a suspect.")

    def talk(self, pid: PersonId) -> ActionResult:
        person, err = self.resolve(pid)
        if err: return ActionResult(False, err, days_spent=0)
        assert person is not None
        self.p.bonds[person.id] = min(1.0, self.p.bonds.get(person.id, 0.0)+0.15)
        bond = self.p.bonds[person.id]
        bond_label = "acquaintance" if bond<0.35 else ("friend" if bond<0.65 else "trusted ally")
        mood = "cheerful" if person.happiness>65 else ("worried" if person.happiness>35 else "desperate")
        top_s = max(person.skills.items(), key=lambda x: x[1])
        wc = self.town.cell(*person.work); d = wc.district.value if wc else "?"
        lines = [
            "You speak with "+person.name+" ("+person.occupation.value+", "+str(round(person.age))+"y) — works in "+d+".",
            "  Mood: "+mood+".  Health: "+str(round(person.health))+"/100.  Wealth: "+str(round(person.wealth))+"g.",
            "  Best skill: "+top_s[0]+" ("+str(round(top_s[1]))+"/100).",
            "  Traits: "+", ".join(tr.value for tr in person.traits)+".",
            "  Your bond: "+bond_label+" ("+str(round(bond,2))+").",
        ]
        if person.is_villain(): lines.append("  Something unsettles you... ["+person.special_ability+"]")
        if person.is_hero():    lines.append("  You sense their resolve. ["+person.special_ability+"]")
        if person.happiness < 35:
            lines.append("  They say: 'This place has no future. I'm thinking of leaving.'")
        self.p.reputation = min(100.0, self.p.reputation+0.3)
        self.p.journal_entry(self.town.tick, "talk:"+person.name, mood+" bond:"+str(round(bond,2)))
        tip = "Use encourage or expose commands with their name."
        return ActionResult(True, "\n".join(lines), days_spent=1, tip=tip)

    @requires_district(District.MARKET, District.FARMING)
    def buy(self, resource_name: str, amount: float) -> ActionResult:
        try: res = Resource(resource_name.lower())
        except ValueError:
            return ActionResult(False, "Unknown resource. Options: "+", ".join(r.value for r in Resource), days_spent=0)
        t = self.town
        if t.economy.get(res) < amount*0.5:
            return ActionResult(False, "Not enough "+res.value+" in market ("+str(round(t.economy.get(res)))+"u).", days_spent=0)
        disc = 1.0 - self.p.trade_skill/600
        cost = amount * t.economy.price(res) * disc
        if self.p.gold < cost:
            return ActionResult(False, "Need "+str(round(cost))+"g, have "+str(round(self.p.gold))+"g.", days_spent=0)
        t.economy.consume(res, amount)
        self.p.inventory[res.value] = self.p.inventory.get(res.value, 0) + amount
        self.p.gold -= cost; self.p.trade_skill = min(100, self.p.trade_skill+0.4)
        return ActionResult(True, "Bought "+str(round(amount))+"u of "+res.value+" for "+str(round(cost))+"g.", gold_spent=cost)

    @requires_district(District.MARKET, District.FARMING)
    def sell(self, resource_name: str, amount: float) -> ActionResult:
        try: res = Resource(resource_name.lower())
        except ValueError:
            return ActionResult(False, "Unknown resource.", days_spent=0)
        have = self.p.inventory.get(res.value, 0)
        if have < amount:
            return ActionResult(False, "Only have "+str(round(have))+"u of "+res.value+".", days_spent=0)
        earned = amount * self.town.economy.price(res) * (1.0+self.p.trade_skill/600)
        self.p.inventory[res.value] = have - amount
        self.town.economy.add(res, amount); self.p.gold += earned
        self.p.trade_skill = min(100, self.p.trade_skill+0.4)
        return ActionResult(True, "Sold "+str(round(amount))+"u of "+res.value+" for "+str(round(earned))+"g.")

    def donate(self, resource_name: str, amount: float) -> ActionResult:
        try: res = Resource(resource_name.lower())
        except ValueError:
            return ActionResult(False, "Unknown resource.", days_spent=0)
        t = self.town; have = self.p.inventory.get(res.value, 0); gold_spent = 0.0
        if have < amount:
            cost = (amount-have) * t.economy.price(res)
            if self.p.gold < cost:
                return ActionResult(False, "Don't have "+res.value+" and can't afford "+str(round(cost))+"g.", days_spent=0)
            t.economy.consume(res, amount-have); self.p.gold -= cost; gold_spent = cost; have = amount
        self.p.inventory[res.value] = max(0, have-amount); t.economy.add(res, amount)
        rep_gain = min(15.0, amount/max(len(t.population),1)*20)
        self.p.reputation = min(100.0, self.p.reputation+rep_gain)
        for p in random.sample(t.population, min(12, len(t.population))):
            p.happiness = p.happiness + 2.5
        self.p.journal_entry(t.tick, "donate:"+res.value+":"+str(round(amount)), "rep+"+str(round(rep_gain,1)))
        return ActionResult(True, "Donated "+str(round(amount))+"u of "+res.value+". Rep: +"+str(round(rep_gain,1))+" -> "+str(round(self.p.reputation))+"/100.", gold_spent=gold_spent)

    @requires_district(District.CIVIC)
    def invest(self, amount: float) -> ActionResult:
        if self.p.gold < amount:
            return ActionResult(False, "Only have "+str(round(self.p.gold))+"g.", days_spent=0)
        t = self.town; self.p.gold -= amount; t.economy.treasury += amount*0.92
        t.stability = min(1.0, t.stability+amount/12000)
        t.economy.corruption = max(0.0, t.economy.corruption-amount/60000)
        inv = Investment(amount=amount, day_in=t.tick, day_matures=t.tick+5, rate=0.05)
        self.p.investments.append(inv)
        rep_gain = min(8.0, amount/200); self.p.reputation = min(100.0, self.p.reputation+rep_gain)
        self.p.journal_entry(t.tick, "invest:"+str(round(amount)),
                             "matures day "+str(t.tick+5)+" -> "+str(round(inv.expected_return()))+"g")
        return ActionResult(True,
            "Invested "+str(round(amount))+"g. Matures Day "+str(t.tick+5)+
            " — expected return: "+str(round(inv.expected_return()))+"g (5%). Rep: +"+str(round(rep_gain,1))+".",
            gold_spent=amount)

    @requires_district(District.CIVIC)
    def withdraw(self) -> ActionResult:
        active = [i for i in self.p.investments if not i.returned]
        if not active:
            return ActionResult(False, "No active investments to withdraw.", days_spent=0)
        t = self.town; tick = t.tick; total_early = 0.0; total_matured = 0.0; count = 0
        for inv in active:
            if tick >= inv.day_matures:
                ret = inv.expected_return()
                self.p.gold += ret; inv.returned = True; total_matured += ret; count += 1
            else:
                ret = inv.amount * 0.80
                self.p.gold += ret; t.economy.treasury = max(0, t.economy.treasury-inv.amount*0.92)
                inv.returned = True; total_early += ret; count += 1
        parts: list[str] = []
        if total_matured > 0: parts.append("Matured: +"+str(round(total_matured))+"g (full return)")
        if total_early   > 0: parts.append("Early: +"+str(round(total_early))+"g (20% penalty)")
        return ActionResult(True, "Withdrew "+str(count)+" investment(s). "+". ".join(parts)+".")

    def finances(self) -> ActionResult:
        active = [i for i in self.p.investments if not i.returned]
        lines = [
            "=== Investment Ledger ===",
            "Gold on hand: "+str(round(self.p.gold))+"g",
            "Total invested: "+str(round(sum(i.amount for i in active)))+"g",
        ]
        for i in active:
            left = max(0, i.day_matures-self.town.tick)
            lines.append("  "+str(round(i.amount))+"g in | matures Day "+str(i.day_matures)+
                         " ("+str(left)+" days) | return: "+str(round(i.expected_return()))+"g")
        past = [i for i in self.p.investments if i.returned]
        if past: lines.append("Past investments: "+str(len(past))+" completed.")
        return ActionResult(True, "\n".join(lines), days_spent=0)

    @requires_district(District.FARMING)
    def fund_harvest(self) -> ActionResult:
        t = self.town; farmers = [p for p in t.population if p.occupation == Occupation.FARMER]
        if not farmers: return ActionResult(False, "No farmers in town.", days_spent=0)
        cost = len(farmers)*15
        if self.p.gold < cost:
            return ActionResult(False, "Need "+str(cost)+"g. Have "+str(round(self.p.gold))+"g.", days_spent=0)
        self.p.gold -= cost; food = len(farmers)*random.uniform(9,16); t.economy.add(Resource.FOOD, food)
        for f in farmers: f.happiness = f.happiness + random.uniform(5,12); f.wealth += 15
        self.p.reputation = min(100.0, self.p.reputation+4.0)
        return ActionResult(True, "Paid "+str(len(farmers))+" farmers ("+str(cost)+"g). +"+str(round(food))+"u food.", gold_spent=cost, days_spent=2)

    def craft(self, recipe_key: str | None = None) -> ActionResult:
        t = self.town
        if recipe_key is None:
            lines = ["=== Crafting Recipes ==="]
            for k, r in RECIPES.items():
                avail = all(t.economy.get(res) >= amt for res,amt in r["inputs"].items())
                icon = "[✓]" if avail else "[ ]"
                inputs = ", ".join(res.value+":"+str(round(amt)) for res,amt in r["inputs"].items())
                crisis = " (helps vs "+r["crisis"]+")" if r["crisis"] else ""
                lines.append(icon+" "+k+" — "+r["desc"]+crisis)
                lines.append("    needs: "+inputs)
            return ActionResult(True, "\n".join(lines), days_spent=0)
        recipe_key = recipe_key.lower().replace(" ","_")
        if recipe_key not in RECIPES:
            return ActionResult(False, "Unknown recipe. Type 'craft' for list.", days_spent=0)
        r = RECIPES[recipe_key]
        for res, amt in r["inputs"].items():
            if t.economy.get(res) < amt:
                return ActionResult(False, "Need "+str(round(amt))+"u of "+res.value+
                                    " (have "+str(round(t.economy.get(res)))+").", days_spent=0)
        for res, amt in r["inputs"].items():
            t.economy.consume(res, amt)
        item = CraftedItem(
            name=recipe_key.replace("_"," ").title(),
            effect_stat=r["stat"], effect_value=r["val"],
            crisis_type=r.get("crisis",""), description=r["desc"], uses=1,
        )
        self.p.crafted_items.append(item)
        t.push_news("CRAFTED: The Envoy crafted "+item.name+".")
        self.p.journal_entry(t.tick, "craft:"+item.name, "ready to use")
        return ActionResult(True, "Crafted: "+item.name+" — "+r["desc"]+"\nUse it with 'use_item "+item.name.split()[0].lower()+"'.", days_spent=2)

    def use_item(self, name_query: str | None = None) -> ActionResult:
        t = self.town
        if not self.p.crafted_items:
            return ActionResult(False, "No crafted items. Type 'craft' to see recipes.", days_spent=0)
        if not name_query:
            lines = ["Items in inventory:"] + ["  "+ci.name+" ("+ci.description+")" for ci in self.p.crafted_items]
            return ActionResult(True, "\n".join(lines), days_spent=0)
        matches = [ci for ci in self.p.crafted_items if name_query.lower() in ci.name.lower()]
        if not matches:
            return ActionResult(False, "Item not found. Type 'use_item' to list.", days_spent=0)
        item = matches[0]; self.p.crafted_items.remove(item)
        stat = item.effect_stat; val = item.effect_value
        msg = "Used "+item.name+": "+item.description
        if stat == "heal_group":
            sample = random.sample(t.population, min(3, len(t.population)))
            for p in sample: p.health = p.health + val
            msg += " — healed "+", ".join(p.name for p in sample)
        elif stat == "water_reserve":
            t.active_effects["water_reserve"] = int(val); msg += " — "+str(round(val))+"u water stored."
        elif stat == "food_reserve":
            t.economy.add(Resource.FOOD, val); msg += " — +"+str(round(val))+"u food added."
        elif stat == "crime_resist":
            t.set_effect("crime_resist", 7); msg += " — crime damage halved for 7 days."
        elif stat == "med_boost":
            t.economy.add(Resource.MEDICINE, val); msg += " — +"+str(round(val))+"u medicine added."
        elif stat == "mil_boost":
            t.military.boost_until = t.tick+10; t.military.boost_amount = val
            msg += " — militia +"+str(round(val))+" strength for 10 days."
        elif stat == "hero_boost":
            t.set_effect("hero_boost", 5); msg += " — hero abilities doubled for 5 days."
        elif stat == "auction_gold":
            self.p.gold += val; msg += " — +"+str(round(val))+"g added to your purse."
        t.push_news("ITEM USED: "+msg)
        self.p.journal_entry(t.tick, "use_item:"+item.name, msg[:60])
        return ActionResult(True, msg)

    def auction_status(self) -> ActionResult:
        t = self.town
        if t.auction is None or t.auction.closed:
            remainder = t.tick % 10
            if remainder == 0:
                days_to = 1
            elif remainder == 1:
                days_to = 10
            else:
                days_to = (10 - remainder) + 1
            next_day = t.tick + days_to
            return ActionResult(False,
                "No active auction. Next opens on Day "+str(next_day)+
                " (in "+str(days_to)+" day"+ ("s" if days_to!=1 else "")+").",
                days_spent=0)
        a = t.auction
        lines = ["=== AUCTION — closes Day "+str(a.day_close)+" ("+str(max(0,a.day_close-t.tick))+" days left) ==="]
        for lot in a.lots:
            if lot.won_by: continue
            lines.append("  ["+str(lot.slot)+"] "+lot.name+" ("+lot.category+")")
            lines.append("      "+lot.description)
            lines.append("      Current bid: "+str(round(lot.current_bid))+"g by "+
                         (lot.current_bidder if lot.current_bidder else "nobody")+
                         " | Base: "+str(round(lot.base_bid))+"g")
        lines.append("")
        lines.append("Your gold: "+str(round(self.p.gold))+"g  — use 'bid <slot> <amount>'")
        return ActionResult(True, "\n".join(lines), days_spent=0)

    def bid(self, slot_str: str, amount_str: str) -> ActionResult:
        t = self.town
        if t.auction is None or t.auction.closed:
            return ActionResult(False, "No active auction right now.", days_spent=0)
        try: slot = int(slot_str); amount = float(amount_str)
        except ValueError:
            return ActionResult(False, "Usage: bid <slot_number> <amount>", days_spent=0)
        lot = next((l for l in t.auction.lots if l.slot == slot and not l.won_by), None)
        if not lot: return ActionResult(False, "Slot "+str(slot)+" not found or already closed.", days_spent=0)
        if amount <= lot.current_bid:
            return ActionResult(False, "Must bid more than current ("+str(round(lot.current_bid))+"g).", days_spent=0)
        if self.p.gold < amount:
            return ActionResult(False, "Not enough gold (have "+str(round(self.p.gold))+"g).", days_spent=0)
        lot.current_bid = round(amount, 1); lot.current_bidder = "The Envoy"
        t.push_news("AUCTION: The Envoy bid "+str(round(amount))+"g on "+lot.name+".")
        return ActionResult(True, "Bid "+str(round(amount))+"g on "+lot.name+".", days_spent=0)

    def claim_won_items(self) -> ActionResult:
        t = self.town; claimed: list[str] = []
        if not t.auction: return ActionResult(False, "No auction found.", days_spent=0)
        for lot in t.auction.lots:
            if lot.won_by != "The Envoy": continue
            if self.p.gold < lot.won_bid:
                t.push_news("AUCTION FORFEIT: Envoy couldn't pay for "+lot.name+".")
                lot.won_by = "forfeited"; continue
            self.p.gold -= lot.won_bid
            # Registrar siempre en won_items para el dashboard
            self.p.won_items.append({
                "name": lot.name, "cat": lot.category,
                "desc": lot.description, "stat": lot.effect_stat,
                "val": lot.effect_value, "day": t.tick,
            })
            if lot.effect_stat == "trade":       self.p.trade_skill  = min(100, self.p.trade_skill+lot.effect_value)
            elif lot.effect_stat == "diplomacy": self.p.diplomacy    = min(100, self.p.diplomacy+lot.effect_value)
            elif lot.effect_stat == "leadership":self.p.leadership   = min(100, self.p.leadership+lot.effect_value)
            elif lot.effect_stat in ("farm_boost","med_prod","water_prod","price_disc","build_disc"):
                t.artifacts[lot.effect_stat] = lot.effect_value
            elif lot.effect_stat == "rep_boost": self.p.reputation   = min(100, self.p.reputation+lot.effect_value)
            elif lot.effect_stat == "stability": t.stability         = min(1.0, t.stability+lot.effect_value)
            elif lot.effect_stat in ("free_heal","watch_disc","silence","reveal"):
                self.p.set_perk(lot.effect_stat, int(lot.effect_value), t.tick)
            else:
                item = CraftedItem(name=lot.name, effect_stat=lot.effect_stat,
                                   effect_value=lot.effect_value, crisis_type=lot.crisis_type,
                                   description=lot.description, category=lot.category)
                self.p.crafted_items.append(item)
            claimed.append(lot.name); lot.won_by = "claimed:Envoy"
        if not claimed: return ActionResult(False, "Nothing to claim yet.", days_spent=0)
        return ActionResult(True, "Claimed: "+", ".join(claimed)+".", days_spent=0)

    def encourage(self, pid: PersonId) -> ActionResult:
        person, err = self.resolve(pid)
        if err: return ActionResult(False, err, days_spent=0)
        assert person is not None
        bond = self.p.bonds.get(person.id, 0.0)
        bh = random.uniform(4,9)+bond*10; bj = random.uniform(5,13)+bond*8
        person.health = person.health + bh; person.happiness = person.happiness + bj
        ctx = "tend to them while they recover" if person.health < 50 else "listen to their worries"
        return ActionResult(True, "You "+ctx+" with "+person.name+". HP:+"+str(round(bh))+" Joy:+"+str(round(bj))+".")

    @requires_district(District.HEALING, perk_bypass="free_heal")
    def heal(self, pid: PersonId) -> ActionResult:
        person, err = self.resolve(pid)
        if err: return ActionResult(False, err, days_spent=0)
        assert person is not None
        cost = 0 if self.p.has_perk("free_heal", self.town.tick) else 20
        if self.p.gold < cost: return ActionResult(False, "Need "+str(cost)+"g.", days_spent=0)
        if self.town.economy.get(Resource.MEDICINE) < 1.0:
            return ActionResult(False, "No medicine in town. Donate medicine first.", days_spent=0)
        self.p.gold -= cost; self.town.economy.consume(Resource.MEDICINE, 1.0)
        heal_amt = random.uniform(15,30) * (1 + self.p.medicine/100)
        person.health = person.health + heal_amt; person.happiness = person.happiness + 8
        self.p.medicine = min(100.0, self.p.medicine+0.5); self.p.reputation = min(100.0, self.p.reputation+2.0)
        return ActionResult(True, "Treated "+person.name+". HP:+"+str(round(heal_amt))+" -> "+str(round(person.health))+".", gold_spent=cost)

    @requires_district(District.CIVIC, District.MILITARY)
    def organize_watch(self) -> ActionResult:
        t = self.town
        disc = 0.30 if self.p.has_perk("watch_disc", t.tick) else 0.0
        cost = (50 + len(t.population)*0.3) * (1-disc)
        if self.p.gold < cost: return ActionResult(False, "Need "+str(round(cost))+"g.", days_spent=0)
        if not _roll(self.p.leadership, self.p.reputation, 42):
            self.p.gold -= cost*0.3
            return ActionResult(False, "Few citizens respond. Watch disorganised.", gold_spent=cost*0.3)
        self.p.gold -= cost; t.stability = min(1.0, t.stability+0.05)
        for v in t.villains():
            v.happiness = v.happiness - 12; v.wealth = max(0.0, v.wealth-random.uniform(10,40))
        self.p.reputation = min(100.0, self.p.reputation+3.0); self.p.leadership = min(100.0, self.p.leadership+1.0)
        self.p.journal_entry(t.tick, "organize_watch", "stability+0.05, villains weakened")
        return ActionResult(True, "Citizen watch organised ("+str(round(cost))+"g). Stability+0.05.",
                            gold_spent=cost, days_spent=2, tip="Good moment to 'expose <name>'.")

    def expose(self, pid: PersonId) -> ActionResult:
        person, err = self.resolve(pid)
        if err: return ActionResult(False, err, days_spent=0)
        assert person is not None
        if not person.is_villain():
            return ActionResult(False, person.name+" has no known villainous activity. Use 'scout' first.", days_spent=1)
        bond = self.p.bonds.get(person.id, 0.0)
        if not _roll(self.p.charisma*0.6+self.p.leadership*0.4, self.p.reputation+bond*20, 58):
            self.p.reputation = max(0.0, self.p.reputation-4.0)
            self.town.push_news("FAILED ATTEMPT: "+person.name+" deflected the Envoy's accusation.")
            return ActionResult(False, "Your attempt fails. Rep:-4.", days_spent=2)
        person.role = SpecialRole.NONE; person.special_ability = ""
        if Trait.AGGRESSIVE in person.traits: person.traits.remove(Trait.AGGRESSIVE)
        person.happiness = person.happiness - 35; self.town.stability = min(1.0, self.town.stability+0.05)
        self.p.reputation = min(100.0, self.p.reputation+8.0); self.p.leadership = min(100.0, self.p.leadership+2.0)
        self.town.push_news("EXPOSED: The Envoy revealed "+person.name+" as a villain.")
        self.p.journal_entry(self.town.tick, "expose:"+person.name, "SUCCESS rep+8")
        return ActionResult(True, person.name+" is exposed. Rep:+8 -> "+str(round(self.p.reputation))+"/100.", days_spent=2)

    @requires_district(District.MILITARY)
    def recruit_militia(self) -> ActionResult:
        t = self.town
        candidates = [p for p in t.population
                      if p.occupation in (Occupation.UNEMPLOYED, Occupation.FARMER, Occupation.CRAFTSMAN)
                      and p.health > 50]
        recruits = min(len(candidates), random.randint(3,8))
        if recruits == 0: return ActionResult(False, "No citizens available to recruit.", days_spent=1)
        cost = recruits*40
        if self.p.gold < cost: return ActionResult(False, "Need "+str(cost)+"g.", days_spent=0)
        self.p.gold -= cost
        for p in random.sample(candidates, recruits):
            p.occupation = Occupation.SOLDIER; p.income = DAILY_WAGE[Occupation.SOLDIER]
            p.skills["combat"] = min(100.0, p.skills.get("combat",10)+random.randint(10,25))
        t.military.soldiers += recruits; self.p.reputation = min(100.0, self.p.reputation+3.0)
        self.p.leadership = min(100.0, self.p.leadership+1.5)
        return ActionResult(True, "Trained "+str(recruits)+" new soldiers ("+str(cost)+"g). Garrison: "+str(t.military.soldiers)+" total.", gold_spent=cost, days_spent=2)

    def inspire_hero(self, pid: PersonId) -> ActionResult:
        person, err = self.resolve(pid)
        if err: return ActionResult(False, err, days_spent=0)
        assert person is not None
        bond = self.p.bonds.get(person.id, 0.0)
        if bond < 0.6:
            return ActionResult(False, "Bond with "+person.name+" is "+str(round(bond,2))+". Need 0.60+.", days_spent=0)
        if self.p.reputation < 55:
            return ActionResult(False, "Reputation "+str(round(self.p.reputation))+"/100. Need 55.", days_spent=0)
        if person.is_villain():
            return ActionResult(False, person.name+" is an active villain. Expose them first.", days_spent=0)
        person.role = SpecialRole.HERO
        person.special_ability = random.choice([
            "inspires courage in those around them",
            "heals the sick with extraordinary skill",
            "exposes corruption wherever it hides",
            "rallies citizens in times of crisis",
        ])
        if Trait.ALTRUISTIC not in person.traits: person.traits.append(Trait.ALTRUISTIC)
        self.town.push_news("HERO: Envoy inspired "+person.name+", who now "+person.special_ability+".")
        self.p.reputation = min(100.0, self.p.reputation+5.0)
        return ActionResult(True, "Something awakens in "+person.name+". New hero: "+person.special_ability+".", days_spent=2)

    @requires_district(District.CIVIC, District.MARKET)
    def negotiate(self, f1_name: str | None = None, f2_name: str | None = None) -> ActionResult:
        t = self.town; factions = t.factions
        if not f1_name:
            lines = ["Factions (use: negotiate <faction1> <faction2>):"]
            for f in factions:
                lines.append("  "+f.name+" — coop:"+str(round(f.cooperativeness,2))+" power:"+str(round(f.power))+" mood:"+f.mood())
                if f.history:
                    last = f.history[-1]
                    lines.append("    Last: vs "+last["vs"]+" — "+last["action"]+" ("+str(round(last["gain"]))+"pts)")
            return ActionResult(True, "\n".join(lines), days_spent=0)
        f1 = next((f for f in factions if f1_name.lower() in f.name.lower()), None)
        f2 = next((f for f in factions if f2_name and f2_name.lower() in f.name.lower()), None)
        if not f1: return ActionResult(False, "Faction '"+str(f1_name)+"' not found.", days_spent=0)
        if not f2: return ActionResult(False, "Faction '"+str(f2_name)+"' not found.", days_spent=0)
        if not _roll(self.p.diplomacy, self.p.reputation, 45):
            return ActionResult(False, "Negotiation fails. Neither faction trusts you enough.", days_spent=1)
        boost = random.uniform(0.08, 0.18)
        f1.cooperativeness = min(0.9, f1.cooperativeness+boost)
        f2.cooperativeness = min(0.9, f2.cooperativeness+boost)
        self.p.diplomacy   = min(100, self.p.diplomacy+2)
        self.p.reputation  = min(100, self.p.reputation+3)
        t.push_news("NEGOTIATION: Envoy brokered peace between "+f1.name+" and "+f2.name+".")
        return ActionResult(True, "Brokered agreement between "+f1.name+" and "+f2.name+".", days_spent=2)

    def investigate(self) -> ActionResult:
        t = self.town; lines = ["=== Investigation Report ==="]
        if t.crisis and not t.crisis.resolved:
            c = t.crisis
            if c.active:
                lines.append("ACTIVE CRISIS: "+c.type.value+" (day "+str(c.days_active+1)+" of 5)")
                helps = c.CRISIS_ITEMS.get(c.type, [])
                if helps: lines.append("  Helpful: "+", ".join(helps))
            else:
                lines.append("APPROACHING: "+c.type.value+" in "+str(c.days_until)+" days (severity: "+str(round(c.severity,1))+")")
                helps = c.CRISIS_ITEMS.get(c.type, [])
                if helps: lines.append("  Prepare: "+", ".join(helps))
                lines.append("  Use 'craft' to make preparation items.")
        if t.rival:
            rv = t.rival; lines.append("")
            lines.append("RIVAL: "+rv.name+" (goal: "+rv.goal+", in "+rv.district+")")
            lines.append("  Gold: "+str(round(rv.gold))+"g  Rep: "+str(round(rv.reputation))+"/100")
            if rv.log: lines.append("  Recent: "+rv.log[-1])
        if t.factions:
            hostile = [f for f in t.factions if f.cooperativeness < 0.35]
            if hostile: lines.append("")
            if hostile: lines.append("HOSTILE FACTIONS: "+", ".join(f.name for f in hostile))
        lines.append("")
        lines.append("Villains: "+str(len(t.villains()))+"  Heroes: "+str(len(t.heroes())))
        return ActionResult(True, "\n".join(lines))

    def rival_status(self) -> ActionResult:
        t = self.town
        if not t.rival: return ActionResult(False, "No rival has arrived yet.", days_spent=0)
        rv = t.rival
        lines = [
            "=== Rival: "+rv.name+" ===",
            "  Goal: "+rv.goal+"  |  Gold: "+str(round(rv.gold))+"g",
            "  Reputation: "+str(round(rv.reputation))+"/100  |  District: "+rv.district,
            "  Days active: "+str(rv.days_active),
        ]
        if rv.log:
            lines.append("  Recent activity:")
            for entry in rv.log[-4:]: lines.append("    "+entry)
        lines.append("")
        lines.append("Options: 'expose_rival' (needs bond with 3+ citizens)")
        return ActionResult(True, "\n".join(lines), days_spent=0)

    def expose_rival(self) -> ActionResult:
        t = self.town
        if not t.rival: return ActionResult(False, "No rival to expose.", days_spent=0)
        rv = t.rival; witnesses = [p for p in t.population if self.p.bonds.get(p.id, 0) >= 0.4]
        if len(witnesses) < 3:
            return ActionResult(False, "Need bond with at least 3 citizens. Currently: "+str(len(witnesses))+".", days_spent=1)
        if not _roll(self.p.charisma, self.p.reputation, 55):
            return ActionResult(False, "Accusation fails. "+rv.name+" is more cunning than expected.", days_spent=2)
        rep_penalty = random.uniform(15, 30)
        rv.reputation = max(0, rv.reputation-rep_penalty); rv.silenced_until = t.tick+8
        t.push_news("EXPOSED: Envoy revealed "+rv.name+"'s scheme. Rival silenced for 8 days.")
        self.p.reputation = min(100, self.p.reputation+6)
        return ActionResult(True, "Rival "+rv.name+" exposed and silenced for 8 days. Rep:+6.", days_spent=2)

    @requires_district(District.CIVIC, District.MARKET, District.MILITARY, District.HEALING, District.FARMING)
    def build(self, building_name: str, x_str: str = "", y_str: str = "") -> ActionResult:
        try: bk = BuildingKind(building_name.lower())
        except ValueError:
            return ActionResult(False, "Unknown building. Options: "+", ".join(b.value for b in BuildingKind if b!=BuildingKind.EMPTY), days_spent=0)
        t = self.town
        build_costs = {
            BuildingKind.FARM:200, BuildingKind.MINE:250, BuildingKind.HOSPITAL:350,
            BuildingKind.SCHOOL:300, BuildingKind.BARRACKS:280, BuildingKind.MARKET:320,
            BuildingKind.WORKSHOP:240, BuildingKind.TEMPLE:260, BuildingKind.HOUSE:120,
            BuildingKind.TAVERN:180, BuildingKind.HALL:400,
        }
        cost = round(build_costs.get(bk, 300) * t.artifacts.get("build_disc", 1.0))
        if self.p.gold < cost: return ActionResult(False, "Need "+str(cost)+"g to build "+bk.value+".", days_spent=0)
        if x_str and y_str:
            try: x, y = int(x_str), int(y_str)
            except: return ActionResult(False, "Coordinates must be numbers.", days_spent=0)
        else:
            empty = [c for row in t.grid for c in row
                     if c.building == BuildingKind.EMPTY and c.district.value == self.p.district]
            if not empty: return ActionResult(False, "No empty cells in "+self.p.district+" district.", days_spent=0)
            chosen = random.choice(empty); x, y = chosen.x, chosen.y
        cell = t.cell(x, y)
        if not cell: return ActionResult(False, "Invalid coordinates.", days_spent=0)
        if cell.building != BuildingKind.EMPTY:
            return ActionResult(False, "Cell ("+str(x)+","+str(y)+") already has a "+cell.building.value+".", days_spent=0)
        self.p.gold -= cost; cell.building = bk; cell.building_level = 1
        t.push_news("BUILD: "+bk.value+" constructed at ("+str(x)+","+str(y)+") by the Envoy.")
        self.p.journal_entry(t.tick, "build:"+bk.value, "at ("+str(x)+","+str(y)+") cost "+str(cost)+"g")
        return ActionResult(True, "Built "+bk.value+" at ("+str(x)+","+str(y)+") for "+str(cost)+"g.", gold_spent=cost, days_spent=3)
