"""Brouillons d'emails / d'approche commerciale prêts à envoyer."""
from __future__ import annotations

from config import settings as S


def _signature() -> str:
    return (f"Cordialement,\n{S.SENDER_NAME}\n{S.BUSINESS_NAME}\n"
            f"{S.SENDER_PHONE} · {S.SENDER_EMAIL}")


def _intro_company() -> str:
    return (f"{S.BUSINESS_NAME} est une entreprise de reconditionnement informatique "
            "(PC portables et fixes) implantée dans le Grand Est.")


def build_pitch(item: dict) -> dict:
    d = item.get("data", {})
    kind = d.get("kind", "news")
    org = d.get("organisme") or item.get("source") or "votre organisation"
    title = item.get("title", "")

    if kind == "boamp":
        ref = f" (réf. {d['reference']})" if d.get("reference") else ""
        subject = f"Reprise et valorisation de votre parc informatique – {org}"
        body = (
            "Madame, Monsieur,\n\n"
            f"Je me permets de vous contacter au sujet de votre avis publié au BOAMP{ref} : « {title[:160]} ».\n\n"
            f"{_intro_company()} Nous pouvons accompagner {org} sur deux volets :\n"
            "• la reprise de vos équipements en fin de vie : enlèvement, effacement sécurisé des données, "
            "puis remise en circulation ou orientation vers une filière DEEE ;\n"
            "• la fourniture de PC portables et fixes reconditionnés, garantis, à coût maîtrisé et à faible empreinte carbone.\n\n"
            "Seriez-vous disponible pour un échange de 15 minutes cette semaine ? "
            "Je peux vous transmettre une offre chiffrée sous 48 h.\n\n" + _signature())
        notes = ("Si la date limite est dépassée, contactez plutôt le titulaire du marché pour proposer la reprise "
                 "des anciens postes en sous-traitance.")
        contact = f"Service achats / DSI de {org} (coordonnées dans l'avis BOAMP)"
    elif kind == "bodacc":
        proc = d.get("procedure", "procédure collective")
        subject = f"Proposition de rachat de matériel informatique – {org}"
        body = (
            "Madame, Monsieur,\n\n"
            f"Je fais suite à l'annonce BODACC concernant {org} ({d.get('ville', '')}, {proc.lower()}).\n\n"
            f"{_intro_company()} Je souhaite me porter acquéreur de tout ou partie du matériel informatique "
            "figurant à l'actif (PC portables et fixes, écrans, serveurs, périphériques).\n\n"
            "Je peux : examiner rapidement l'inventaire, remettre une offre ferme, procéder à l'enlèvement "
            "à mes frais et assurer l'effacement sécurisé des données.\n\n"
            "Pourriez-vous m'indiquer les modalités (offre, visite de l'inventaire, délais) et le "
            "mandataire ou commissaire-priseur en charge ?\n\n" + _signature())
        notes = ("Identifiez le mandataire/liquidateur dans l'avis BODACC (ou via le greffe du tribunal de commerce). "
                 "Les actifs sont souvent vendus par commissaire-priseur : demandez la date de la vente.")
        contact = "Mandataire / liquidateur judiciaire indiqué dans l'avis, ou greffe du tribunal de commerce"
    elif kind == "enchere":
        subject = f"Demande d'informations – lot informatique « {title[:90]} »"
        body = (
            "Madame, Monsieur,\n\n"
            f"Je suis intéressé par le lot suivant : « {title[:160]} ».\n\n"
            "Pourriez-vous me préciser : la quantité et les modèles exacts, l'état de fonctionnement, "
            "la présence de disques durs/alimentations, les dates et lieux de visite, les frais acheteur, "
            "ainsi que les modalités et délais d'enlèvement ?\n\n"
            f"{_intro_company()} Je peux me déplacer rapidement.\n\n" + _signature())
        notes = ("Plafond d'enchère indicatif : prix de revente reconditionné estimé × ~50 %, "
                 "moins les frais acheteur (souvent 15-25 %) et le coût de remise en état. Vérifiez l'état avant d'enchérir.")
        contact = f"Commissaire-priseur / plateforme {d.get('plateforme', '')} (voir la fiche du lot)"
    else:
        subject = f"Reprise de votre matériel informatique – {org}"
        body = (
            "Madame, Monsieur,\n\n"
            f"J'ai relevé l'information suivante vous concernant : « {title[:160]} ».\n\n"
            f"{_intro_company()} Si vous renouvelez ou réduisez votre parc, nous proposons la reprise de vos "
            "anciens PC (enlèvement, effacement sécurisé des données) et la fourniture d'équipements "
            "reconditionnés garantis.\n\n"
            "Puis-je vous appeler 10 minutes pour en discuter ?\n\n" + _signature())
        notes = "Lead issu de la presse : vérifiez l'article avant l'envoi et personnalisez le premier paragraphe."
        contact = f"Direction / DSI de {org}"
    return {"subject": subject, "body": body, "contact_hint": contact, "notes": notes}
