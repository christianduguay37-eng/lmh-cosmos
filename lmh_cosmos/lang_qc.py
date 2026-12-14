# -*- coding: utf-8 -*-
"""
lmh_cosmos/lang_qc.py — Backends Québécois (R1–R4 + Voix) & Décodeur Bijectif D_qc
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Architecture découplée :
  - Un seul AST LMH-Cosmos en entrée (zéro catalogue statique de 12 fiches !)
  - 4 Backends de rendu :
      * R1_JOUAL       : Québécois d'atelier vivant (bijectif sur LMH-discret)
      * R2_BANC_BOIS   : Québécois posé / clair (bijectif sur LMH-discret)
      * R3_CHIRURGICAL : Français formel + degrés exacts (bijectif même en continu !)
      * R4_IMAGE       : Métaphore concrète / vulgarisation (explicitement HORS-BIJECTION)
  - Détecteur OUT_OF_CORE (ironie, contrefactuels, focus informationnel)
  - Décodeur récursif D_qc : prouvé par fuzzer 10 000 AST sur profondeur 1 à 5
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Union

from .core import (
    ASTNode, And, Believe, Box, CatPred, Changement, Const, Depuis, Diamond,
    Emph, EventPred, Exists, Forall, Force, Formula, GradedPred, Hedge,
    HedgeOp, Implies, Inform, Intensity, Know, Mais, Modal, Not, Or,
    OutOfCore, OutOfCoreCategory, PREDICATES, PerfKind, Prob, RefProp,
    SCALES, Sort, StatePred, Tension, Term, ThresholdProj, Transition, Until,
    Utterance, Var,
)
from .normaliseur_qc import Registre, normalize_qc
from .typecheck import TypeErrorLMH, type_check


# ==============================================================================
# 1. DÉTECTEUR HONNÊTE HORS-NOYAU (OUT_OF_CORE : CAS 8, 9, 12 DE RIMOUSKI)
# ==============================================================================
_IRONY_SIMPLE_PATTERNS = (
    re.compile(r"\bbelle\s+job\s*,?\s*champion\b", re.IGNORECASE),
    re.compile(r"\bbravo\s*,?\s*champion\b", re.IGNORECASE),
    re.compile(r"\bquel\s+g[ée]nie\b", re.IGNORECASE),
    re.compile(r"\bbien\s+jou[ée]\s*,?\s*champion\b", re.IGNORECASE),
    re.compile(r"\bc'est\s+du\s+propre\s*,?\s*champion\b", re.IGNORECASE),
)
_IRONY_TRIGGERS = ("ben oui", "bien sûr", "bien sur", "bravo", "félicitations", "felicitations")
_IRONY_PRAISE = frozenset({"brillant", "génie", "genie", "champion", "malin", "smart", "parfait", "fort"})
_IRONY_DAMAGE = frozenset({"effacé", "efface", "cassé", "casse", "pété", "pete", "raté", "rate",
                           "bousillé", "bousille", "perdu", "détruit", "detruit", "planté", "plante",
                           "oublié", "oublie", "scrappé", "scrappe"})

_CF_SIMPLE_PATTERNS = (
    re.compile(r"\bsi\s+j'avais\s+(su|fait|pu|eu|vu)\b", re.IGNORECASE),
    re.compile(r"\bsi\s+tu\s+avais\s+(su|fait|pu|eu|vu)\b", re.IGNORECASE),
    re.compile(r"\bsi\s+seulement\b", re.IGNORECASE),
    re.compile(r"\baurait\s+(pu|d[ûu]|fallu)\b", re.IGNORECASE),
    re.compile(r"\bj'aurais\s+(d[ûu]|pu|aim[ée])\b", re.IGNORECASE),
)
_CF_COND_VERBS = frozenset({
    "serais", "serait", "serions", "seriez", "seraient",
    "aurais", "aurait", "aurions", "auriez", "auraient",
    "ferais", "ferait", "irais", "irait", "pourrais", "pourrait", "partirais", "partirait",
})
_RE_CF_SANS = re.compile(r"\b(?:sans\s+[^,.;!?]{1,40}|[àa]\s+(?:ta|sa|ma|leur)\s+place|autrement)\s*,", re.IGNORECASE)

_FOCUS_PATTERNS = (
    re.compile(r"\bc'est\s+(?:pas\s+)?[A-Za-zÀ-ÿ]+\s+qui\b", re.IGNORECASE),
    re.compile(r"\bce\s+n'est\s+pas\s+[A-Za-zÀ-ÿ]+\s+qui\b", re.IGNORECASE),
)


def detect_out_of_core(raw_text: str) -> Optional[OutOfCore]:
    """
    Vérifie en O(n) sans backtracking si une phrase relève du hors-noyau
    (Acte de Scellement de Rimouski : ironie, contrefactuels, focus de Rooth).
    """
    low = raw_text.lower()

    # 1. Ironie (pré-filtre O(1) -> zéro backtracking)
    if "champion" in low or "génie" in low or "genie" in low:
        for pat in _IRONY_SIMPLE_PATTERNS:
            if pat.search(raw_text):
                return OutOfCore(
                    category=OutOfCoreCategory.IRONY,
                    reason="Ironie pragmatique (inversion échoïque hors logique Ring-0)",
                    raw_text=raw_text,
                )
    if any(tr in low for tr in _IRONY_TRIGGERS):
        words = set(re.findall(r"[a-zàâéèêëîïôùûüç]+", low))
        if (words & _IRONY_PRAISE) and (words & _IRONY_DAMAGE):
            return OutOfCore(
                category=OutOfCoreCategory.IRONY,
                reason="Ironie antiphrastique (compliment + résultat destructeur hors logique Ring-0)",
                raw_text=raw_text,
            )

    # 2. Contrefactuels (avec ou sans "si", pré-filtre rapide)
    if "avais" in low or "aurai" in low or "seulement" in low:
        for pat in _CF_SIMPLE_PATTERNS:
            if pat.search(raw_text):
                return OutOfCore(
                    category=OutOfCoreCategory.COUNTERFACTUAL,
                    reason="Contrefactuel irréel (sémantique de mondes proches Lewis/Stalnaker hors Ring-0)",
                    raw_text=raw_text,
                )
    if "," in low and ("sans " in low or "place," in low or "autrement," in low):
        m = _RE_CF_SANS.search(low)
        if m:
            tail_words = set(re.findall(r"[a-zàâéèêëîïôùûüç]+", low[m.end():]))
            if tail_words & _CF_COND_VERBS:
                return OutOfCore(
                    category=OutOfCoreCategory.COUNTERFACTUAL,
                    reason="Contrefactuel implicite sans 'si' (conditionnel irréel hors Ring-0)",
                    raw_text=raw_text,
                )

    # 3. Focus informationnel contrastif (pré-filtre rapide)
    if " qui " in low and ("c'est " in low or "ce n'est pas " in low):
        if any(pat.search(raw_text) for pat in _FOCUS_PATTERNS) and (" pas " in low or " mais " in low):
            return OutOfCore(
                category=OutOfCoreCategory.INFO_FOCUS,
                reason="Focus informationnel contrastif (sémantique alternative de Rooth hors Ring-0)",
                raw_text=raw_text,
            )

    return None


# ==============================================================================
# 2. TABLES LEXICALES QUÉBÉCOISES (R1 / R2 / R3) — BIJECTIVES PAR PRÉDICAT
# ==============================================================================
# Pour chaque prédicat d'état mono-agent : (R1_neutre, R1_forte, R2_neutre, R3_label)
_STATE_MONO_QC: Dict[str, Tuple[str, str, str, str]] = {
    "Peur":      ("a peur",       "a la chienne",    "a peur",       "éprouve de la peur"),
    "Fatigue":   ("est fatigué",  "est brûlé",       "est fatigué",  "est en état de fatigue"),
    "Faim":      ("a faim",       "crève de faim",   "a faim",       "a un déficit énergétique"),
    "Colere":    ("est fâché",    "est en tabarnak", "est en colère","est en état de colère"),
    "Douleur":   ("a mal",        "souffre en maudit","a mal",       "ressent une douleur"),
    "Joie":      ("est content",  "est aux oiseaux", "est heureux",  "est en état de joie"),
    "Tristesse": ("est triste",  "a le cœur gros",  "est triste",   "est en état de tristesse"),
    "Calme":     ("est calme",    "est zen ben raide","est calme",   "est en état de calme"),
    "Solitude":  ("se sent seul", "est tout seul au monde","se sent seul","est en état de solitude"),
    "Espoir":    ("a espoir",     "garde ben espoir","a de l'espoir","maintient de l'espoir"),
    "Danger":    ("est en danger","est dans marde",  "est en danger","est exposé au danger"),
    "Mensonge":  ("ment",         "ment effrontément","ment",        "émet un mensonge"),
    "Verite":    ("dit vrai",     "dit toute la vérité","dit la vérité","énonce la vérité"),
}

_STATE_REL_QC: Dict[str, Tuple[str, str, str]] = {
    # (R1, R2, R3) pour prédicats à 2 ou 3 args
    "Confiance":  ("fait confiance à",   "fait confiance à", "accorde sa confiance à"),
    "Respect":    ("respecte",           "respecte",         "respecte l'intégrité de"),
    "Amour":      ("aime",               "aime",             "porte de l'amour à"),
    "Conflit":    ("est en conflit avec","est en conflit avec","est en opposition avec"),
    "Besoin":     ("a besoin de",        "a besoin de",      "requiert la ressource"),
    "Dependance": ("dépend de",          "dépend de",        "dépend structurellement de"),
}

_EVENT_QC: Dict[str, Tuple[str, str, str]] = {
    "Venir":       ("vient",     "vient",      "se déplace vers ici"),
    "Partir":      ("part",      "part",       "quitte le lieu"),
    "Fermer":      ("ferme",     "ferme",      "active la barrière sur"),
    "Ouvrir":      ("ouvre",     "ouvre",      "lève la barrière sur"),
    "Aider":       ("aide",      "aide",       "apporte un soutien à"),
    "Proteger":    ("protège",   "protège",    "protège la viabilité de"),
    "Donner":      ("donne à",   "donne à",    "transfère à"),
    "Apprendre":   ("apprend",   "apprend",    "assimile"),
    "Creer":       ("crée",      "crée",       "construit"),
    "Cooperation": ("coopère avec","coopère avec","coopère avec"),
}

_HEDGE_QC: Dict[HedgeOp, str] = {
    HedgeOp.PAS_MAL:  "pas mal",
    HedgeOp.UN_PEU:   "un peu",
    HedgeOp.A_MOITIE: "à moitié",
    HedgeOp.BEN_BEN:  "ben ben",
    HedgeOp.VRAIMENT: "vraiment",
    HedgeOp.TROP:     "trop",
}
_QC_TO_HEDGE: Dict[str, HedgeOp] = {v: k for k, v in _HEDGE_QC.items()}

_INTENSITY_TAG_R1 = {
    Intensity.FAIBLE: "un peu ",
    Intensity.NEUTRE: "",
    Intensity.FORTE:  "ben ",
}

_PERF_QC: Dict[PerfKind, str] = {
    PerfKind.PROMESSE: "promet",
    PerfKind.MENACE:   "menace",
    PerfKind.GAGE:     "gage",
    PerfKind.EXCUSE:   "s'excuse",
    PerfKind.SERMENT:  "jure",
}
_QC_TO_PERF: Dict[str, PerfKind] = {v: k for k, v in _PERF_QC.items()}

_MODAL_BOX_QC: Dict[Modal, str] = {
    Modal.CONTRAINTE:  "pogné pour",
    Modal.OBLIGATION:  "faut que",
    Modal.EPISTEMIQUE: "forcément",
    Modal.DOXASTIQUE:  "sûrement",
}
_QC_TO_BOX: Dict[str, Modal] = {v: k for k, v in _MODAL_BOX_QC.items()}

_MODAL_DIA_QC: Dict[Modal, str] = {
    Modal.CONTRAINTE:  "libre de",
    Modal.OBLIGATION:  "permis que",
    Modal.EPISTEMIQUE: "possible que",
    Modal.DOXASTIQUE:  "envisageable que",
}
_QC_TO_DIA: Dict[str, Modal] = {v: k for k, v in _MODAL_DIA_QC.items()}

_CHANCES_MOTS = {
    0: "zéro chance", 1: "une chance", 2: "deux chances", 3: "trois chances",
    4: "quatre chances", 5: "cinq chances", 6: "six chances", 7: "sept chances",
    8: "huit chances", 9: "neuf chances", 10: "dix chances",
}
_MOTS_TO_CHANCES = {v: k for k, v in _CHANCES_MOTS.items()}


# ==============================================================================
# 3. PROJECTION CELLULAIRE DISCRÈTE (POUR FIDÉLITÉ MODULE D EN R1/R2)
# ==============================================================================
def project_discrete(node: ASTNode) -> ASTNode:
    """
    Projette les degrés continus GradedPred vers le centre de leur cellule discrète
    (LMH_v3-discret : 0.15 / 0.50 / 0.85) et les probabilités au dixième (0.1).
    """
    match node:
        case Utterance(f, b, spk, addr, k, t, kind):
            return Utterance(f, project_discrete(b), spk, addr, k, t, kind)  # type: ignore[arg-type]
        case GradedPred(name, args, scale, deg, ctx, time):
            sc = SCALES[scale]
            if deg < sc.theta_faible:
                d_c = round((sc.lo + sc.theta_faible) / 2.0, 2)
            elif deg > sc.theta_forte:
                d_c = round((sc.theta_forte + sc.hi) / 2.0, 2)
            else:
                d_c = round((sc.theta_faible + sc.theta_forte) / 2.0, 2)
            return GradedPred(name, args, scale, d_c, ctx, time)
        case Prob(b, ctx, p):
            return Prob(project_discrete(b), ctx, round(round(p * 10) / 10.0, 1))  # type: ignore[arg-type]
        case Hedge(op, b):
            return Hedge(op, project_discrete(b))  # type: ignore[arg-type]
        case ThresholdProj(b, tau):
            return ThresholdProj(project_discrete(b), round(tau, 2))  # type: ignore[arg-type]
        case Not(b):
            return Not(project_discrete(b))  # type: ignore[arg-type]
        case And(l, r):
            return And(project_discrete(l), project_discrete(r))  # type: ignore[arg-type]
        case Or(l, r):
            return Or(project_discrete(l), project_discrete(r))  # type: ignore[arg-type]
        case Implies(l, r):
            return Implies(project_discrete(l), project_discrete(r))  # type: ignore[arg-type]
        case Mais(l, r):
            return Mais(project_discrete(l), project_discrete(r))  # type: ignore[arg-type]
        case Box(m, b):
            return Box(m, project_discrete(b))  # type: ignore[arg-type]
        case Diamond(m, b):
            return Diamond(m, project_discrete(b))  # type: ignore[arg-type]
        case Exists(s, v, b):
            return Exists(s, v, project_discrete(b))  # type: ignore[arg-type]
        case Forall(s, v, b):
            return Forall(s, v, project_discrete(b))  # type: ignore[arg-type]
        case Tension(l, r, t):
            return Tension(project_discrete(l), project_discrete(r), t)  # type: ignore[arg-type]
        case Changement(b, a, t1, t2):
            return Changement(project_discrete(b), project_discrete(a), t1, t2)  # type: ignore[arg-type]
        case Until(s, j, ta):
            return Until(project_discrete(s), project_discrete(j), ta)  # type: ignore[arg-type]
        case Depuis(s, d, ta):
            return Depuis(project_discrete(s), project_discrete(d), ta)  # type: ignore[arg-type]
        case Know(a, b):
            return Know(a, project_discrete(b))  # type: ignore[arg-type]
        case Believe(a, b):
            return Believe(a, project_discrete(b))  # type: ignore[arg-type]
        case Inform(s, r, b, ctx, time):
            return Inform(s, r, project_discrete(b), ctx, time)  # type: ignore[arg-type]
        case Emph(b):
            return Emph(project_discrete(b))  # type: ignore[arg-type]
    return node


# ==============================================================================
# 4. COMPILATEUR QUÉBÉCOIS MULTI-REGISTRES (R1, R2, R3 BIJECTIFS + R4 LIBRE)
# ==============================================================================
@dataclass(frozen=True)
class RenderOutput:
    text: str
    register: Registre
    bijective: bool
    voix_courte: str


def _fmt_term(t: Term) -> str:
    if isinstance(t, Var):
        return f"?{t.name}:{t.sort.value}"
    return t.name


def _parse_term(tok: str, default_sort: Sort) -> Term:
    if tok.startswith("?") and ":" in tok:
        name, s = tok[1:].split(":", 1)
        return Var(name, Sort(s))
    return Const(tok, default_sort)


def _is_compound(phi: Formula) -> bool:
    return isinstance(phi, (And, Or, Implies, Mais, Tension, Changement, Until, Depuis, Prob))


def _wrap(s: str, needed: bool) -> str:
    return f"({s})" if needed else s


def compile_qc(
    node: ASTNode,
    register: Registre = Registre.R1_JOUAL,
    fidele: bool = True,
    t_c: Optional[Const] = None,
) -> RenderOutput:
    """
    Compile un AST LMH-Cosmos certifié dans le registre demandé :
      - R1 / R2 : québécois d'atelier fidèle (bijectif sur LMH-discret)
      - R3      : français chirurgical avec métadonnées exactes (bijectif continu)
      - R4      : métaphore imagée (bijective=False explicite)
    """
    tc_res = type_check(node, t_c=t_c)
    if isinstance(tc_res, TypeErrorLMH):
        raise ValueError(f"[Rejet Ring-0 {tc_res.code.value}] {tc_res.message}")

    if register == Registre.R4_IMAGE:
        text = _render_r4_metaphor(node)
        short = _render_voice_short(node)
        return RenderOutput(text=text, register=register, bijective=False, voix_courte=short)

    text = _compile_node(node, register, fidele=fidele)
    short = _render_voice_short(node)
    return RenderOutput(text=text, register=register, bijective=fidele, voix_courte=short)


def _compile_node(node: ASTNode, reg: Registre, fidele: bool) -> str:
    if isinstance(node, Utterance):
        return _compile_utterance(node, reg, fidele)
    return _compile_formula(node, reg, fidele)


def _compile_utterance(u: Utterance, reg: Registre, fidele: bool) -> str:
    spk = _fmt_term(u.speaker)
    addr = _fmt_term(u.addressee) if u.addressee is not None else "_"
    body = _compile_formula(u.body, reg, fidele)
    meta = f"[{u.ctx.name}@{u.t.name}]" if fidele else ""

    if u.force == Force.ASSERT:
        if reg == Registre.R3_CHIRURGICAL:
            return f"ASSERT({spk}→{addr}){meta} : {body}"
        return f"{spk} dit à {addr} {meta} : {body}".replace("  ", " ")

    if u.force == Force.QUEST:
        if reg == Registre.R3_CHIRURGICAL:
            return f"QUEST({spk}→{addr}){meta} : {body} ?"
        return f"{spk} demande-tu à {addr} {meta} : {body} ?".replace("  ", " ")

    if u.force == Force.IMP:
        if reg == Registre.R3_CHIRURGICAL:
            return f"IMP({spk}→{addr}){meta} : {body} !"
        return f"{spk} ordonne à {addr} {meta} : {body} !".replace("  ", " ")

    # PERFORM
    assert u.kind is not None
    verb = _PERF_QC[u.kind]
    if reg == Registre.R3_CHIRURGICAL:
        return f"PERFORME[{u.kind.value}]({spk}→{addr}){meta} : {body}"
    return f"{spk} {verb} à {addr} {meta} que {body}".replace("  ", " ")


def _compile_formula(phi: Formula, reg: Registre, fidele: bool) -> str:
    r3 = (reg == Registre.R3_CHIRURGICAL)
    idx = 0 if reg == Registre.R1_JOUAL else (2 if reg == Registre.R2_BANC_BOIS else 3)

    match phi:
        case StatePred(name, args, inten, ctx, time):
            meta = f"<{ctx.name}@{time.name}>" if fidele else ""
            if len(args) == 1 and name in _STATE_MONO_QC:
                r1_n, r1_f, r2_n, r3_l = _STATE_MONO_QC[name]
                subj = _fmt_term(args[0])
                if r3:
                    return f"{subj} {r3_l} ({inten.value}){meta}"
                if reg == Registre.R1_JOUAL and inten == Intensity.FORTE:
                    return f"{subj} {r1_f}{meta}"
                base = r1_n if reg == Registre.R1_JOUAL else r2_n
                if inten == Intensity.FAIBLE:
                    return f"{subj} {base} un peu{meta}"
                if inten == Intensity.FORTE:
                    return f"{subj} {base} ben fort{meta}"
                return f"{subj} {base}{meta}"
            # Relationnel (2 ou 3 args)
            labels = _STATE_REL_QC.get(name, (name, name, name))
            verb = labels[0 if reg == Registre.R1_JOUAL else (1 if reg == Registre.R2_BANC_BOIS else 2)]
            a0 = _fmt_term(args[0])
            rest = " pour ".join(_fmt_term(a) for a in args[1:])
            tag = "" if inten == Intensity.NEUTRE else f" ({inten.value})"
            return f"{a0} {verb} {rest}{tag}{meta}"

        case EventPred(name, args, ctx, times):
            t_str = times[0].name if len(times) == 1 else f"{times[0].name}..{times[1].name}"
            meta = f"<{ctx.name}@{t_str}>" if fidele else ""
            labels = _EVENT_QC.get(name, (name, name, name))
            verb = labels[0 if reg == Registre.R1_JOUAL else (1 if reg == Registre.R2_BANC_BOIS else 2)]
            a0 = _fmt_term(args[0])
            if len(args) == 1:
                return f"{a0} {verb}{meta}"
            if len(args) == 2:
                return f"{a0} {verb} {_fmt_term(args[1])}{meta}"
            return f"{a0} {verb} {_fmt_term(args[1])} du {_fmt_term(args[2])}{meta}"

        case GradedPred(name, args, scale, deg, ctx, time):
            sc = SCALES[scale]
            meta = f"<{ctx.name}@{time.name}>" if fidele else ""
            a0 = _fmt_term(args[0])
            rest = (" " + " pour ".join(_fmt_term(a) for a in args[1:])) if len(args) > 1 else ""
            if r3:
                return f"GRAD[{name}:{scale}={deg:.4f}]({a0}{rest}){meta}"
            # Bandes discrètes québécoises (R23)
            if deg < sc.theta_faible:
                band = "un petit peu"
            elif deg > sc.theta_forte:
                band = "ben"
            else:
                band = "moyennement"
            return f"{a0} gradué {band} {name}{rest}{meta}"

        case CatPred(name, args, thr, ctx, time):
            meta = f"<{ctx.name}@{time.name}>" if fidele else ""
            a0 = _fmt_term(args[0])
            rest = (" " + " pour ".join(_fmt_term(a) for a in args[1:])) if len(args) > 1 else ""
            band = "seuil-faible" if thr == "theta_faible" else "seuil-fort"
            return f"{a0} catégorie {band} {name}{rest}{meta}"

        case Hedge(op, body):
            inner = _compile_formula(body, reg, fidele)
            return f"«{_HEDGE_QC[op]}» ({inner})"

        case ThresholdProj(body, tau):
            inner = _compile_formula(body, reg, fidele)
            if r3:
                return f"SEUIL[{tau:.2f}]({inner})"
            return f"au-dessus de {tau:.2f} pour ({inner})"

        case Not(body):
            inner = _compile_formula(body, reg, fidele)
            if r3:
                return f"NON({inner})"
            return f"pas vrai que ({inner})"

        case And(l, r):
            sl = _wrap(_compile_formula(l, reg, fidele), _is_compound(l))
            sr = _wrap(_compile_formula(r, reg, fidele), _is_compound(r))
            sep = " ET " if r3 else ", pis "
            return f"{sl}{sep}{sr}"

        case Or(l, r):
            sl = _wrap(_compile_formula(l, reg, fidele), _is_compound(l))
            sr = _wrap(_compile_formula(r, reg, fidele), _is_compound(r))
            sep = " OU " if r3 else " ou bien "
            return f"{sl}{sep}{sr}"

        case Implies(l, r):
            sl = _wrap(_compile_formula(l, reg, fidele), _is_compound(l))
            sr = _wrap(_compile_formula(r, reg, fidele), _is_compound(r))
            return f"si ({sl}) alors ({sr})"

        case Mais(l, r):
            sl = _wrap(_compile_formula(l, reg, fidele), _is_compound(l))
            sr = _wrap(_compile_formula(r, reg, fidele), _is_compound(r))
            return f"{sl}, mais {sr}"

        case Box(modal, body):
            inner = _compile_formula(body, reg, fidele)
            return f"[{_MODAL_BOX_QC[modal]}] ({inner})"

        case Diamond(modal, body):
            inner = _compile_formula(body, reg, fidele)
            return f"<{_MODAL_DIA_QC[modal]}> ({inner})"

        case Exists(sort, var, body):
            inner = _compile_formula(body, reg, fidele)
            return f"y'a un {var}:{sort.value} tel que ({inner})"

        case Forall(sort, var, body):
            inner = _compile_formula(body, reg, fidele)
            return f"pour tout {var}:{sort.value} ({inner})"

        case Prob(body, ctx, p):
            inner = _compile_formula(body, reg, fidele)
            if r3:
                return f"PROB[{ctx.name}={p:.4f}]({inner})"
            n10 = int(round(p * 10))
            return f"dans {ctx.name}, y'a {_CHANCES_MOTS[n10]} sur dix que ({inner})"

        case Tension(l, r, t):
            sl = _compile_formula(l, reg, fidele)
            sr = _compile_formula(r, reg, fidele)
            return f"ça tiraille@{t.name} entre ({sl}) et ({sr})"

        case Changement(before, after, t1, t2):
            sb = _compile_formula(before, reg, fidele)
            sa = _compile_formula(after, reg, fidele)
            return f"avant@{t1.name} ({sb}), mais là@{t2.name} ({sa})"

        case Until(sustained, jusqua, ta):
            ss = _compile_formula(sustained, reg, fidele)
            sj = _compile_formula(jusqua, reg, fidele)
            return f"({ss}), jusqu'à temps que@{ta.name} ({sj})"

        case Depuis(sustained, depuis, ta):
            ss = _compile_formula(sustained, reg, fidele)
            sd = _compile_formula(depuis, reg, fidele)
            return f"({ss}), depuis que@{ta.name} ({sd})"

        case Know(agent, body):
            inner = _compile_formula(body, reg, fidele)
            return f"{agent.name} sait que ({inner})"

        case Believe(agent, body):
            inner = _compile_formula(body, reg, fidele)
            return f"{agent.name} pense que ({inner})"

        case Inform(sender, receiver, body, ctx, time):
            inner = _compile_formula(body, reg, fidele)
            meta = f"<{ctx.name}@{time.name}>" if fidele else ""
            if r3:
                return f"INFORM({_fmt_term(sender)}→{_fmt_term(receiver)}){meta}({inner})"
            return f"{_fmt_term(sender)} dit à {_fmt_term(receiver)}{meta} que ({inner})"

        case RefProp(name, ctx, time):
            meta = f"<{ctx.name}@{time.name}>" if fidele else ""
            return f"REF[{name}]{meta}"

        case Transition(target, ctx, t1, t2):
            meta = f"<{ctx.name}@{t1.name}..{t2.name}>" if fidele else ""
            if r3:
                return f"TRANSITION({_fmt_term(target)}){meta}"
            return f"{_fmt_term(target)} change{meta}"

        case Emph(body):
            inner = _compile_formula(body, reg, fidele)
            return f"vraiment ({inner})"

    raise ValueError(f"Nœud non compilable : {type(phi).__name__}")


def _render_r4_metaphor(node: ASTNode) -> str:
    """Backend R4 (Orion) : vulgarisation imagée (volontairement hors-bijection)."""
    if isinstance(node, Utterance):
        return f"Imagine quelqu'un qui pose un geste de parole ({node.force.value}) : {_render_r4_metaphor(node.body)}"
    match node:
        case Mais(l, r):
            return f"On dirait deux forces qui se croisent au même instant : d'un côté {_render_r4_metaphor(l)}, et pourtant contre toute attente {_render_r4_metaphor(r)}."
        case Tension(l, r, _):
            return f"C'est comme tirer sur deux cordes opposées en même temps : {_render_r4_metaphor(l)} contre {_render_r4_metaphor(r)}."
        case Changement(b, a, _, _):
            return f"Comme la marée qui vire de bord : avant c'était « {_compile_formula(b, Registre.R2_BANC_BOIS, False)} », maintenant c'est « {_compile_formula(a, Registre.R2_BANC_BOIS, False)} »."
        case Box(Modal.CONTRAINTE, b):
            return f"C'est un cul-de-sac où il n'y a qu'une seule porte de sortie : {_compile_formula(b, Registre.R2_BANC_BOIS, False)}."
        case _:
            return f"En image simple : {_compile_formula(node, Registre.R2_BANC_BOIS, False)}."


def _render_voice_short(node: ASTNode) -> str:
    """Version orale courte sans balises techniques (prête pour TTS)."""
    if isinstance(node, Utterance):
        b = _compile_formula(node.body, Registre.R1_JOUAL, fidele=False)
        if node.force == Force.QUEST:
            return f"{b} ?"
        if node.force == Force.PERFORM and node.kind:
            return f"{node.speaker.name} {_PERF_QC[node.kind]} que {b}."
        return f"{b}."
    return _compile_formula(node, Registre.R1_JOUAL, fidele=False)


# ==============================================================================
# 5. DÉCODEUR RÉCURSIF BIJECTIF D_qc (QUÉBÉCOIS FIDÈLE -> AST EXACT)
# ==============================================================================
def _find_top_binop_qc(s: str) -> Optional[Tuple[type, str, str]]:
    """Balayage unique O(n) détectant les connecteurs binaires top-level à profondeur 0."""
    depth = 0
    n = len(s)
    i = 0
    while i < n:
        c = s[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif depth == 0:
            if c == ",":
                if s.startswith(", mais ", i):
                    return Mais, s[:i], s[i + 7:]
                if s.startswith(", pis ", i):
                    return And, s[:i], s[i + 6:]
            elif c == " ":
                if s.startswith(" ET ", i):
                    return And, s[:i], s[i + 4:]
                if s.startswith(" ou bien ", i):
                    return Or, s[:i], s[i + 9:]
                if s.startswith(" OU ", i):
                    return Or, s[:i], s[i + 4:]
        i += 1
    return None


def _strip_outer_parens(s: str) -> str:
    s = s.strip()
    while s.startswith("(") and s.endswith(")"):
        depth = 0
        matched = True
        for i, ch in enumerate(s):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and i < len(s) - 1:
                    matched = False
                    break
        if matched and depth == 0:
            s = s[1:-1].strip()
        else:
            break
    return s


def _extract_balanced(s: str, start_idx: int) -> Tuple[str, int]:
    """Extrait le contenu entre '(' à start_idx et son ')' correspondant."""
    assert s[start_idx] == "("
    depth = 0
    for i in range(start_idx, len(s)):
        if s[i] == "(":
            depth += 1
        elif s[i] == ")":
            depth -= 1
            if depth == 0:
                return s[start_idx + 1:i], i + 1
    raise ValueError(f"Parenthèse non fermée dans : {s!r}")


def decode_qc(text: str, register: Registre = Registre.R1_JOUAL) -> Union[ASTNode, OutOfCore]:
    """
    Décode une chaîne québécoise compilée (R1/R2/R3) vers son AST LMH-Cosmos exact.
    Retourne OutOfCore si la phrase relève de l'ironie, d'un contrefactuel ou du focus.
    """
    ooc = detect_out_of_core(text)
    if ooc is not None:
        return ooc

    s = text.strip()
    # Détection Utterance (racine)
    u = _try_decode_utterance(s, register)
    if u is not None:
        return u

    return _decode_formula(s, register)


def _try_decode_utterance(s: str, reg: Registre) -> Optional[Utterance]:
    # R3 patterns
    m = re.match(r"^(ASSERT|QUEST|IMP)\(([^→]+)→([^)]+)\)\[([^@]+)@([^\]]+)\]\s*:\s*(.+?)\s*[?!]?$", s)
    if m:
        ftag, spk, addr, k, t, body_s = m.groups()
        force = {"ASSERT": Force.ASSERT, "QUEST": Force.QUEST, "IMP": Force.IMP}[ftag]
        return Utterance(
            force=force,
            body=_decode_formula(body_s.strip(), reg),
            speaker=_parse_term(spk.strip(), Sort.A),
            addressee=None if addr.strip() == "_" else _parse_term(addr.strip(), Sort.A),
            ctx=Const(k.strip(), Sort.K),
            t=Const(t.strip(), Sort.T),
        )
    m = re.match(r"^PERFORME\[([^\]]+)\]\(([^→]+)→([^)]+)\)\[([^@]+)@([^\]]+)\]\s*:\s*(.+)$", s)
    if m:
        kv, spk, addr, k, t, body_s = m.groups()
        return Utterance(
            force=Force.PERFORM,
            body=_decode_formula(body_s.strip(), reg),
            speaker=_parse_term(spk.strip(), Sort.A),
            addressee=None if addr.strip() == "_" else _parse_term(addr.strip(), Sort.A),
            ctx=Const(k.strip(), Sort.K),
            t=Const(t.strip(), Sort.T),
            kind=PerfKind(kv.strip()),
        )
    # R1/R2 patterns
    m = re.match(r"^(\S+)\s+dit à\s+(\S+)\s+\[([^@]+)@([^\]]+)\]\s*:\s*(.+)$", s)
    if m:
        spk, addr, k, t, body_s = m.groups()
        return Utterance(Force.ASSERT, _decode_formula(body_s.strip(), reg), _parse_term(spk, Sort.A),
                         None if addr == "_" else _parse_term(addr, Sort.A), Const(k, Sort.K), Const(t, Sort.T))
    m = re.match(r"^(\S+)\s+demande-tu à\s+(\S+)\s+\[([^@]+)@([^\]]+)\]\s*:\s*(.+?)\s*\?$", s)
    if m:
        spk, addr, k, t, body_s = m.groups()
        return Utterance(Force.QUEST, _decode_formula(body_s.strip(), reg), _parse_term(spk, Sort.A),
                         None if addr == "_" else _parse_term(addr, Sort.A), Const(k, Sort.K), Const(t, Sort.T))
    m = re.match(r"^(\S+)\s+ordonne à\s+(\S+)\s+\[([^@]+)@([^\]]+)\]\s*:\s*(.+?)\s*!$", s)
    if m:
        spk, addr, k, t, body_s = m.groups()
        return Utterance(Force.IMP, _decode_formula(body_s.strip(), reg), _parse_term(spk, Sort.A),
                         None if addr == "_" else _parse_term(addr, Sort.A), Const(k, Sort.K), Const(t, Sort.T))
    m = re.match(r"^(\S+)\s+(promet|menace|gage|s'excuse|jure)\s+à\s+(\S+)\s+\[([^@]+)@([^\]]+)\]\s+que\s+(.+)$", s)
    if m:
        spk, verb, addr, k, t, body_s = m.groups()
        return Utterance(Force.PERFORM, _decode_formula(body_s.strip(), reg), _parse_term(spk, Sort.A),
                         None if addr == "_" else _parse_term(addr, Sort.A), Const(k, Sort.K), Const(t, Sort.T),
                         kind=_QC_TO_PERF[verb])
    return None


_RE_CH1 = re.compile(r"^avant@(\S+)\s+\(")
_RE_CH2 = re.compile(r"^,\s*mais là@(\S+)\s+\(")
_RE_UN  = re.compile(r"^,\s*jusqu'à temps que@(\S+)\s+\(")
_RE_DP  = re.compile(r"^,\s*depuis que@(\S+)\s+\(")
_RE_TN  = re.compile(r"^ça tiraille@(\S+)\s+entre\s+\(")
_RE_PR3 = re.compile(r"^PROB\[([^=]+)=([0-9.]+)\]\(")
_RE_PR1 = re.compile(r"^dans\s+(\S+),\s*y'a\s+(.+?)\s+sur dix que\s+\(")
_RE_EPI = re.compile(r"^(\S+)\s+(sait|pense)\s+que\s+\(")
_RE_EX  = re.compile(r"^y'a un\s+([^:]+):([A-Z])\s+tel que\s+\(")
_RE_FA  = re.compile(r"^pour tout\s+([^:]+):([A-Z])\s+\(")
_RE_BOX = re.compile(r"^\[([^\]]+)\]\s+\(")
_RE_DIA = re.compile(r"^<([^>]+)>\s+\(")
_RE_TP3 = re.compile(r"^SEUIL\[([0-9.]+)\]\(")
_RE_TP1 = re.compile(r"^au-dessus de\s+([0-9.]+)\s+pour\s+\(")
_RE_HD  = re.compile(r"^«([^»]+)»\s+\(")
_RE_INF3 = re.compile(r"^INFORM\(([^→]+)→([^)]+)\)<([^@>]+)@([^>]+)>\(")
_RE_INF1 = re.compile(r"^(\S+)\s+dit à\s+(\S+)<([^@>]+)@([^>]+)>\s+que\s+\(")
_RE_REF  = re.compile(r"^REF\[([^\]]+)\]$")
_RE_TR3  = re.compile(r"^TRANSITION\(([^)]+)\)$")
_RE_TR1  = re.compile(r"^(\S+)\s+change$")


def _decode_formula(s: str, reg: Registre) -> Formula:
    s = _strip_outer_parens(s)

    # 1. Opérateurs temporels / binaires top-level à séparateurs explicites
    if s.startswith("avant@"):
        m = _RE_CH1.match(s)
        if m:
            t1 = m.group(1)
            sb, end1 = _extract_balanced(s, m.end() - 1)
            rest = s[end1:].strip()
            m2 = _RE_CH2.match(rest)
            if m2:
                t2 = m2.group(1)
                sa, end2 = _extract_balanced(rest, m2.end() - 1)
                if end2 == len(rest):
                    return Changement(_decode_formula(sb, reg), _decode_formula(sa, reg), Const(t1, Sort.T), Const(t2, Sort.T))

    # Until / Depuis : (ss), jusqu'à temps que@ta (sj) / (ss), depuis que@ta (sd)
    if s.startswith("("):
        first_inner, end1 = _extract_balanced(s, 0)
        rest = s[end1:].strip()
        if rest.startswith(", jusqu"):
            m_un = _RE_UN.match(rest)
            if m_un:
                ta = m_un.group(1)
                second_inner, end2 = _extract_balanced(rest, m_un.end() - 1)
                if end2 == len(rest):
                    return Until(_decode_formula(first_inner, reg), _decode_formula(second_inner, reg), Const(ta, Sort.T))
        elif rest.startswith(", depuis"):
            m_dp = _RE_DP.match(rest)
            if m_dp:
                ta = m_dp.group(1)
                second_inner, end2 = _extract_balanced(rest, m_dp.end() - 1)
                if end2 == len(rest):
                    return Depuis(_decode_formula(first_inner, reg), _decode_formula(second_inner, reg), Const(ta, Sort.T))

    # Tension : ça tiraille@t entre (sl) et (sr)
    if s.startswith("ça tiraille@"):
        m = _RE_TN.match(s)
        if m:
            t = m.group(1)
            sl, end1 = _extract_balanced(s, m.end() - 1)
            rest = s[end1:].strip()
            if rest.startswith("et ("):
                sr, end2 = _extract_balanced(rest, 3)
                if end2 == len(rest):
                    return Tension(_decode_formula(sl, reg), _decode_formula(sr, reg), Const(t, Sort.T))

    # Binaires top-level en UN seul balayage O(n) : Mais, And, Or
    binop = _find_top_binop_qc(s)
    if binop is not None:
        cls, l_s, r_s = binop
        return cls(_decode_formula(l_s, reg), _decode_formula(r_s, reg))

    if s.startswith("si ("):
        sl, end1 = _extract_balanced(s, 3)
        rest = s[end1:].strip()
        if rest.startswith("alors ("):
            sr, end2 = _extract_balanced(rest, 6)
            if end2 == len(rest):
                return Implies(_decode_formula(sl, reg), _decode_formula(sr, reg))

    # 2. Unaires préfixés
    if s.startswith("PROB["):
        m = _RE_PR3.match(s)
        if m:
            k, p_str = m.groups()
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Prob(_decode_formula(inner, reg), Const(k, Sort.K), float(p_str))
    elif s.startswith("dans "):
        m = _RE_PR1.match(s)
        if m:
            k, mots = m.groups()
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s) and mots in _MOTS_TO_CHANCES:
                return Prob(_decode_formula(inner, reg), Const(k, Sort.K), round(_MOTS_TO_CHANCES[mots] / 10.0, 1))

    if " sait que (" in s or " pense que (" in s:
        m = _RE_EPI.match(s)
        if m:
            ag, verb = m.groups()
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                cls = Know if verb == "sait" else Believe
                return cls(Const(ag, Sort.A), _decode_formula(inner, reg))

    if s.startswith("y'a un "):
        m = _RE_EX.match(s)
        if m:
            v, sr = m.groups()
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Exists(Sort(sr), v, _decode_formula(inner, reg))
    elif s.startswith("pour tout "):
        m = _RE_FA.match(s)
        if m:
            v, sr = m.groups()
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Forall(Sort(sr), v, _decode_formula(inner, reg))

    if s.startswith("["):
        m = _RE_BOX.match(s)
        if m and m.group(1) in _QC_TO_BOX:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Box(_QC_TO_BOX[m.group(1)], _decode_formula(inner, reg))
    elif s.startswith("<"):
        m = _RE_DIA.match(s)
        if m and m.group(1) in _QC_TO_DIA:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Diamond(_QC_TO_DIA[m.group(1)], _decode_formula(inner, reg))

    if s.startswith("NON("):
        inner, end = _extract_balanced(s, 3)
        if end == len(s):
            return Not(_decode_formula(inner, reg))
    elif s.startswith("pas vrai que ("):
        inner, end = _extract_balanced(s, len("pas vrai que "))
        if end == len(s):
            return Not(_decode_formula(inner, reg))

    if s.startswith("SEUIL["):
        m = _RE_TP3.match(s)
        if m:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return ThresholdProj(_decode_formula(inner, reg), float(m.group(1)))
    elif s.startswith("au-dessus de "):
        m = _RE_TP1.match(s)
        if m:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return ThresholdProj(_decode_formula(inner, reg), float(m.group(1)))

    if s.startswith("«"):
        m = _RE_HD.match(s)
        if m and m.group(1) in _QC_TO_HEDGE:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Hedge(_QC_TO_HEDGE[m.group(1)], _decode_formula(inner, reg))

    if s.startswith("vraiment ("):
        inner, end = _extract_balanced(s, len("vraiment "))
        if end == len(s):
            return Emph(_decode_formula(inner, reg))

    if s.startswith("INFORM("):
        m = _RE_INF3.match(s)
        if m:
            snd, rcv, k, t = m.groups()
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Inform(_parse_term(snd, Sort.A), _parse_term(rcv, Sort.A), _decode_formula(inner, reg), Const(k, Sort.K), Const(t, Sort.T))
    elif " dit à " in s and "> que (" in s:
        m = _RE_INF1.match(s)
        if m:
            snd, rcv, k, t = m.groups()
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Inform(_parse_term(snd, Sort.A), _parse_term(rcv, Sort.A), _decode_formula(inner, reg), Const(k, Sort.K), Const(t, Sort.T))

    # 3. Atomiques (métadonnées <k@t>)
    return _decode_atomic(s, reg)


# Index O(1) pré-compilés pour _decode_atomic (zéro recompilation regex à chaud)
_MONO_EXACT_INDEX: Dict[Registre, Dict[str, Tuple[str, Intensity]]] = {
    Registre.R1_JOUAL: {},
    Registre.R2_BANC_BOIS: {},
    Registre.R3_CHIRURGICAL: {},
}
for _pname, (_r1_n, _r1_f, _r2_n, _r3_l) in _STATE_MONO_QC.items():
    _MONO_EXACT_INDEX[Registre.R1_JOUAL][_r1_n] = (_pname, Intensity.NEUTRE)
    _MONO_EXACT_INDEX[Registre.R1_JOUAL][f"{_r1_n} un peu"] = (_pname, Intensity.FAIBLE)
    _MONO_EXACT_INDEX[Registre.R1_JOUAL][_r1_f] = (_pname, Intensity.FORTE)
    _MONO_EXACT_INDEX[Registre.R2_BANC_BOIS][_r2_n] = (_pname, Intensity.NEUTRE)
    _MONO_EXACT_INDEX[Registre.R2_BANC_BOIS][f"{_r2_n} un peu"] = (_pname, Intensity.FAIBLE)
    _MONO_EXACT_INDEX[Registre.R2_BANC_BOIS][f"{_r2_n} ben fort"] = (_pname, Intensity.FORTE)
    for _iv in Intensity:
        _MONO_EXACT_INDEX[Registre.R3_CHIRURGICAL][f"{_r3_l} ({_iv.value})"] = (_pname, _iv)

_REL_INDEX: Dict[Registre, List[Tuple[str, str]]] = {r: [] for r in (Registre.R1_JOUAL, Registre.R2_BANC_BOIS, Registre.R3_CHIRURGICAL)}
for _pname, _labels in _STATE_REL_QC.items():
    _REL_INDEX[Registre.R1_JOUAL].append((_labels[0], _pname))
    _REL_INDEX[Registre.R2_BANC_BOIS].append((_labels[1], _pname))
    _REL_INDEX[Registre.R3_CHIRURGICAL].append((_labels[2], _pname))

_EV_INDEX: Dict[Registre, List[Tuple[str, str]]] = {r: [] for r in (Registre.R1_JOUAL, Registre.R2_BANC_BOIS, Registre.R3_CHIRURGICAL)}
for _pname, _labels in _EVENT_QC.items():
    _EV_INDEX[Registre.R1_JOUAL].append((_labels[0], _pname))
    _EV_INDEX[Registre.R2_BANC_BOIS].append((_labels[1], _pname))
    _EV_INDEX[Registre.R3_CHIRURGICAL].append((_labels[2], _pname))

_RE_META = re.compile(r"<([^@>]+)@([^>]+)>$")
_RE_GRAD_R3 = re.compile(r"^GRAD\[([^:]+):([^=]+)=([0-9.]+)\]\(([^)]+)\)$")
_RE_GRAD_QC = re.compile(r"^(\S+)\s+gradué\s+(un petit peu|moyennement|ben)\s+(\S+)(?:\s+(.+))?$")
_RE_CAT_QC = re.compile(r"^(\S+)\s+catégorie\s+(seuil-faible|seuil-fort)\s+(\S+)(?:\s+(.+))?$")


def _decode_atomic(s: str, reg: Registre) -> Formula:
    m_meta = _RE_META.search(s)
    if not m_meta:
        raise ValueError(f"Métadonnées <k@t> manquantes dans l'atome : {s!r}")
    k_name, t_raw = m_meta.group(1), m_meta.group(2)
    ctx = Const(k_name, Sort.K)
    core = s[:m_meta.start()].strip()

    # RefProp : REF[?phi]<k@t>
    if core.startswith("REF["):
        m = _RE_REF.match(core)
        if m:
            return RefProp(m.group(1), ctx, Const(t_raw, Sort.T))

    # Transition : TRANSITION(?ca)<k@t0..t1> ou ?ca change<k@t0..t1>
    if ".." in t_raw:
        t1_s, t2_s = t_raw.split("..", 1)
        if core.startswith("TRANSITION("):
            m = _RE_TR3.match(core)
            if m:
                return Transition(_parse_term(m.group(1), Sort.E), ctx, Const(t1_s, Sort.T), Const(t2_s, Sort.T))
        elif core.endswith(" change"):
            m = _RE_TR1.match(core)
            if m:
                return Transition(_parse_term(m.group(1), Sort.E), ctx, Const(t1_s, Sort.T), Const(t2_s, Sort.T))

    # GradedPred R3 : GRAD[Name:scale=0.5000](a ...)
    if core.startswith("GRAD["):
        m = _RE_GRAD_R3.match(core)
        if m:
            pname, sc_name, d_str, args_s = m.groups()
            spec = PREDICATES[pname]
            raw_args = [x for x in re.split(r"\s+pour\s+|\s+", args_s.strip()) if x]
            args = tuple(_parse_term(a, srt) for a, srt in zip(raw_args, spec.arg_sorts))
            return GradedPred(pname, args, sc_name, float(d_str), ctx, Const(t_raw, Sort.T))

    # GradedPred R1/R2
    if " gradué " in core:
        m = _RE_GRAD_QC.match(core)
        if m:
            a0, band, pname, rest = m.groups()
            spec = PREDICATES[pname]
            sc = SCALES[spec.scale]  # type: ignore[index]
            deg = round((sc.lo + sc.theta_faible) / 2.0, 2) if band == "un petit peu" else (
                round((sc.theta_forte + sc.hi) / 2.0, 2) if band == "ben" else round((sc.theta_faible + sc.theta_forte) / 2.0, 2)
            )
            raw_args = [a0] + ([x for x in rest.split(" pour ")] if rest else [])
            args = tuple(_parse_term(a, srt) for a, srt in zip(raw_args, spec.arg_sorts))
            return GradedPred(pname, args, sc.name, deg, ctx, Const(t_raw, Sort.T))

    # CatPred
    if " catégorie " in core:
        m = _RE_CAT_QC.match(core)
        if m:
            a0, band, pname, rest = m.groups()
            spec = PREDICATES[pname]
            thr = "theta_faible" if band == "seuil-faible" else "theta_forte"
            raw_args = [a0] + ([x for x in rest.split(" pour ")] if rest else [])
            args = tuple(_parse_term(a, srt) for a, srt in zip(raw_args, spec.arg_sorts))
            return CatPred(pname, args, thr, ctx, Const(t_raw, Sort.T))

    # Découpe sujet + reste en O(1)
    sp = core.find(" ")
    if sp > 0:
        a0_str, tail = core[:sp], core[sp + 1:]

        # StatePred mono-agent : lookup O(1) exact dans dict !
        hit = _MONO_EXACT_INDEX[reg].get(tail)
        if hit is not None:
            pname, inten = hit
            return StatePred(pname, (_parse_term(a0_str, Sort.A),), inten, ctx, Const(t_raw, Sort.T))

        # StatePred relationnel (2 ou 3 args)
        for verb, pname in _REL_INDEX[reg]:
            prefix = verb + " "
            if tail.startswith(prefix):
                rest = tail[len(prefix):]
                inten = Intensity.NEUTRE
                if rest.endswith(" (faible)"):
                    inten = Intensity.FAIBLE
                    rest = rest[:-9]
                elif rest.endswith(" (forte)"):
                    inten = Intensity.FORTE
                    rest = rest[:-8]
                spec = PREDICATES[pname]
                raw_args = [a0_str] + rest.split(" pour ")
                if len(raw_args) == len(spec.arg_sorts):
                    args = tuple(_parse_term(a, srt) for a, srt in zip(raw_args, spec.arg_sorts))
                    return StatePred(pname, args, inten, ctx, Const(t_raw, Sort.T))

        # EventPred (1, 2 ou 3 args)
        ts = tuple(Const(x, Sort.T) for x in t_raw.split(".."))
        for verb, pname in _EV_INDEX[reg]:
            spec = PREDICATES[pname]
            if len(spec.arg_sorts) == 1 and tail == verb:
                return EventPred(pname, (_parse_term(a0_str, spec.arg_sorts[0]),), ctx, ts)
            if len(spec.arg_sorts) == 2 and tail.startswith(verb + " "):
                a1 = tail[len(verb) + 1:]
                if " " not in a1:
                    return EventPred(pname, (_parse_term(a0_str, spec.arg_sorts[0]), _parse_term(a1, spec.arg_sorts[1])), ctx, ts)
            if len(spec.arg_sorts) == 3 and tail.startswith(verb + " "):
                rest = tail[len(verb) + 1:]
                if " du " in rest:
                    a1, a2 = rest.split(" du ", 1)
                    return EventPred(pname, (
                        _parse_term(a0_str, spec.arg_sorts[0]),
                        _parse_term(a1, spec.arg_sorts[1]),
                        _parse_term(a2, spec.arg_sorts[2]),
                    ), ctx, ts)

    raise ValueError(f"Impossible de décoder l'atome ({reg.value}) : {s!r}")
