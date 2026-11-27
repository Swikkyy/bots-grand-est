"""Explications boursières pour grand débutant + concept du jour."""
from __future__ import annotations

from datetime import date


def fmt_num(x, nd: int = 2) -> str:
    if x is None:
        return "n/d"
    return format(x, f",.{nd}f").replace(",", "§").replace(".", ",").replace("§", " ")


def fmt_pct(x) -> str:
    return "n/d" if x is None else f"{x:+.2f} %".replace(".", ",")


CONCEPTS = [
    ("Le PEA", "Le PEA (Plan d'Épargne en Actions) est une « enveloppe fiscale » : après 5 ans, tes gains sont exonérés d'impôt sur le revenu (il reste les prélèvements sociaux). On y met surtout des actions et ETF européens."),
    ("L'ETF (tracker)", "Un ETF est un panier d'actions qui copie un indice. Un seul achat te donne accès à des centaines d'entreprises, avec des frais très bas. C'est l'outil préféré des débutants."),
    ("Un indice boursier", "Le CAC 40 ou le S&P 500 sont des thermomètres : ils mesurent la santé d'un groupe d'entreprises. On ne les achète pas directement, mais un ETF peut les copier."),
    ("L'ETF MSCI World", "Il regroupe plus d'un millier de grandes entreprises de pays développés (les États-Unis pèsent très lourd). Beaucoup de débutants l'utilisent comme « socle » de leur PEA ou de leur compte-titres."),
    ("La diversification", "Ne pas mettre tous ses œufs dans le même panier : en répartissant sur plusieurs entreprises, secteurs et pays, la chute d'une seule ligne fait moins mal."),
    ("Les intérêts composés", "Les gains génèrent à leur tour des gains. Sur 20-30 ans, ce « boule de neige » pèse bien plus que l'effort initial : le temps est ton meilleur allié."),
    ("La volatilité", "C'est l'amplitude des variations d'un prix. Une action très volatile peut monter ou baisser fortement en peu de temps : plus de risque, mais pas forcément plus de gain."),
    ("L'investissement programmé (DCA)", "Investir un même montant chaque mois, quel que soit le cours. Tu achètes plus de parts quand c'est bas, moins quand c'est haut, et tu évites de « deviner le bon moment »."),
    ("Les frais (TER)", "Les frais annuels d'un ETF ou d'un fonds. 1 % par an semble peu, mais sur 30 ans cela ronge une part importante du capital. Privilégie les frais faibles."),
    ("La capitalisation boursière", "C'est la valeur totale d'une entreprise en bourse : prix de l'action × nombre d'actions. Elle sert à comparer la taille des sociétés."),
    ("Le PER", "Le Price-Earning Ratio compare le prix de l'action aux bénéfices par action. Un PER de 20 = tu paies 20 ans de bénéfices actuels. Élevé = marché optimiste (ou action chère)."),
    ("Le dividende", "Une part des bénéfices versée aux actionnaires, généralement une ou deux fois par an. Toutes les entreprises n'en versent pas."),
    ("Ordre au marché vs à cours limité", "Au marché : exécuté tout de suite au prix du moment. À cours limité : tu fixes le prix maximum d'achat (ou minimum de vente). Le limité évite les mauvaises surprises."),
    ("L'ordre stop", "Un ordre qui se déclenche si le prix touche un seuil que tu fixes, pour limiter une perte. Attention : en cas de chute brutale, l'exécution peut se faire plus bas que prévu."),
    ("Marché haussier / baissier", "On parle de « bull market » quand les prix montent durablement, de « bear market » quand ils chutent d'environ 20 % ou plus depuis le sommet."),
    ("Correction vs krach", "Une correction est une baisse d'environ 10 % : fréquente et normale. Un krach est une chute violente et rapide. Les deux font partie de la vie de la bourse."),
    ("L'inflation", "La hausse générale des prix : ton argent « dormant » perd du pouvoir d'achat. Investir sert aussi à essayer de garder une longueur d'avance sur elle."),
    ("Les taux de la BCE", "Quand la banque centrale monte ses taux, emprunter coûte plus cher et la bourse a tendance à moins aimer ; quand elle les baisse, c'est souvent plutôt favorable."),
    ("La moyenne mobile (MM)", "La moyenne des prix sur N jours, qui lisse le « bruit ». La MM50 donne la tendance de quelques semaines, la MM200 la tendance de fond."),
    ("Le RSI", "Un indicateur de 0 à 100 qui mesure l'élan récent. Au-dessus de 70 : le titre a beaucoup monté (surchauffe possible). Sous 30 : il a beaucoup baissé (rebond possible). Ce n'est jamais un ordre d'achat ou de vente."),
    ("Support et résistance", "Un support est un niveau de prix où la baisse s'est souvent arrêtée ; une résistance, un niveau où la hausse a souvent buté. Ce sont des repères, pas des certitudes."),
    ("La liquidité", "La facilité à acheter ou vendre vite sans bouger le prix. Les grandes valeurs (LVMH, TotalEnergies) sont très liquides ; certaines petites sociétés beaucoup moins."),
    ("Les obligations", "Tu prêtes de l'argent à un État ou une entreprise, qui te verse des intérêts puis te rembourse. En général moins risqué que les actions, mais avec moins de potentiel de gain."),
    ("Action vs ETF", "Une action = une seule entreprise (plus risqué, plus de recherche). Un ETF = des centaines d'entreprises d'un coup (risque réparti). Pour débuter, l'ETF est plus simple."),
    ("PEA vs compte-titres (CTO)", "Le PEA est avantageux fiscalement mais limité (actions/ETF éligibles, retraits qui peuvent clôturer le plan avant 5 ans). Le CTO est libre mais sans avantage fiscal particulier."),
    ("L'effet de levier", "Investir avec de l'argent emprunté ou des produits qui amplifient les mouvements : les gains comme les pertes sont multipliés. Dangereux pour un débutant."),
    ("Le rééquilibrage", "Revenir périodiquement à ta répartition cible (par ex. 80 % actions / 20 % obligations) en vendant ce qui a trop monté et en renforçant le reste."),
    ("Le benchmark", "L'indice de référence auquel on compare une performance. Si ton placement fait moins bien que le MSCI World, demande-toi pourquoi payer plus cher pour moins."),
    ("Le spread", "L'écart entre le prix d'achat et le prix de vente affichés. Plus il est faible, plus le titre est « liquide » et moins tu paies de coût caché."),
    ("ETF capitalisant vs distribuant", "Un ETF capitalisant réinvestit automatiquement les dividendes ; un distribuant te les verse. Le capitalisant est souvent plus simple pour faire grossir un capital."),
    ("L'horizon de placement", "La bourse se place sur le long terme (5 ans et plus). L'argent dont tu auras besoin dans un an n'a rien à faire en actions."),
    ("Les biais émotionnels", "La peur de rater une hausse (FOMO) et la panique pendant une baisse font acheter haut et vendre bas. Un plan simple et régulier protège de ses propres émotions."),
]


def concept_of_the_day(today: date | None = None) -> dict:
    today = today or date.today()
    title, text = CONCEPTS[today.toordinal() % len(CONCEPTS)]
    return {"title": title, "text": text}


def explain_asset(a: dict) -> dict:
    lines = []
    v = a.get("var_1d")
    if v is not None:
        amp = ("quasi stable" if abs(v) < 0.3 else "mouvement modéré" if abs(v) < 1
               else "mouvement marqué" if abs(v) < 3 else "forte secousse")
        sens = "en hausse" if v > 0 else "en baisse" if v < 0 else "stable"
        lines.append(f"📅 Sur la séance : {fmt_pct(v)} ({sens}, {amp}).")

    price, ma50, ma200 = a.get("last"), a.get("ma50"), a.get("ma200")
    if price and ma50 and ma200:
        if price > ma50 > ma200:
            t = "Tendance haussière : le prix est au-dessus de sa moyenne à 50 jours ET à 200 jours (MM50 > MM200). Les acheteurs dominent depuis des mois."
        elif price < ma50 < ma200:
            t = "Tendance baissière : le prix est sous ses moyennes à 50 et 200 jours. Les vendeurs dominent ; la prudence s'impose."
        elif price >= ma200 and price < ma50:
            t = "Repli à court terme : le prix est repassé sous sa MM50 mais reste au-dessus de sa MM200 (tendance de fond encore positive)."
        elif price < ma200 and price >= ma50:
            t = "Rebond fragile : le prix remonte au-dessus de sa MM50 mais reste sous sa MM200 (tendance de fond pas encore redressée)."
        else:
            t = "Tendance mitigée : les moyennes mobiles ne dessinent pas de direction claire."
        lines.append(f"📈 {t}")

    r = a.get("rsi14")
    if r is not None:
        if r >= 70:
            s = f"RSI {r:.0f} : zone de surchauffe — le titre a beaucoup monté vite, une pause est possible (pas un signal de vente automatique)."
        elif r <= 30:
            s = f"RSI {r:.0f} : zone de survente — le titre a beaucoup baissé vite, un rebond est possible (pas un signal d'achat automatique)."
        elif 45 <= r <= 55:
            s = f"RSI {r:.0f} : élan neutre, ni euphorie ni panique."
        else:
            s = f"RSI {r:.0f} : zone normale, pas d'excès particulier."
        lines.append(f"🌡️ {s}")
    return {"lines": lines}


def market_weather(assets: list) -> dict:
    indices = [a for a in assets if a.get("asset_type") in ("indice", "etf")] or assets
    points, count = 0, 0
    for a in indices:
        if a.get("last") is None:
            continue
        count += 3
        points += (a.get("var_1d") or 0) > 0
        points += bool(a.get("ma50") and a["last"] > a["ma50"])
        points += bool(a.get("ma200") and a["last"] > a["ma200"])
    if not count:
        return {"emoji": "❔", "label": "Indéterminée", "text": "Données insuffisantes aujourd'hui."}
    ratio = points / count
    if ratio >= 0.67:
        return {"emoji": "☀️", "label": "Plutôt ensoleillée", "text": "La majorité des signaux des grands indices est positive."}
    if ratio >= 0.34:
        return {"emoji": "⛅", "label": "Nuageuse", "text": "Signaux partagés : ni franche hausse ni franche baisse."}
    return {"emoji": "🌧️", "label": "Pluvieuse", "text": "La majorité des signaux des grands indices est négative : garde la tête froide, c'est un cycle normal."}
