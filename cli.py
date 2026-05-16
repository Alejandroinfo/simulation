import cmd, sys, json, argparse, random, platform, os

_COMPLETER = "none"

if platform.system() == "Windows":
    os.system("color")
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except Exception:
        pass

    try:
        import colorama
        colorama.init(autoreset=False, strip=False, convert=True)
    except ImportError:
        pass

    try:
        import pyreadline3 as readline
        from pyreadline3 import Readline as _Readline
        _rl_instance = _Readline()
        class _ReadlineShim:
            def set_completer(self, fn):       _rl_instance.set_completer(fn)
            def set_completer_delims(self, s): _rl_instance.set_completer_delims(s)
            def parse_and_bind(self, s):       _rl_instance.parse_and_bind(s)
            def get_line_buffer(self):         return _rl_instance.get_line_buffer()
        readline = _ReadlineShim()
        _COMPLETER = "pyreadline3"
    except Exception:
        readline = None
        _COMPLETER = "none"
else:
    try:
        import readline
        _COMPLETER = "readline"
    except ImportError:
        readline = None
        _COMPLETER = "none"

from classes import Resource, Occupation, Trait, BuildingKind, SpecialRole, District, RECIPES
from engine import Engine, generate_town
from player import Player, Actions, ActionResult

class C:
    R="\033[91m";G="\033[92m";Y="\033[93m";B="\033[94m"
    CY="\033[96m";DIM="\033[90m";BLD="\033[1m";RST="\033[0m"

def col(c,t):  return c+t+C.RST
def bold(t):   return C.BLD+t+C.RST
def ok(t):     return col(C.G,t)
def err(t):    return col(C.R,t)
def warn(t):   return col(C.Y,t)
def info(t):   return col(C.CY,t)
def dim(t):    return col(C.DIM,t)
def bar(v,mx=100,w=16):
    n=int(w*min(v,mx)/max(mx,1))
    return chr(9608)*n+chr(9617)*(w-n)
def stat_line(label,v,mx=100,w=14):
    c=C.G if v>60 else (C.Y if v>35 else C.R)
    return "  "+label.ljust(14)+" "+col(c,bar(v,mx,w))+" "+col(c,str(round(v,1)))

BANNER = """
"""+col(C.Y,"="*48)+"""
  """+bold("TOWN SIMULATION")+" — The Envoy"+"""
"""+col(C.Y,"="*48)+"""
  Type """+info("help")+""" for commands.  Tab to autocomplete.
  You start in the """+info("civic")+""" district — use """+info("move <district>")+""" to explore.
"""

DISTRICTS = [d.value for d in District]
RESOURCES  = [r.value for r in Resource]
RECIPES_   = list(RECIPES.keys())
BUILDINGS  = [b.value for b in BuildingKind if b!=BuildingKind.EMPTY]
ALL_CMDS   = sorted([
    "run","step","status","chronicle","diff","grid","list","person","find","news","nearby",
    "player","move","observe","scout","talk","buy","sell","donate","invest","withdraw",
    "finances","fund_harvest","craft","use_item","encourage","heal","organize_watch",
    "expose","recruit_militia","inspire_hero","auction","bid","claim","negotiate",
    "investigate","rival","expose_rival","build","save","export","autoexport","help","quit"
])

class TownCLI(cmd.Cmd):
    prompt = info("[town]> ")
    intro  = BANNER

    def __init__(self,town,engine):
        super().__init__()
        self.town=town; self.engine=engine
        self.player=Player(); self.actions=Actions(self.player,town,engine)
        self._auto_export=True; self._export_path="world_state.json"
        if readline is not None:
            try:
                readline.set_completer(self._complete)
                readline.set_completer_delims(" \t\n")
                if platform.system() == "Darwin":
                    readline.parse_and_bind("bind ^I rl_complete")
                else:
                    readline.parse_and_bind("tab: complete")
            except Exception as e:
                print(f"  Aviso: autocompletado no pudo activarse ({e})")

    def _complete(self, text, state):
        if state == 0:
            self._tab_opts = self._build_opts(text)
        try:
            return self._tab_opts[state]
        except IndexError:
            return None

    def _build_opts(self, text: str) -> list[str]:
        line = ""
        try:
            if readline:
                line = readline.get_line_buffer()
        except Exception:
            pass

        stripped = line.lstrip()
        parts    = stripped.split()

        cmd_name = ""
        if len(parts) >= 2:
            cmd_name = parts[0].lower()
        elif len(parts) == 1 and (stripped.endswith(" ") or stripped != text):
            cmd_name = parts[0].lower()

        if not cmd_name:
            cmd_opts  = [c for c in ALL_CMDS if c.startswith(text)]
            if cmd_opts:
                return cmd_opts
            return self._name_opts(text)

        elif cmd_name in {"talk","encourage","heal","expose","inspire_hero",
                          "person","find"}:
            return self._name_opts(text)

        elif cmd_name in {"buy","sell","donate"}:
            return [r for r in RESOURCES if r.startswith(text)]

        elif cmd_name == "craft":
            return [k for k in RECIPES_ if k.startswith(text)]

        elif cmd_name == "move":
            return [d for d in DISTRICTS if d.startswith(text)]

        elif cmd_name == "build":
            return [b for b in BUILDINGS if b.startswith(text)]

        elif cmd_name == "negotiate":
            names = [f.name.split()[0].lower() for f in self.town.factions]
            return [n for n in names if n.startswith(text.lower())]

        elif cmd_name == "autoexport":
            return [o for o in ["on","off"] if o.startswith(text)]

        return [c for c in ALL_CMDS if c.startswith(text)]

    def _name_opts(self, text: str) -> list[str]:
        tl = text.lower()
        first = [p.name.split()[0].lower() for p in self.town.population]
        full  = [p.name.lower()            for p in self.town.population]
        seen: set[str] = set()
        opts: list[str] = []
        for n in first + full:
            if n not in seen and n.startswith(tl):
                seen.add(n); opts.append(n)
        return opts

    def _resolve(self,query):
        person,msg=self.actions.resolve(query)
        if person: return person
        if msg and msg.startswith("MULTI:"):
            entries=msg[6:].split("|")
            print(warn("  Multiple matches for '"+query+"':"))
            people=[]
            for i,entry in enumerate(entries[:8],1):
                name,pid=entry.rsplit(":",1)
                p=self.town.by_id(pid)
                if p:
                    role=" [HERO]" if p.is_hero() else (" [VILLAIN]" if p.is_villain() else "")
                    print("  "+str(i)+". "+p.name+role+" ("+p.occupation.value+")")
                    people.append(p)
            try:
                choice=input(info("  Pick a number: ")).strip()
                idx=int(choice)-1
                if 0<=idx<len(people): return people[idx]
            except (ValueError,KeyboardInterrupt,EOFError): pass
            print(err("  Selection cancelled.")); return None
        print(err("  "+(msg or "Not found."))); return None

    def _export(self):
        try:
            data=self.town.snapshot(); data["player"]=self.player.snapshot()
            with open(self._export_path,"w",encoding="utf-8") as f:
                json.dump(data,f,ensure_ascii=False,separators=(",",":"))
        except Exception: pass

    def _print(self,result,tick=True):
        if tick and result.days_spent>0:
            for _ in range(result.days_spent): self.engine.step()
            self.player.days_active+=result.days_spent
        icon=ok("✓") if result.success else warn("~")
        print()
        lines=result.narrative.split("\n")
        print("  "+icon+"  "+lines[0])
        for l in lines[1:]: print("     "+l)
        if result.gold_spent: print(dim("     Gold remaining: "+str(round(self.player.gold))+"g"))
        if tick and result.days_spent: print(dim("     Day: "+str(self.town.tick)))
        if result.tip: print("\n  "+dim("Tip: ")+result.tip)
        print()
        self.player.record(result.narrative.split("\n")[0][:75])
        if self._auto_export: self._export()

    def _show_status(self):
        t=self.town; p=self.player
        print()
        print(bold("  === "+t.name.upper()+" — Day "+str(t.tick)+" ========================================"))
        print(stat_line("Happiness",t.avg_happiness()))
        print(stat_line("Health",   t.avg_health()))
        print(stat_line("Stability",t.stability*100))
        food=t.economy.get(Resource.FOOD); water=t.economy.get(Resource.WATER); pop=len(t.population)
        fc=C.G if food>pop*2 else (C.Y if food>pop else C.R)
        wc=C.G if water>pop*2 else (C.Y if water>pop else C.R)
        print("  Food  "+col(fc,str(round(food))+"u")+"  |  Water "+col(wc,str(round(water))+"u")+"  |  Treasury "+str(round(t.economy.treasury))+"g")
        print("  Pop: "+str(pop)+"  |  GDP: "+str(round(t.economy.gdp))+"g/day  |  Corruption: "+str(round(t.economy.corruption,2)))
        heroes=t.heroes(); villains=t.villains()
        if heroes:   print("  "+col(C.Y,"Heroes:  ")+" "+", ".join(h.name for h in heroes))
        if villains: print("  "+col(C.R,"Villains:")+" "+", ".join(v.name for v in villains))
        if t.crisis and not t.crisis.resolved:
            c=t.crisis
            if c.active:
                print("  "+col(C.R,"ACTIVE CRISIS: "+c.type.value.upper()+" (day "+str(c.days_active+1)+" of 5)"))
            elif c.days_until<=8:
                print("  "+col(C.Y,"WARNING: "+c.type.value+" in "+str(c.days_until)+" days!"))
        if t.auction and not t.auction.closed:
            print("  "+col(C.B,"AUCTION: "+str(len(t.auction.lots))+" items — closes Day "+str(t.auction.day_close)+" — type 'auction'"))
        print()
        print(bold("  Envoy")+"  Gold: "+col(C.Y,str(round(p.gold))+"g")+"  Rep: "+str(round(p.reputation))+"/100  District: "+col(C.CY,p.district))
        if t.news:
            print()
            for line in t.news[-3:]:
                lc=(C.R if any(w in line for w in ["VILLAIN","OBITUARY","CRASH","CRISIS","plague","fire","EXPOSED"])
                    else C.Y if any(w in line for w in ["HERO","AUCTION","FACTION","boom","harvest","festival","CRAFTED"])
                    else C.DIM)
                print("  "+col(lc,"»")+" "+line)
        print()

    def _fmt_chronicle_line(self, ch: dict) -> str:
        jc = C.G if ch["avg_happiness"]>60 else (C.Y if ch["avg_happiness"]>35 else C.R)
        ev = " "+col(C.Y,chr(9889)+" "+ch["events"][0][:45]) if ch.get("events") else ""
        de = " "+col(C.R,chr(10013)+" "+ch["deaths"][0]) if ch.get("deaths") else ""
        au = " "+col(C.B,"[AUCTION]") if ch["tick"]%10==1 else ""
        return ("  "+dim("Day "+str(ch["tick"]).rjust(4))+
                "  pop:"+str(ch["population"])+
                "  joy:"+col(jc,str(ch["avg_happiness"])).ljust(15)+
                "  "+str(round(ch["treasury"]))+"g"+ev+de+au)

    def do_run(self,arg):
        try: n=max(1,int(arg.strip())) if arg.strip() else 1
        except: print(err("  Usage: run <number>")); return
        print(info("\n  Advancing "+str(n)+" day(s)..."))
        from collections import deque
        if n <= 20:
            for ch in self.engine.run(n):
                print(self._fmt_chronicle_line(ch))
        else:
            recent: deque = deque(maxlen=12)
            for ch in self.engine.run(n):
                recent.append(ch)
            for ch in recent:
                print(self._fmt_chronicle_line(ch))
        print(ok("\n  Reached Day "+str(self.town.tick)+"."))
        print()
        self._show_status()
        if self._auto_export: self._export()

    def do_step(self,arg):
        self.engine.step()
        ch=self.town.chronicle[-1] if self.town.chronicle else {}
        print(ok("\n  Day "+str(self.town.tick)))
        for ev in ch.get("events",[]): print("  "+col(C.Y,chr(9889))+" "+ev)
        for d  in ch.get("deaths",[]): print("  "+col(C.R,chr(10013))+" "+d)
        for g  in ch.get("games", []): print("  "+col(C.B,"[FACTION]")+" "+g)
        self._show_status()
        if self._auto_export: self._export()

    def do_status(self,arg):
        self._show_status()

    def do_chronicle(self,arg):
        try: tick=int(arg.strip()) if arg.strip() else self.town.tick
        except: tick=self.town.tick
        ch=next((c for c in self.town.chronicle if c["tick"]==tick),None)
        if not ch: print(warn("  No chronicle for day "+str(tick)+".")); return
        print(); print(bold("  CHRONICLE — Day "+str(tick)))
        print(dim("  "+"-"*50))
        print("  Population: "+str(ch["population"]))
        print(stat_line("  Happiness",ch["avg_happiness"]))
        print(stat_line("  Health",   ch["avg_health"]))
        print(stat_line("  Stability",ch["stability"]*100))
        print("  Treasury: "+str(round(ch["treasury"]))+"g  |  GDP: "+str(round(ch["gdp"]))+"g")
        print("  Food: "+str(round(ch["food"]))+"u  |  Water: "+str(round(ch["water"]))+"u")
        if ch.get("events"):
            print("\n  "+bold("Events:"))
            for e in ch["events"]: print("    "+col(C.Y,chr(9889))+" "+e)
        if ch.get("deaths"):
            print("\n  "+bold("Deaths:"))
            for d in ch["deaths"]: print("    "+col(C.R,chr(10013))+" "+d)
        if ch.get("games"):
            print("\n  "+bold("Factions:"))
            for g in ch["games"]: print("    "+col(C.B,"[F]")+" "+g)
        print()

    def do_diff(self,arg):
        parts=arg.strip().split()
        if len(parts)<2: print(err("  Usage: diff <day_a> <day_b>")); return
        try: ta,tb=int(parts[0]),int(parts[1])
        except: print(err("  Days must be numbers.")); return
        ca=next((c for c in self.town.chronicle if c["tick"]==ta),None)
        cb=next((c for c in self.town.chronicle if c["tick"]==tb),None)
        if not ca: print(warn("  No chronicle for day "+str(ta)+".")); return
        if not cb: print(warn("  No chronicle for day "+str(tb)+".")); return
        print(); print(bold("  DIFF  Day "+str(ta)+" to Day "+str(tb)+" ("+str(tb-ta)+" days)"))
        print(dim("  "+"-"*50))
        for label,key,mult in [("Population","population",None),("Happiness","avg_happiness",None),
                                ("Health","avg_health",None),("Stability","stability",100),
                                ("Treasury","treasury",None),("GDP","gdp",None),
                                ("Food","food",None),("Water","water",None)]:
            ov=(ca.get(key,0) or 0)*(mult or 1); nv=(cb.get(key,0) or 0)*(mult or 1)
            delta=nv-ov
            if abs(delta)<0.5: continue
            sign="+" if delta>=0 else ""
            print("  "+label.ljust(14)+" "+str(round(ov,1)).rjust(9)+" -> "+str(round(nv,1)).rjust(9)+"  "+col(C.G if delta>=0 else C.R,sign+str(round(delta,1))))
        print()

    def do_grid(self,arg):
        t=self.town
        dist_col={District.FARMING:C.G,District.MARKET:C.Y,District.CIVIC:C.CY,
                  District.MILITARY:C.R,District.HEALING:C.B,District.SLUMS:C.DIM}
        print("\n  Map of "+bold(t.name)+"  ("+str(t.width)+"x"+str(t.height)+")")
        print("  Districts: "+col(C.G,"F=Farming")+" "+col(C.Y,"M=Market")+" "+col(C.CY,"C=Civic")+" "+col(C.R,"B=Military")+" "+col(C.B,"H=Healing")+" "+col(C.DIM,"S=Slums"))
        print("  Buildings: H=house F=farm $=market S=school T=tavern B=barracks +=hospital W=workshop A=hall M=mine X=temple")
        player_pos=None
        if self.player.district:
            cells=[c for row in t.grid for c in row if c.district.value==self.player.district and c.building.value!="empty"]
            if cells: player_pos=(cells[0].x,cells[0].y)
        print()
        print(dim("     "+" ".join(str(x) for x in range(t.width))))
        for y in range(t.height):
            row=[dim(str(y).rjust(2)+"  ")]
            for x in range(t.width):
                cell=t.cell(x,y)
                icon=cell.icon()
                c=dist_col.get(cell.district,C.DIM)
                if player_pos and (x,y)==player_pos: icon=col(C.BLD,"@")
                elif cell.building_level>1: icon=col(C.Y,icon)
                else: icon=col(c,icon)
                row.append(icon)
            print(" ".join(row))
        print()

    def do_list(self,arg):
        t=self.town; filter_occ=arg.strip().lower() if arg.strip() else None
        pop=[p for p in t.population if p.occupation.value.lower()==filter_occ] if filter_occ else t.population
        if filter_occ and not pop: print(warn("  No citizens with occupation '"+filter_occ+"'.")); return
        pop_s=sorted(pop,key=lambda p:p.wealth,reverse=True)[:25]
        print("\n  "+bold(t.name)+" — "+str(len(t.population))+" citizens"+((" ("+filter_occ+")") if filter_occ else ""))
        print(dim("  "+"ID".ljust(7)+" "+"Name".ljust(22)+" "+"Occupation".ljust(14)+" HP   Joy    Gold   District"))
        print(dim("  "+"-"*75))
        for p in pop_s:
            rt=(col(C.Y," *") if p.is_hero() else col(C.R," !") if p.is_villain() else "")
            hc=C.G if p.health>60 else (C.Y if p.health>30 else C.R)
            jc=C.G if p.happiness>60 else (C.Y if p.happiness>30 else C.R)
            wc=t.cell(*p.work); d=wc.district.value[:3] if wc else "?"
            print("  "+dim(p.id).ljust(12)+" "+p.name.ljust(22)+" "+p.occupation.value.ljust(14)+
                  " "+col(hc,str(round(p.health))).rjust(8)+" "+col(jc,str(round(p.happiness))).rjust(8)+
                  " "+str(round(p.wealth)).rjust(6)+"g  "+d+rt)
        if len(t.population)>25: print(dim("  ... and "+str(len(t.population)-25)+" more."))
        print()

    def do_person(self,arg):
        if not arg.strip(): print(err("  Usage: person <name>")); return
        p=self._resolve(arg.strip())
        if not p: return
        print()
        role_str=(" ["+col(C.Y if p.is_hero() else C.R,p.role.value.upper())+"]") if p.role!=SpecialRole.NONE else ""
        print(bold("  == "+p.name+role_str+" =="))
        print("  Age: "+str(round(p.age))+"y  |  Job: "+p.occupation.value)
        if p.special_ability: print("  Ability: "+col(C.Y,p.special_ability))
        print()
        print(stat_line("Health",   p.health))
        print(stat_line("Happiness",p.happiness))
        print(stat_line("Energy",   p.energy))
        print("\n  Wealth: "+col(C.Y,str(round(p.wealth))+"g")+"  |  Income: +"+str(round(p.income))+"g/day")
        print("\n  Traits: "+", ".join(col(C.CY,t.value) for t in p.traits))
        print("\n  Top skills:")
        for s,v in sorted(p.skills.items(),key=lambda x:x[1],reverse=True)[:5]:
            sc=C.G if v>65 else (C.Y if v>40 else C.DIM)
            print("    "+s.ljust(18)+" "+bar(v,100,12)+" "+col(sc,str(round(v))))
        bond=self.player.bonds.get(p.id,0.0)
        if bond>0:
            bl="acquaintance" if bond<0.35 else ("friend" if bond<0.65 else "trusted ally")
            print("\n  Your bond: "+col(C.CY,bl)+" ("+str(round(bond,2))+")")
        print()

    def do_find(self,arg):
        name=arg.strip().lower()
        if not name: print(err("  Usage: find <name>")); return
        results=self.town.find(name)
        if not results: print(warn("  Nobody named '"+name+"' in town.")); return
        for p in results:
            rt=col(C.Y," *") if p.is_hero() else (col(C.R," !") if p.is_villain() else "")
            wc=self.town.cell(*p.work); d=wc.district.value if wc else "?"
            print("  "+dim(p.id)+"  "+bold(p.name)+rt+"  "+p.occupation.value+"  HP:"+str(round(p.health))+" Joy:"+str(round(p.happiness))+" Gold:"+str(round(p.wealth))+"g  ["+d+"]")

    def do_nearby(self,arg):
        self._print(self.actions.nearby(),tick=False)

    def do_news(self,arg):
        try: n=int(arg.strip()) if arg.strip() else 12
        except: n=12
        print(); print(bold("  === NEWS ====================================================="))
        for line in self.town.news[-n:]:
            lc=(C.R if any(w in line for w in ["VILLAIN","OBITUARY","CRASH","CRISIS","plague","fire","EXPOSED","FAILED"])
                else C.Y if any(w in line for w in ["HERO","AUCTION","FACTION","boom","harvest","festival","CRAFTED","BUILD","NEGOTIATION"])
                else C.DIM)
            print("  "+col(lc,"»")+" "+line)
        print()

    def do_player(self,arg):
        p=self.player; t=self.town
        print(); print(bold("  == "+p.name+" =="))
        print("  Gold: "+col(C.Y,str(round(p.gold))+"g")+"  |  Rep: "+str(round(p.reputation))+"/100  |  District: "+col(C.CY,p.district)+"  |  Day: "+str(p.days_active))
        print()
        for label,val in [("Diplomacy",p.diplomacy),("Trade",p.trade_skill),("Leadership",p.leadership),("Medicine",p.medicine),("Charisma",p.charisma)]:
            print(stat_line("  "+label,val))
        active=[i for i in p.investments if not i.returned]
        if active:
            print("\n  Investments: "+str(len(active))+" active, "+str(round(sum(i.amount for i in active)))+"g invested")
        if p.crafted_items:
            print("\n  Crafted items: "+", ".join(ci.name for ci in p.crafted_items))
        avail_here=[]
        from classes import DISTRICT_ACTIONS
        for d in District:
            if d.value==p.district: avail_here=DISTRICT_ACTIONS.get(d,[])
        if avail_here: print("\n  Actions available here: "+", ".join(avail_here))
        print()

    def do_move(self,arg):
        if not arg.strip(): print(err("  Usage: move <district>  Options: "+", ".join(DISTRICTS))); return
        self._print(self.actions.move(arg.strip()),tick=False)

    def do_observe(self,arg):
        self._print(self.actions.observe())

    def do_scout(self,arg):
        self._print(self.actions.scout())

    def do_talk(self,arg):
        if not arg.strip(): print(err("  Usage: talk <name>")); return
        p=self._resolve(arg.strip())
        if not p: return
        self._print(self.actions.talk(p.id))

    def do_buy(self,arg):
        parts=arg.strip().split()
        if len(parts)<2: print(err("  Usage: buy <resource> <amount>")); return
        try: amt=float(parts[1])
        except: print(err("  Amount must be a number.")); return
        self._print(self.actions.buy(parts[0],amt))

    def do_sell(self,arg):
        parts=arg.strip().split()
        if len(parts)<2: print(err("  Usage: sell <resource> <amount>")); return
        try: amt=float(parts[1])
        except: print(err("  Amount must be a number.")); return
        self._print(self.actions.sell(parts[0],amt))

    def do_donate(self,arg):
        parts=arg.strip().split()
        if len(parts)<2: print(err("  Usage: donate <resource> <amount>")); return
        try: amt=float(parts[1])
        except: print(err("  Amount must be a number.")); return
        self._print(self.actions.donate(parts[0],amt))

    def do_invest(self,arg):
        try: amt=float(arg.strip())
        except: print(err("  Usage: invest <amount>")); return
        self._print(self.actions.invest(amt))

    def do_withdraw(self,arg):
        self._print(self.actions.withdraw())

    def do_finances(self,arg):
        self._print(self.actions.finances(),tick=False)

    def do_fund_harvest(self,arg):
        self._print(self.actions.fund_harvest())

    def do_craft(self,arg):
        recipe=arg.strip() if arg.strip() else None
        self._print(self.actions.craft(recipe),tick=(recipe is not None))

    def do_use_item(self,arg):
        self._print(self.actions.use_item(arg.strip() if arg.strip() else None),tick=(arg.strip()!=""))

    def do_encourage(self,arg):
        if not arg.strip(): print(err("  Usage: encourage <name>")); return
        p=self._resolve(arg.strip())
        if not p: return
        self._print(self.actions.encourage(p.id))

    def do_heal(self,arg):
        if not arg.strip(): print(err("  Usage: heal <name>")); return
        p=self._resolve(arg.strip())
        if not p: return
        self._print(self.actions.heal(p.id))

    def do_organize_watch(self,arg):
        self._print(self.actions.organize_watch())

    def do_expose(self,arg):
        if not arg.strip(): print(err("  Usage: expose <name>")); return
        p=self._resolve(arg.strip())
        if not p: return
        self._print(self.actions.expose(p.id))

    def do_recruit_militia(self,arg):
        self._print(self.actions.recruit_militia())

    def do_inspire_hero(self,arg):
        if not arg.strip(): print(err("  Usage: inspire_hero <name>")); return
        p=self._resolve(arg.strip())
        if not p: return
        self._print(self.actions.inspire_hero(p.id))

    def do_auction(self,arg):
        self._print(self.actions.auction_status(),tick=False)

    def do_bid(self,arg):
        parts=arg.strip().split()
        if len(parts)<2: print(err("  Usage: bid <slot> <amount>")); return
        self._print(self.actions.bid(parts[0],parts[1]),tick=False)

    def do_claim(self,arg):
        self._print(self.actions.claim_won_items(),tick=False)

    def do_negotiate(self,arg):
        parts=arg.strip().split() if arg.strip() else []
        f1=parts[0] if len(parts)>0 else None; f2=parts[1] if len(parts)>1 else None
        self._print(self.actions.negotiate(f1,f2))

    def do_investigate(self,arg):
        self._print(self.actions.investigate())

    def do_rival(self,arg):
        self._print(self.actions.rival_status(),tick=False)

    def do_expose_rival(self,arg):
        self._print(self.actions.expose_rival())

    def do_build(self,arg):
        parts=arg.strip().split()
        if not parts: print(err("  Usage: build <building> [x y]")); return
        bname=parts[0]; x=parts[1] if len(parts)>2 else ""; y=parts[2] if len(parts)>2 else ""
        self._print(self.actions.build(bname,x,y))

    def do_journal(self,arg):
        try: n=int(arg.strip()) if arg.strip() else 15
        except: n=15
        j=self.player.journal[-n:]
        if not j: print(info("  No journal entries yet.")); return
        print(); print(bold("  === JOURNAL ==="))
        for entry in j:
            print("  Day "+str(entry["day"]).rjust(4)+"  "+col(C.CY,entry["action"].ljust(30))+"  "+entry["outcome"])
        print()

    def do_autoexport(self,arg):
        if arg.strip().lower()=="off": self._auto_export=False; print(info("  Auto-export off."))
        else: self._auto_export=True; print(ok("  Auto-export on."))

    def do_export(self,arg):
        self._export(); print(ok("  Exported (day "+str(self.town.tick)+")."))

    def do_save(self,arg):
        path=arg.strip() or "save.json"
        try:
            data=self.town.snapshot(); data["player"]=self.player.snapshot()
            with open(path,"w",encoding="utf-8") as f: json.dump(data,f,indent=2,ensure_ascii=False)
            print(ok("  Saved to '"+path+"' (day "+str(self.town.tick)+")."))
        except Exception as e: print(err("  Error: "+str(e)))

    def do_help(self,arg):
        if arg.strip(): super().do_help(arg); return
        cats={
            "Time":     ["run <N>","step"],
            "Observe":  ["status","chronicle [N]","diff <a> <b>","grid","list [occ]","person <name>","find <name>","news [N]","nearby","journal [N]"],
            "Move":     ["move <district>   (farming|market|civic|military|healing|slums)"],
            "Player":   ["player","finances","investigate","rival"],
            "Explore":  ["observe","scout","talk <name>"],
            "Economy":  ["buy <res> <N>","sell <res> <N>","donate <res> <N>","invest <N>","withdraw","fund_harvest"],
            "Craft":    ["craft [recipe]","use_item [name]"],
            "Auction":  ["auction","bid <slot> <N>","claim"],
            "Social":   ["encourage <name>","heal <name>","inspire_hero <name>"],
            "Security": ["organize_watch","expose <name>","recruit_militia"],
            "Diplomacy":["negotiate [f1] [f2]","expose_rival"],
            "Build":    ["build <building> [x y]"],
            "File":     ["save [file]","export","autoexport on|off"],
        }
        print()
        for cat,cmds in cats.items():
            print(bold("  "+cat))
            for c in cmds: print("    "+info(c))
        print()
        print(dim("  Tab autocomplete on names, resources, districts, recipes."))
        print(dim("  'help <command>' for detail on any command."))
        print()

    def do_quit(self,arg):
        print(dim("\n  Goodbye.\n")); return True
    do_exit=do_quit; do_q=do_quit

    def default(self,line):
        print(err("  Unknown command '"+line+"'. Type 'help'."))

def main():
    parser=argparse.ArgumentParser(description="Town Simulation — The Envoy")
    parser.add_argument("--name",       type=str,default="Aldenmoor")
    parser.add_argument("--population", type=int,default=150)
    parser.add_argument("--width",      type=int,default=10)
    parser.add_argument("--height",     type=int,default=10)
    parser.add_argument("--seed",       type=int,default=42)
    args=parser.parse_args()
    print(info("  Generating town..."))
    town=generate_town(name=args.name,width=args.width,height=args.height,
                       population_size=args.population,seed=args.seed)
    engine=Engine(town)
    cli=TownCLI(town,engine); cli._export()
    try: cli.cmdloop()
    except KeyboardInterrupt: print(dim("\n\n  Interrupted.\n"))

if __name__=="__main__": main()
