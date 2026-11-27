"""NIVEAU 3 — Manager & Gardien : seul bot qui parle sur Discord.

  • Briefing exécutif -> DISCORD_WEBHOOK_MAIN
  • Contrôle santé    -> DISCORD_WEBHOOK_LOGS (repli sur MAIN si absent)
Usage : python -m manager.orchestrator [--dry-run]
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import datetime

from config import settings as S
from manager.discord_client import chunk_embeds, post_embeds

GREEN, BLUE, GOLD, PURPLE, RED, ORANGE = 0x2ECC71, 0x3498DB, 0xF1C40F, 0x9B59B6, 0xE74C3C, 0xE67E22
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
SOURCE_ICON = {"boamp": "🏛️", "bodacc": "⚖️", "enchere": "🔨", "news": "📰"}


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def cut(text, n):
    text = str(text or "")
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def fr_date(dt: datetime) -> str:
    return f"{JOURS[dt.weekday()]} {dt.day} {MOIS[dt.month - 1]} {dt.year}"


def fit_lines(lines: list, limit: int = 3900) -> str:
    out, used = [], 0
    for i, line in enumerate(lines):
        if used + len(line) + 1 > limit:
            out.append(f"… (+{len(lines) - i} autres)")
            break
        out.append(line)
        used += len(line) + 1
    return "\n".join(out)


def run_url() -> str | None:
    repo, run = os.getenv("GITHUB_REPOSITORY"), os.getenv("GITHUB_RUN_ID")
    return f"{os.getenv('GITHUB_SERVER_URL', 'https://github.com')}/{repo}/actions/runs/{run}" if repo and run else None


# ------------------------------------------------------------------ BRIEFING
def build_header(brief, now):
    biz = brief["business"]
    n_opp = len(biz["opportunities"]) + len(biz["encheres"])
    n_tech = sum(len(v) for v in brief["tech"].values())
    return {"title": f"☀️ Briefing du {fr_date(now)}", "color": PURPLE,
            "description": (f"🏢 **{n_opp}** nouvelle(s) opportunité(s) PC / enchères\n"
                            f"🛰️ **{n_tech}** info(s) Tech & Cyber\n"
                            f"📊 Bourse : {brief['bourse']['weather']['emoji'] + ' ' + brief['bourse']['weather']['label'] if brief.get('bourse') else 'indisponible'}")}


def opp_line(o):
    where = o.get("region") or "Grand Est"
    return f"`{o['score']}/10` {SOURCE_ICON.get(o['kind'], '•')} [{cut(o['title'], 90)}]({o['url']}) — {cut(o.get('organisme'), 40)} · {where}"


def build_business(brief):
    biz = brief["business"]
    pool = sorted(biz["opportunities"] + biz["encheres"], key=lambda o: o["score"], reverse=True)
    embeds = []
    if not pool:
        return [{"title": "1️⃣ Priorités Business PC — Grand Est", "color": GREEN,
                 "description": "Aucune nouvelle opportunité détectée depuis le dernier briefing."}]
    for o in pool[:3]:
        p = o["pitch"]
        body = cut(p["body"], 1700).replace("```", "'''")
        desc = (f"{SOURCE_ICON.get(o['kind'], '•')} **{o['source']}** · {o.get('region') or 'Grand Est'}"
                f"{' · échéance ' + str(o['deadline'])[:10] if o.get('deadline') else ''}\n"
                f"🔗 {o['url']}\n👤 **Contact :** {cut(p['contact_hint'], 150)}\n"
                f"💡 {cut(p['notes'], 300)}\n\n**✉️ Brouillon prêt à envoyer**\n"
                f"**Objet :** {p['subject']}\n```\n{body}\n```")
        embeds.append({"title": cut(f"🎯 {o['score']}/10 — {o['title']}", 250), "url": o["url"] or None,
                       "description": cut(desc, 4000), "color": GREEN,
                       "footer": {"text": "Score : " + cut(" ; ".join(o["score_reasons"]), 180)}})
    rest = pool[3:12]
    if rest:
        embeds.append({"title": "📋 Autres opportunités à surveiller", "color": GREEN,
                       "description": fit_lines([opp_line(o) for o in rest]),
                       "footer": {"text": "Brouillons complets : data/processed_brief.json"}})
    return embeds


def build_composants(brief):
    items = brief.get("composants") or []
    if not items:
        return []
    from analyst.pedagogy import fmt_num
    lines = []
    for c in items[:8]:
        bits = []
        if c.get("price_eur") is not None:
            bits.append(f"**{fmt_num(c['price_eur'], 2)} €**" + (f" (-{c['discount_pct']:.0f} %)" if c.get("discount_pct") else ""))
        if c.get("quantity"):
            bits.append(f"lot de {c['quantity']}")
        if c.get("price_per_gb"):
            bits.append(f"{fmt_num(c['price_per_gb'], 3)} €/Go")
        if c.get("fleet_models"):
            bits.append("flotte pro : " + ", ".join(c["fleet_models"][:3]))
        lines.append(f"`{c['score']}/10` **{c['component']}** · {c['condition']} · [{cut(c['title'], 85)}]({c['url']})\n  " +
                     (" · ".join(bits) if bits else cut(c["source"], 40)))
    return [{"title": "🔧 Composants & pièces — occasion / reconditionné", "color": 0x1ABC9C,
             "description": fit_lines(lines), "footer": {"text": "Détails et raisons du score : data/processed_brief.json"}}]


def build_tech(brief):
    labels = {"cyber": ("🔐 Radar Cyber", RED), "hardware": ("💻 Hardware & OS", BLUE), "ia": ("🤖 IA & Innovation", BLUE)}
    embeds = []
    for topic, (title, color) in labels.items():
        entries = brief["tech"].get(topic) or []
        if not entries:
            continue
        lines = []
        for e in entries[:6]:
            flag = "🔴 " if e.get("alert") else ""
            lines.append(f"• {flag}**[{cut(e['title_fr'], 110)}]({e['url']})**\n  {cut(e['summary_fr'], 260)} _({e['source']})_")
        embeds.append({"title": f"2️⃣ {title}", "description": fit_lines(lines), "color": color})
    if not embeds:
        embeds.append({"title": "2️⃣ Radar Tech/Cyber", "color": BLUE, "description": "Rien de nouveau depuis le dernier briefing."})
    return embeds


def build_bourse(brief):
    b = brief.get("bourse")
    if not b:
        return [{"title": "3️⃣ Météo Bourse", "color": GOLD, "description": "Données de marché indisponibles aujourd'hui."}]
    w = b["weather"]
    fields = []
    for a in b["assets"]:
        from analyst.pedagogy import fmt_num, fmt_pct
        name = cut(f"{a['name']} — {fmt_num(a.get('last'))} ({fmt_pct(a.get('var_1d'))})", 250)
        fields.append({"name": name, "value": cut("\n".join(a.get("explanations", [])) or "n/d", 1000), "inline": False})
    lesson = b["lesson"]
    return [
        {"title": f"3️⃣ {w['emoji']} Météo Bourse : {w['label']}", "description": w["text"], "color": GOLD,
         "fields": fields[:6], "footer": {"text": "Information pédagogique, pas un conseil en investissement."}},
        {"title": f"🎓 Leçon du jour : {lesson['title']}", "description": lesson["text"], "color": GOLD},
    ]


def build_brief_embeds(brief, now, manager_errors):
    embeds = [build_header(brief, now)]
    for name, fn in (("business", build_business), ("composants", build_composants), ("tech", build_tech), ("bourse", build_bourse)):
        try:
            embeds += fn(brief)
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            manager_errors.append(f"Section « {name} » non affichée: {type(exc).__name__}: {exc}")
    return embeds


# ------------------------------------------------------------------ GARDIEN
ICON = {"ok": "✅", "partial": "⚠️", "error": "❌", "crashed": "❌", "timeout": "⏱️", "invalid_output": "❌"}


def build_guardian(report, analyst_status, brief, manager_errors, now):
    embeds, problems = [], 0
    link = run_url()
    if report is None:
        embeds.append({"title": "❌ Rapport d'exécution des ouvriers introuvable", "color": RED,
                       "description": "`run_workers.py` n'a pas produit `data/status/run_report.json`."})
        problems += 1
    else:
        for r in report["results"]:
            if r["status"] == "ok":
                continue
            problems += 1
            err = "\n".join(f"- {cut(e, 200)}" for e in r["errors"][:5]) or "n/d"
            fields = [{"name": "Statut", "value": f"`{r['status']}` (code {r['returncode']})", "inline": True},
                      {"name": "Durée", "value": f"{r.get('duration_s', '?')} s", "inline": True},
                      {"name": "Items", "value": str(r["n_items"]), "inline": True},
                      {"name": "Erreurs", "value": cut(err, 1000), "inline": False}]
            if r.get("stderr_tail") and r["status"] != "partial":
                fields.append({"name": "Fin du log (stderr)", "value": "```\n" + cut(r["stderr_tail"].replace("```", "'''"), 900) + "\n```", "inline": False})
            embeds.append({"title": f"{ICON.get(r['status'], '❌')} Ouvrier en défaut : {r['script']}",
                           "color": RED if r["status"] != "partial" else ORANGE, "fields": fields})
    if analyst_status is None or analyst_status.get("status") != "ok":
        problems += 1
        embeds.append({"title": "❌ Analyste en défaut : analyst/analyzer.py", "color": RED,
                       "description": cut((analyst_status or {}).get("error") or "Aucun statut produit.", 1500)})
    for msg in manager_errors:
        problems += 1
        embeds.append({"title": "⚠️ Manager : erreur partielle", "color": ORANGE, "description": cut(msg, 1500)})

    lines = []
    if report:
        for r in report["results"]:
            warn = " — ⚠️ 0 résultat" if r["status"] == "ok" and r["n_items"] == 0 else ""
            lines.append(f"{ICON.get(r['status'], '❌')} `{r['script']}` — {r['n_items']} item(s), {r.get('duration_s', '?')} s{warn}")
    lines.append(f"{'✅' if analyst_status and analyst_status.get('status') == 'ok' else '❌'} `analyst/analyzer.py`")
    ok = problems == 0
    summary = {"title": f"{'✅ Santé OK' if ok else '🚨 Anomalies détectées'} — {fr_date(now)}",
               "description": "\n".join(lines) + (f"\n\n[Voir l'exécution GitHub Actions]({link})" if link else ""),
               "color": GREEN if ok else RED}
    return [summary] + embeds, problems


# ------------------------------------------------------------------ MAIN
def main() -> int:
    dry = "--dry-run" in sys.argv
    now = datetime.now(S.TZ)
    main_hook = os.getenv("DISCORD_WEBHOOK_MAIN")
    logs_hook = os.getenv("DISCORD_WEBHOOK_LOGS") or main_hook
    brief = load_json(S.BRIEF_FILE)
    report = load_json(S.RUN_REPORT_FILE)
    analyst_status = load_json(S.ANALYST_STATUS_FILE)
    manager_errors, exit_code = [], 0

    # 1) Briefing exécutif (indépendant du Gardien)
    try:
        if brief is None:
            manager_errors.append("processed_brief.json absent : briefing non envoyé.")
            brief_embeds = []
        else:
            brief_embeds = build_brief_embeds(brief, now, manager_errors)
        if brief_embeds:
            if dry or not main_hook:
                print(json.dumps(chunk_embeds(brief_embeds), ensure_ascii=False, indent=2))
                if not dry:
                    manager_errors.append("DISCORD_WEBHOOK_MAIN non défini : briefing affiché dans les logs uniquement.")
            else:
                n = post_embeds(main_hook, brief_embeds)
                print(f"[manager] briefing envoyé ({n} message(s))")
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        manager_errors.append(f"Envoi du briefing impossible: {type(exc).__name__}: {str(exc)[:200]}")
        exit_code = 1

    # 2) Gardien
    try:
        embeds, problems = build_guardian(report, analyst_status, brief, manager_errors, now)
        content = "🚨 Alerte pipeline" if problems else None
        if dry or not logs_hook:
            print(json.dumps(chunk_embeds(embeds), ensure_ascii=False, indent=2))
        else:
            post_embeds(logs_hook, embeds, content=content, username="Gardien")
            print(f"[manager] contrôle santé envoyé ({problems} anomalie(s))")
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
