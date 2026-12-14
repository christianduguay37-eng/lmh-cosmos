# -*- coding: utf-8 -*-
"""
lmh_cosmos/normaliseur_qc.py — Frontière d'Entrée Sécurisée (Québécois)
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Sécurise la frontière entre l'entrée humaine brute (clavier rapide, phonétique,
joual) et le décodeur AST :
  - Sortie typée NormalizationResult(raw_text, normalized_text, diffs, ambiguity_score, status)
  - Zéro réécriture silencieuse sur collision de classe logique :
      * "ces" (démonstratif pluriel) vs "c'est" (prédicat)
      * "sa"  (possessif féminin)    vs "ça"    (pronom neutre)
      * "plus" après "j'ai / suis" sans "ne" (plus = davantage vs pu = négation)
  - Détecteur de registre découplé (R1 Joual, R2 Banc de bois, R3 Chirurgical, R4 Imagé)
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Tuple


class Registre(Enum):
    R1_JOUAL       = "R1_JOUAL_LOKI"
    R2_BANC_BOIS   = "R2_BANC_DE_BOIS"
    R3_CHIRURGICAL = "R3_CHIRURGICAL"
    R4_IMAGE       = "R4_IMAGE_ORION"


@dataclass(frozen=True)
class DiffEntry:
    original: str
    replacement: str
    position: int
    rule: str


@dataclass(frozen=True)
class AmbiguousToken:
    token: str
    position: int
    candidates: Tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class NormalizationResult:
    raw_text: str
    normalized_text: str
    diffs: Tuple[DiffEntry, ...]
    ambiguity_score: float              # ∈ [0.0, 1.0]
    status: str                         # "OK" | "AMBIGUOUS_INPUT"
    ambiguous_tokens: Tuple[AmbiguousToken, ...]
    detected_register: Registre


# Expressions multi-mots non ambiguës (frappe rapide / joual) — Passe 1
_SAFE_PHRASES: Tuple[Tuple[str, str], ...] = (
    ("va si", "vas-y"),
    ("dlair a", "a l'air de"),
    ("d'l'air à", "a l'air de"),
    ("cest ca", "c'est ça"),
    ("ces ca", "c'est ça"),
    ("etsce", "est-ce"),
    ("ets tu", "es-tu"),
    ("tu ets", "tu es"),
    ("qui ets", "qui est"),
    ("c'ets", "c'est"),
    ("cets", "c'est"),
    ("qu'ets", "qu'est"),
    ("on pourait tu", "on pourrait-tu"),
    ("sa aucun sens", "ça n'a aucun sens"),
    ("chu pas mal", "je suis pas mal"),
    ("chus pas mal", "je suis pas mal"),
    ("vien tu", "viens-tu"),
    ("viens tu", "viens-tu"),
    ("pense tu", "penses-tu"),
    ("penses tu", "penses-tu"),
    ("veux tu", "veux-tu"),
    ("peux tu", "peux-tu"),
    ("sais tu", "sais-tu"),
)

# Élisions clavier rapide univoques (appliquées en Passe 1 avant les garde-fous de collision)
_ELISION_WORDS: Dict[str, str] = {
    "jai": "j'ai",
    "quil": "qu'il",
    "quille": "qu'il",
    "quelle": "quelle",
    "jtavais": "j't'avais",
    "jte": "j'te",
    "denergie": "d'énergie",
    "d'energie": "d'énergie",
    "dlair": "d'l'air",
    "quon": "qu'on",
    "ya": "y'a",
}

# Fautes de frappe univoques (ne changent JAMAIS la classe logique)
_SAFE_WORDS: Dict[str, str] = {
    "chu": "je suis",
    "chus": "je suis",
    "elel": "elle",
    "comem": "comme",
    "esayer": "essayer",
    "raisoenmtn": "raisonnement",
    "detemriniste": "déterministe",
    "quetchose": "quelque chose",
    "quetcpart": "quelque part",
    "esprti": "esprit",
    "fatiguer": "fatigué",
    "bancher": "branché",
    "conecter": "connecté",
    "comunication": "communication",
    "comuniquer": "communiquer",
    "utilsier": "utiliser",
    "nunace": "nuance",
    "modelle": "modèle",
    "modell": "modèle",
    "prorpe": "propre",
    "dictonaire": "dictionnaire",
    "langague": "langage",
    "mathematque": "mathématique",
    "mathamtique": "mathématique",
    "qubeccois": "québécois",
}

# Contextes sûrs qui désambiguïsent "ces" -> "c'est" vs déterminant pluriel
_CES_TO_CEST_NEXT = frozenset({
    "pas", "vrai", "faux", "bon", "clair", "simple", "important", "un", "une",
    "le", "la", "mon", "ton", "son", "notre", "votre", "leur", "ça", "ca",
    "moi", "toi", "lui", "elle", "nous", "vous", "là", "la", "drette", "tigidou",
    "pour", "comme", "quand", "parce", "que", "qui", "sûr", "sur", "certain",
    "évident", "evident",
})

# Contextes sûrs qui désambiguïsent "sa" -> "ça" vs possessif féminin
_SA_TO_CA_NEXT = frozenset({
    "tiraille", "marche", "dépend", "depend", "semble", "vaut", "fait", "va",
    "peut", "doit", "change", "donne", "veut", "prend", "brûle", "brule",
    "pèse", "pese", "tourne", "bloque", "passe", "coule", "tient", "me", "te",
    "se", "ne", "n'a", "est", "a", "serait", "pourrait", "vaudrait",
    "dlair", "d'l'air",
})

_SUBJECT_PRONOUNS_3SG = frozenset({
    "il", "elle", "on", "qu'il", "qu'elle", "qu'on", "qui", "personne",
})
_SAIT_NEXT = frozenset({
    "pas", "pu", "plus", "que", "qu'il", "qu'elle", "qu'on", "rien", "tout",
    "bien", "ben", "jamais", "même", "meme", "si", "où", "ou", "pourquoi", "comment",
})

_POSSESSIVE_FEM_NOUNS = frozenset({
    "maison", "job", "mère", "mere", "soeur", "sœur", "vie", "tête", "tete",
    "voix", "main", "porte", "route", "place", "force", "peur", "colère",
    "colere", "fatigue", "confiance", "faim", "joie", "douleur", "promesse",
    "limite", "valeur", "pensée", "pensee", "façon", "facon", "langue",
    "machine", "batterie", "chambre", "table", "chaise", "famille", "santé",
    "sante", "preuve", "règle", "regle", "forme", "ligne",
})

_JOUAL_MARKERS = frozenset({
    "chienne", "pogné", "pogne", "pis", "ben", "pantoute", "tigidou",
    "niaisage", "drette", "astheure", "chu", "chus", "garroche", "frette",
})

_TECH_MARKERS = frozenset({
    "ast", "s5", "kd45", "ring-0", "bijection", "isomorphe", "topologique",
    "invariant", "axiome", "formule", "kripke", "entropie", "bayésien",
    "bayesien", "deg", "seuil", "tau", "wire", "t22",
})

_IMAGE_MARKERS = frozenset({
    "imagine", "métaphore", "metaphore", "image", "comme", "vulgarise",
    "explique simple", "analogie",
})


def detect_register(text: str) -> Registre:
    low = text.lower()
    words = set(re.findall(r"[a-zàâéèêëîïôùûüç0-9\-]+", low))
    if any(m in low for m in _IMAGE_MARKERS):
        return Registre.R4_IMAGE
    if len(words & _TECH_MARKERS) >= 2 or "⟦" in text or "∀" in text or "∃" in text:
        return Registre.R3_CHIRURGICAL
    if words & _JOUAL_MARKERS or re.search(r"-tu\b", low):
        return Registre.R1_JOUAL
    return Registre.R2_BANC_BOIS


def normalize_qc(raw_text: str) -> NormalizationResult:
    """
    Normalise une entrée québécoise brute avec trace complète et détection
    stricte des collisions grammaticales/logiques.
    """
    reg = detect_register(raw_text)
    text = re.sub(r"\s+", " ", raw_text.strip())
    diffs: List[DiffEntry] = []
    ambiguous: List[AmbiguousToken] = []

    # 1. Passe 1 : Expressions multi-mots & élisions clavier rapide univoques
    for src, dst in _SAFE_PHRASES:
        pattern = re.compile(rf"\b{re.escape(src)}\b", re.IGNORECASE)
        for m in pattern.finditer(text):
            diffs.append(DiffEntry(m.group(0), dst, m.start(), "safe_phrase"))
        text = pattern.sub(dst, text)

    raw_tokens = re.findall(r"[A-Za-zÀ-ÿ0-9'’-]+|[^\sA-Za-zÀ-ÿ0-9'’-]+", text)
    tokens: List[str] = []
    for i, tok in enumerate(raw_tokens):
        low = tok.lower()
        if low in _ELISION_WORDS and _ELISION_WORDS[low] != low:
            rep = _ELISION_WORDS[low]
            diffs.append(DiffEntry(tok, rep, i, "safe_elision"))
            tokens.append(rep)
        else:
            tokens.append(tok)

    # 2. Passe 2 : Analyse token par token avec contexte immédiat propre
    out_tokens: List[str] = []

    def _nth_word(idx: int, step: int, count: int = 1) -> str:
        found = 0
        j = idx + step
        while 0 <= j < len(tokens):
            if re.match(r"[A-Za-zÀ-ÿ0-9]", tokens[j]):
                found += 1
                if found == count:
                    return tokens[j].lower()
            j += step
        return ""

    for i, tok in enumerate(tokens):
        low = tok.lower()
        next_word = _nth_word(i, +1, 1)
        next2_word = _nth_word(i, +1, 2)
        next3_word = _nth_word(i, +1, 3)
        prev_word = _nth_word(i, -1, 1)

        # Garde-fou #1 : "ces" vs "c'est"
        if low == "ces":
            next_stem = re.sub(r"-(l[àa]|ci)$", "", next_word)
            # Motif démonstratif québécois même sans -s : "ces projet la marchent"
            is_dem_la_plur = (next2_word in ("la", "là", "ci") and next3_word.endswith("ent"))
            if next_word in _CES_TO_CEST_NEXT:
                diffs.append(DiffEntry(tok, "c'est", i, "disambig_ces_to_cest"))
                out_tokens.append("c'est")
            elif (next_stem.endswith(("s", "x")) and len(next_stem) > 2) or is_dem_la_plur:
                # Déterminant pluriel clair ("ces projets-là", "ces projet la marchent") -> garder intact
                out_tokens.append(tok)
            else:
                ambiguous.append(AmbiguousToken(
                    token=tok,
                    position=i,
                    candidates=("ces (déterminant pluriel)", "c'est (prédicat d'état)"),
                    reason=f"collision classe logique devant '{next_word or '<FIN>'}'",
                ))
                out_tokens.append(tok)
            continue

        # Garde-fou #2 : "cest" (homophonie critique "sait" vs "c'est" après pronom sujet !)
        if low == "cest":
            if prev_word in _SUBJECT_PRONOUNS_3SG and next_word in _SAIT_NEXT:
                diffs.append(DiffEntry(tok, "sait", i, "disambig_cest_to_sait"))
                out_tokens.append("sait")
            elif prev_word in _SUBJECT_PRONOUNS_3SG or prev_word in ("je", "tu"):
                ambiguous.append(AmbiguousToken(
                    token=tok,
                    position=i,
                    candidates=("sait/sais (verbe savoir)", "c'est (prédicat d'état)"),
                    reason=f"homophonie épistémique après pronom '{prev_word}'",
                ))
                out_tokens.append(tok)
            else:
                diffs.append(DiffEntry(tok, "c'est", i, "safe_cest_to_cest"))
                out_tokens.append("c'est")
            continue

        # Garde-fou #3 : "sa" vs "ça"
        if low == "sa":
            if next_word in _SA_TO_CA_NEXT:
                diffs.append(DiffEntry(tok, "ça", i, "disambig_sa_to_ca"))
                out_tokens.append("ça")
            elif next_word in _POSSESSIVE_FEM_NOUNS:
                # Possessif clair ("sa maison", "sa peur") -> garder intact
                out_tokens.append(tok)
            else:
                ambiguous.append(AmbiguousToken(
                    token=tok,
                    position=i,
                    candidates=("sa (possessif)", "ça (pronom neutre)"),
                    reason=f"collision classe logique devant '{next_word or '<FIN>'}'",
                ))
                out_tokens.append(tok)
            continue

        # Garde-fou #4 : "plus" ambigu entre polarité négative ("j'ai pu peur / d'énergie") et degré ("+P")
        if low == "plus" and prev_word in ("ai", "j'ai", "suis", "avais", "est", "a") and next_word not in ("de", "que", "grand", "petit", "fort", "haut", "bas"):
            ambiguous.append(AmbiguousToken(
                token=tok,
                position=i,
                candidates=("pu (négation : ¬P)", "plus (comparatif : +P)"),
                reason=f"collision de polarité logique entre '{prev_word}' et '{next_word or '<FIN>'}'",
            ))
            out_tokens.append(tok)
            continue

        # Remplacements sûrs univoques
        if low in _SAFE_WORDS:
            rep = _SAFE_WORDS[low]
            diffs.append(DiffEntry(tok, rep, i, "safe_word"))
            out_tokens.append(rep)
        else:
            out_tokens.append(tok)

    # Recomposition propre des espaces autour de la ponctuation
    rebuilt = ""
    for tok in out_tokens:
        if not rebuilt:
            rebuilt = tok
        elif tok in (",", ".", ";", ":", ")", "]", "?", "!"):
            if tok in ("?", "!", ";", ":"):
                rebuilt += " " + tok
            else:
                rebuilt += tok
        elif rebuilt.endswith(("(", "[")):
            rebuilt += tok
        else:
            rebuilt += " " + tok

    word_count = max(1, sum(1 for t in tokens if re.match(r"[A-Za-zÀ-ÿ0-9]", t)))
    amb_score = min(1.0, round(len(ambiguous) / max(1, min(word_count, 4)), 4))
    status = "AMBIGUOUS_INPUT" if ambiguous else "OK"

    return NormalizationResult(
        raw_text=raw_text,
        normalized_text=rebuilt,
        diffs=tuple(diffs),
        ambiguity_score=amb_score,
        status=status,
        ambiguous_tokens=tuple(ambiguous),
        detected_register=reg,
    )
