"""Stage 2 and 3: the town's member list, then one name per speaker number."""

import collections
import difflib
import functools
import math
import re

C = collections.Counter
MEMT = re.compile(
    "mayor|chair|council|counsel|alder|commissioner|supervisor|trustee|select|board|legislator|freeholder|president|member"
)


@functools.lru_cache(400000)
def phon(s):
    s = re.sub("[^a-z]", "", s.lower())
    for a, b in (
        ("ph", "f"),
        ("ck", "k"),
        ("sch", "s"),
        ("sh", "s"),
        ("ch", "k"),
        ("tz", "s"),
        ("kn", "n"),
        ("wr", "r"),
        ("gh", ""),
        ("mc", "mak"),
        ("x", "ks"),
        ("q", "k"),
        ("c", "k"),
        ("g", "k"),
        ("z", "s"),
        ("v", "f"),
        ("b", "p"),
        ("d", "t"),
        ("j", "k"),
        ("y", "i"),
        ("h", ""),
    ):
        s = s.replace(a, b)
    s = re.sub("[aeiou]+", "a", s)
    s = re.sub("(.)\\1+", "\\1", s)
    s = re.sub("a$", "", s) if len(s) > 2 else s
    return s


@functools.lru_cache(2000000)
def sim(a, b):
    a, b = (a.lower(), b.lower())
    if a == b:
        return 1.0
    if a in COMMON and b in COMMON and (phon(a) != phon(b)):
        return 0.5
    r = difflib.SequenceMatcher(None, a, b).ratio()
    pa, pb = (phon(a), phon(b))
    if pa == pb:
        return max(r, 0.9 if len(pa) > 2 and r >= 0.4 else 0.8 if r >= 0.5 else r)
    q = difflib.SequenceMatcher(None, pa, pb).ratio()
    return max(r, q * 0.95 if min(len(pa), len(pb)) >= 4 else r)


TH = 0.78
COMMON = set()


def same(a, b):
    return sim(a, b) >= TH


NICK = {}
for g in [
    "robert rob bob bobby",
    "william will bill billy",
    "michael mike",
    "james jim jimmy",
    "thomas tom tommy",
    "richard rick dick rich",
    "joseph joe",
    "charles chuck charlie",
    "daniel dan danny",
    "david dave",
    "steven steve stephen",
    "christopher chris",
    "matthew matt",
    "anthony tony",
    "patricia pat patty trish",
    "elizabeth liz beth betsy",
    "katherine kathy kate katie catherine cathy",
    "jennifer jen jenny",
    "susan sue suzanne",
    "deborah debbie deb debra",
    "edward ed eddie",
    "ronald ron ronnie",
    "donald don",
    "kenneth ken kenny",
    "gregory greg",
    "timothy tim",
    "jeffrey jeff geoffrey",
    "lawrence larry",
    "gerald jerry",
    "samuel sam",
    "benjamin ben",
    "andrew andy drew",
    "nicholas nick",
    "alexander alex",
    "jonathan jon john",
    "joshua josh",
    "zachary zach",
    "margaret maggie peggy",
    "victoria vicki vicky",
    "barbara barb",
    "cynthia cindy",
    "pamela pam",
    "judith judy",
    "theodore ted",
    "phillip phil philip",
    "raymond ray",
    "frederick fred",
    "leonard len lenny",
    "walter walt",
    "douglas doug",
    "stanley stan",
    "vincent vince",
    "peter pete",
    "patrick pat",
]:
    for n in g.split():
        NICK.setdefault(n, set()).add(g.split()[0])


def fsame(a, b):
    a, b = (a.lower(), b.lower())
    if len(a) == 1 or len(b) == 1:
        return a[0] == b[0]
    return bool(NICK.get(a, set()) & NICK.get(b, set())) or sim(a, b) >= 0.74


def spelled_alike(a, b):
    """Close in letters, not only in sound: Jolly and Jollie, but not Harrison and Ericson."""
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() >= 0.6


def _first_alike(a, b):
    a, b = a.lower(), b.lower()
    nick = NICK.get(a, set()) & NICK.get(b, set())
    return bool(nick) or (fsame(a, b) and difflib.SequenceMatcher(None, a, b).ratio() >= 0.7)


class Town:
    """surname clusters with titles and first names, from every meeting and list we hold for one government"""

    def __init__(s):
        s.sur = C()
        s.mtg = collections.defaultdict(set)
        s.title = collections.defaultdict(C)
        s.full = collections.defaultdict(C)
        s.src = collections.defaultdict(set)

    def add(s, p, title, mid, w, src):
        l = p[-1].lower()
        s.sur[l] += w
        s.mtg[l].add(mid)
        s.src[l].add(src)
        if title:
            s.title[l][title] += 1
        if len(p) > 1:
            s.full[l][p[0].lower()] += w

    def build(s):
        s.cl = []
        pr = lambda l: (
            (4 if "roster" in s.src[l] else 0)
            + (2 if "summary" in s.src[l] else 0)
            + math.log1p(len(s.mtg[l]))
            + 0.3 * math.log1p(s.sur[l])
        )
        s.map = {}
        s.blk = collections.defaultdict(list)
        for l in sorted(s.sur, key=pr, reverse=True):
            k = (phon(l) or l)[0]
            best = max(
                ((sim(l, s.cl[i]["name"]), i) for i in s.blk[k] if s.cl[i]["member"] or s.cl[i]["name"] == l),
                default=(0, -1),
            )
            if best[0] >= 0.8 and best[0] < 1 and not s.joins(l, s.cl[best[1]]):
                best = (0, -1)
            if best[0] >= 0.8 and (
                best[0] >= 0.97
                or (s.cl[best[1]]["member"] and len(s.mtg[l]) * 3 <= len(s.mtg[s.cl[best[1]]["name"]]) + 3)
            ):
                c = s.cl[best[1]]
            else:
                c = {
                    "name": l,
                    "first": C(),
                    "title": C(),
                    "mtg": set(),
                    "member": False,
                    "src": set(),
                }
                s.cl.append(c)
                s.blk[k].append(len(s.cl) - 1)
            s.map[l] = c
            c["first"] += s.full[l]
            c["title"] += s.title[l]
            c["mtg"] |= s.mtg[l]
            c["src"] |= s.src[l]
            c["member"] = (
                c["member"] or "roster" in s.src[l] or sum((v for k, v in c["title"].items() if MEMT.search(k))) >= 2
            )
        for c in s.cl:
            g = []
            for f, v in c["first"].most_common():
                for h in g:
                    if fsame(f, h[0]):
                        h[1] += v
                        break
                else:
                    g.append([f, v])
            g.sort(key=lambda h: -h[1])
            tot = sum(h[1] for h in g)
            c["firsts"] = g
            c["best"] = g[0][0] if g and len(g[0][0]) > 1 and (g[0][1] / tot >= 0.6) else None

    def joins(s, l, c):
        """Is surname ``l`` a misspelling of cluster ``c``? Not when someone else says it as their own full name."""
        if not s.full[l] or any(MEMT.search(t) for t in s.title[l]):
            return True
        f = s.full[l].most_common(1)[0][0]
        return spelled_alike(l, c["name"]) and any(_first_alike(f, g) for g in c["first"])

    def find(s, l):
        l = l.lower()
        if l in s.map:
            return s.map[l]
        b = max(
            ((sim(l, s.cl[i]["name"]), i) for i in s.blk[(phon(l) or l)[0]] if s.cl[i]["member"]),
            default=(0, -1),
        )
        return s.cl[b[1]] if b[0] >= 0.8 else None


def resolve(cl, words, town, summ, firstset, surset, says=None, drop=None, func=None, ti=None):
    """cl: clues; summ: names in the meeting's summary [tokens]; -> {spk: dict(first,last,title,score,share,why)}"""
    ents = []

    def canon(p, title=None):
        l = p[-1]
        f = p[0] if len(p) > 1 else None
        seat = town.find(l) if town and not f else None
        if seat and seat["member"] and seat["best"]:
            others = [q for q in summ if len(q) > 1 and same(q[-1], l) and not fsame(q[0], seat["best"])]
            if others:  # a member and a resident share a surname: "Councilman Reed" is the member, "Mr. Reed" could be either
                return (seat["best"], seat["name"], "town") if title and MEMT.search(title) else (None, l, None)
        for q in summ:
            if len(q) > 1 and same(q[-1], l) and (f is None or (_first_alike(q[0], f) and spelled_alike(q[-1], l))):
                return (q[0], q[-1], "summary")
        c = town.find(l) if town else None
        if f and c and c["name"] != l.lower() and not (c["best"] and _first_alike(f, c["best"]) and spelled_alike(l, c["name"])):
            # "Anna Reedis" is not Councilmember Reed: a full name keeps its own surname unless the first name agrees
            return (f, l, None)
        if c and c["member"] and (f is None or c["best"] is None or fsame(f, c["best"])):
            return (f if f and len(f) > 1 else c["best"], c["name"], "town")
        return (f, l, None)

    def ent(p, title):
        single = len(p) == 1 and (not title)
        if (
            single
            and p[0].lower() in firstset
            and (p[0].lower() not in surset or firstset[p[0].lower()] >= surset[p[0].lower()])
        ):
            x = p[0].lower()
            g = [e for e in ents if e["f"] and _first_alike(e["f"], x)]
            if len(g) == 1:
                return g[0]
            if g:
                return None
            e = {"f": x, "l": None, "s": None}
            ents.append(e)
            return e
        if single:
            x = p[0].lower()
            for e in ents:
                if e["f"] and fsame(e["f"], x):
                    return e
                if e["l"] and same(e["l"], x):
                    return e
            c = town.find(x) if town else None
            if c and c["member"]:
                f, l, s = canon(p, title)
            else:
                return None
        else:
            f, l, s = canon(p, title)
        for e in ents:
            if e["l"] and same(e["l"], l) and (not f or not e["f"] or fsame(f, e["f"])):
                if s and not f and e["f"] and not e["s"] and l.lower() != e["l"].lower():
                    continue  # "Councilmember Reed", first name not known, is not the resident Anna Reedis
                if f and (not e["f"] or len(e["f"]) == 1):
                    e["f"] = f
                if s and (not e["s"]):
                    e["l"] = l
                    e["s"] = s
                    e["f"] = f or e["f"]
                return e
        if f:
            for e in ents:
                if e["l"] is None and fsame(e["f"], f):
                    e.update(f=f, l=l, s=s)
                    return e
        e = {"f": f, "l": l, "s": s}
        ents.append(e)
        return e

    sc = collections.defaultdict(lambda: collections.defaultdict(float))
    why = collections.defaultdict(list)
    tit = collections.defaultdict(C)
    order = sorted(cl, key=lambda c: (-(len(c[1]) > 1), -c[4]))
    cnt = C()
    for c in order:
        sp, p, t, kind, w = c[:5]
        if drop and drop(c):
            continue
        if len(p) == 1 and (not t) and (not (p[0].lower() in firstset or p[0].lower() in surset)):
            continue
        e = ent(p, t)
        if e is None:
            continue
        i = ents.index(e)
        cnt[sp, i, kind] += 1
        sc[sp][i] += w / (1 + 0.25 * (cnt[sp, i, kind] - 1))
        why[sp, i].append(c)
        if t:
            tit[i][t] += 1
    if func:
        ch = sorted(((f["chair"], s) for s, f in func.items()), reverse=True)
        if ch and ch[0][0] >= 4 and (len(ch) < 2 or ch[0][0] >= 2 * ch[1][0]):
            cs = ch[0][1]
            tl = C()
            for s, t, p in ti or []:
                if (
                    s != cs
                    and t
                    and re.fullmatch(
                        "mayor|chair(?:man|woman|person)?|council president|president",
                        t,
                    )
                ):
                    tl[p[-1].lower()] += 1
            if tl:
                l, v = tl.most_common(1)[0]
                tot = sum((x for k, x in tl.items()))
                mine = sum((x for k, x in tl.items() if same(k, l)))
                if mine / tot >= 0.6:
                    e = ent([l.capitalize()], "mayor")
                    i = ents.index(e)
                    sc[cs][i] += min(2.0, 0.8 + 0.3 * mine)
                    why[cs, i].append(
                        (
                            cs,
                            [l],
                            "mayor",
                            "chair",
                            1,
                            0,
                            f"runs the meeting; others say Mayor/Chair {l} {mine} times",
                            "",
                        )
                    )
                    tit[i]["chair"] += 1
    if says:
        for (sp, p), v in says.items():
            for i, e in enumerate(ents):
                if sc.get(sp, {}).get(i) and e["l"] and same(e["l"], p):
                    sc[sp][i] -= min(1.2, 0.4 * v)
    out = {}
    cand = sorted(((v, sp, i) for sp in sc for i, v in sc[sp].items() if v > 0), reverse=True)
    used = set()
    tot_e = C()
    for v, sp, i in cand:
        tot_e[i] += v
    for v, sp, i in cand:
        if sp in out:
            continue
        ts = sum(x for x in sc[sp].values() if x > 0)
        if i in used:
            continue
        out[sp] = {
            "f": ents[i]["f"],
            "l": ents[i]["l"],
            "src": ents[i]["s"],
            "score": round(v, 2),
            "share": round(v / ts, 2),
            "eshare": round(v / tot_e[i], 2),
            "title": tit[i].most_common(1)[0][0] if tit[i] else None,
            "why": why[sp, i],
            "kinds": sorted({c[3] for c in why[sp, i]}),
        }
        used.add(i)
    return out
