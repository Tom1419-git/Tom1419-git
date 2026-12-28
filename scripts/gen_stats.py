#!/usr/bin/env python3
"""Genere le panneau de statistiques du profil en SVG (sans service tiers).

Les images vivent dans ce depot (assets-readme/), donc elles s'affichent toujours, meme si un service externe tombe.
Source des chiffres : l'API GraphQL de GitHub, avec le jeton GH_TOKEN (ou `gh auth token` en local). Bibliotheque
standard uniquement. Sortie : un panneau par langue, theme et largeur, plus stats.json.

    GH_TOKEN=... python3 scripts/gen_stats.py [Tom1419-git]
"""
import base64
import datetime as dt
import html
import json
import os
import subprocess
import sys
import urllib.request

LOGIN = sys.argv[1] if len(sys.argv) > 1 else "Tom1419-git"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets-readme")

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false, first: 100) {
      totalCount
      nodes { stargazerCount languages(first: 12, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions totalIssueContributions
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
  }
}"""

THEMES = {  # memes couleurs que l'en-tete du profil
    "clair": dict(bg="#f4f3ef", ink="#0e0e0e", soft="#5c5a54", accent="#e8461a", rule="#d9d6cc"),
    "sombre": dict(bg="#161a20", ink="#f3f5f8", soft="#a3aab5", accent="#ff6a3d", rule="#2f3742"),
}
TEXTS = {
    "fr": dict(title="Le profil en chiffres", contributions="contributions en 12 mois", week="Activité par semaine", commits="commits",
               prs="pull requests", issues="issues", repos="dépôts publics", stars="étoiles reçues", followers="abonnés",
               cur="jours de suite", longest="jours, record", langs="Langages des dépôts publics", sep="\u202f", dec=",", pct="\u202f%",
               months="janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split()),
    "en": dict(title="The profile in numbers", contributions="contributions in 12 months", week="Activity per week", commits="commits",
               prs="pull requests", issues="issues", repos="public repos", stars="stars received", followers="followers",
               cur="days in a row", longest="days, record", langs="Languages in public repositories", sep="\u202f", dec=".", pct="%",
               months="Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()),
}


def token():
    t = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if t:
        return t
    return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body, {
        "Authorization": "bearer " + token(), "Content-Type": "application/json", "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if "errors" in data or not data.get("data", {}).get("user"):
        raise SystemExit("GraphQL: " + json.dumps(data.get("errors", data))[:300])
    return data["data"]["user"]


def streaks(days):
    """(serie en cours, plus longue serie) sur les jours du calendrier. Aujourd'hui sans contribution ne casse pas la serie."""
    counts = [(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for d in days]
    longest = run = 0
    for _, c in counts:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    cur = 0
    i = len(counts) - 1
    if i >= 0 and counts[i][1] == 0:
        i -= 1
    while i >= 0 and counts[i][1] > 0:
        cur += 1
        i -= 1
    return cur, longest


def font():
    """Inter, reduite aux caracteres utiles et placee dans l'image : GitHub ne charge aucune police externe dans un SVG."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "inter-extrait.woff2"), "rb") as f:
        return base64.b64encode(f.read()).decode()


def panel(t, x, d, mobile):
    """Le panneau complet, en version large (1600) ou telephone (900)."""
    num = lambda n: f"{n:,}".replace(",", x["sep"])
    pct = lambda v: f"{v:.1f}".replace(".", x["dec"]) + x["pct"]
    out = []

    def text(px, py, size, value, color="ink", weight=500, anchor="start", spacing=0):
        out.append(f'<text x="{px:.1f}" y="{py:.1f}" font-size="{size}" font-weight="{weight}" fill="{t[color]}" text-anchor="{anchor}"'
                   f' letter-spacing="{spacing}">{html.escape(str(value))}</text>')

    def rule(py):
        out.append(f'<path d="M{m} {py}H{w - m}" stroke="{t["rule"]}" stroke-width="3"/>')

    w, m, small = (900, 58, 32) if mobile else (1600, 72, 28)
    # Total et activite par semaine
    text(m - 8, 214 if mobile else 236, 190 if mobile else 200, num(d["total"]), weight=800, spacing=-10)
    text(m, 272 if mobile else 300, 38 if mobile else 34, x["contributions"], "soft")
    bx, base, high = (m, 530, 180) if mobile else (760, 300, 200)
    if not mobile:
        text(bx, 84, small, x["week"], "soft")
    weeks, step = d["weeks"], (w - m - bx) / len(d["weeks"])
    top = max(n for _, n in weeks) or 1
    for i, (_, n) in enumerate(weeks):
        if n:
            h = max(4, high * n / top)
            out.append(f'<rect x="{bx + i * step:.1f}" y="{base - h:.1f}" width="{step * 0.68:.1f}" height="{h:.1f}" rx="3" fill="{t["accent"]}"/>')
    out.append(f'<path d="M{bx} {base + 3}H{w - m}" stroke="{t["ink"]}" stroke-width="4"/>')
    label = lambda day: f'{x["months"][int(day[5:7]) - 1]} {day[:4]}'
    text(bx, base + 44, small, label(weeks[0][0]), "soft")
    if mobile:
        text((bx + w - m) / 2, base + 44, small, x["week"].lower(), "soft", anchor="middle")
    text(w - m, base + 44, small, label(weeks[-1][0]), "soft", anchor="end")
    # Chiffres : les valeurs nulles facultatives sont deja ecartees
    y, cols = (640, 2) if mobile else (400, len(d["figures"]))
    rule(y)
    size = (w - 2 * m) / cols
    for i, (value, name) in enumerate(d["figures"]):
        px, py = m + (i % cols) * size, y + (i // cols) * 150
        text(px, py + 92, 72, num(value), weight=800, spacing=-3)
        text(px, py + 134, small if mobile else 26, name, "soft")
    # Langages
    y += ((len(d["figures"]) + cols - 1) // cols) * 150 + (40 if mobile else 30)
    rule(y)
    text(m, y + 62, 40, x["langs"], weight=700, spacing=-1)
    if mobile:
        for i, (name, v) in enumerate(d["langs"]):
            py = y + 128 + i * 74
            text(m, py, 34, name, weight=700)
            text(w - m, py, 34, pct(v), "soft", anchor="end")
            out.append(f'<rect x="{m}" y="{py + 16}" width="{w - 2 * m}" height="12" rx="6" fill="{t["rule"]}"/>'
                       f'<rect x="{m}" y="{py + 16}" width="{max(12, (w - 2 * m) * v / 100):.1f}" height="12" rx="6" fill="{t["accent"]}"/>')
        height = y + 128 + len(d["langs"]) * 74
    else:
        n, gap = len(d["langs"]) or 1, 36
        cw = (w - 2 * m - gap * (n - 1)) / n
        for i, (name, v) in enumerate(d["langs"]):
            px = m + i * (cw + gap)
            text(px, y + 132, 30, name, weight=700)
            text(px + cw, y + 132, 28, pct(v), "soft", anchor="end")
            out.append(f'<rect x="{px:.1f}" y="{y + 154}" width="{cw:.1f}" height="14" rx="7" fill="{t["rule"]}"/>'
                       f'<rect x="{px:.1f}" y="{y + 154}" width="{max(14, cw * v / 100):.1f}" height="14" rx="7" fill="{t["accent"]}"/>')
        height = y + 230
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{height}" viewBox="0 0 {w} {height}" role="img" aria-label="{html.escape(x["title"])}">'
            f'<style>@font-face{{font-family:P;src:url(data:font/woff2;base64,{font()}) format("woff2");font-weight:500 800}}'
            f'text{{font-family:P,Inter,"Segoe UI",Helvetica,Arial,sans-serif}}</style>'
            f'<rect width="{w}" height="{height}" rx="28" fill="{t["bg"]}"/>{"".join(out)}</svg>')


def main():
    u = fetch()
    cc = u["contributionsCollection"]
    cal = cc["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    cur, longest = streaks(days)
    repos = u["repositories"]["nodes"]
    stars = sum(r["stargazerCount"] for r in repos)
    agg = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            n = e["node"]
            agg[n["name"]] = agg.get(n["name"], 0) + e["size"]
    size = sum(agg.values()) or 1
    langs = [(n, 100 * s / size) for n, s in sorted(agg.items(), key=lambda v: -v[1])[:5]]
    weeks = [(w["contributionDays"][0]["date"], sum(d["contributionCount"] for d in w["contributionDays"])) for w in cal["weeks"]]
    os.makedirs(OUT, exist_ok=True)
    for lang, x in TEXTS.items():
        figures = [(cur, x["cur"]), (longest, x["longest"]), (cc["totalCommitContributions"], x["commits"])]
        figures += [(v, k) for v, k in ((cc["totalPullRequestContributions"], x["prs"]), (cc["totalIssueContributions"], x["issues"])) if v]
        figures += [(u["repositories"]["totalCount"], x["repos"]), (stars, x["stars"]), (u["followers"]["totalCount"], x["followers"])]
        data = dict(total=cal["totalContributions"], weeks=weeks, figures=figures, langs=langs)
        for name, t in THEMES.items():
            for suffix, mobile in (("", False), ("-mobile", True)):
                with open(os.path.join(OUT, f"chiffres-{lang}-{name}{suffix}.svg"), "w", encoding="utf-8") as f:
                    f.write(panel(t, x, data, mobile))
    with open(os.path.join(OUT, "stats.json"), "w", encoding="utf-8") as f:
        json.dump({"login": LOGIN, "date": dt.date.today().isoformat(), "contributions": cal["totalContributions"],
                   "streak": cur, "longest": longest, "repos": u["repositories"]["totalCount"],
                   "langs": [[n, round(v, 1)] for n, v in langs]}, f, ensure_ascii=False, indent=1)
    print("ok", cal["totalContributions"], cur, longest, [n for n, _ in langs])


if __name__ == "__main__":
    main()
