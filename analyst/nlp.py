"""Résumé local (sumy) et traduction gratuite (deep-translator) avec solutions de repli."""
from __future__ import annotations

import re
import sys

_CACHE: dict = {}


def _fallback_summary(text: str, n: int) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(sentences[:n]).strip()


def summarize(text: str, lang: str = "fr", n: int = 2) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) < 200:
        return text
    try:
        from sumy.nlp.tokenizers import Tokenizer
        from sumy.parsers.plaintext import PlaintextParser
        from sumy.summarizers.text_rank import TextRankSummarizer

        language = "french" if lang == "fr" else "english"
        parser = PlaintextParser.from_string(text, Tokenizer(language))
        sentences = TextRankSummarizer()(parser.document, n)
        result = " ".join(str(s) for s in sentences).strip()
        return result or _fallback_summary(text, n)
    except Exception as exc:  # noqa: BLE001
        print(f"[nlp] sumy indisponible ({type(exc).__name__}); repli sur les premières phrases", file=sys.stderr)
        return _fallback_summary(text, n)


def translate_to_fr(text: str) -> str:
    """Google (gratuit via deep-translator) -> MyMemory -> texte original."""
    text = (text or "").strip()
    if not text:
        return text
    if text in _CACHE:
        return _CACHE[text]
    result = text
    try:
        from deep_translator import GoogleTranslator
        result = GoogleTranslator(source="auto", target="fr").translate(text[:4500]) or text
    except Exception:  # noqa: BLE001
        try:
            from deep_translator import MyMemoryTranslator
            result = MyMemoryTranslator(source="en-GB", target="fr-FR").translate(text[:480]) or text
        except Exception as exc:  # noqa: BLE001
            print(f"[nlp] traduction impossible ({type(exc).__name__}); texte original conservé", file=sys.stderr)
    _CACHE[text] = result
    return result
