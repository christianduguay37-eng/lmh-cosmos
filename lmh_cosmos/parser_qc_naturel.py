# -*- coding: utf-8 -*-
"""
lmh_cosmos/parser_qc_naturel.py — Parseur de Québécois Naturel Libre -> AST LMH-Cosmos
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Permet d'entrer directement une phrase québécoise naturelle (SANS balises <k@t>
ni parenthèses formelles) et de produire un AST certifié Ring-0 (T1–T25) :
  1. Passe d'abord par normalize_qc() -> rejette AMBIGUOUS_INPUT si collision logique
  2. Passe ensuite par detect_out_of_core() -> rejette OUT_OF_CORE si ironie/contrefactuel/focus
  3. Analyse récursivement actes illocutoires, connecteurs, modalités, temporalité,
     attitudes épistémiques (Know/Believe), probabilités, tensions, hedges et prédicats
  4. Applique T22 automatiquement si Know_S5 enveloppe un Hedge (projection ThresholdProj
     tracée explicitement dans ParseResult.notes)
  5. Valide le résultat par type_check() Ring-0 avant de le retourner !
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple, Union

from .core import (
    ASTNode, And, Believe, Box, Changement, Const, Depuis, Diamond, Emph, EventPred,
    Force, Formula, GradedPred, Hedge, HedgeOp, Implies, Inform, Intensity,
    Know, Mais, Modal, Not, Or, OutOfCore, OutOfCoreCategory, PerfKind, Prob,
    RefProp, Sort, StatePred, Tension, ThresholdProj, Transition, Until,
    Utterance, effective_degree,
)
from .lang_qc import detect_out_of_core
from .normaliseur_qc import NormalizationResult, normalize_qc
from .typecheck import OK, TypeErrorLMH, type_check


@dataclass(frozen=True)
class NaturalParseResult:
    status: str                                  # "OK" | "AMBIGUOUS_INPUT" | "OUT_OF_CORE" | "PARSE_ERROR" | "TYPE_ERROR"
    ast: Optional[ASTNode]
    normalization: NormalizationResult
    out_of_core: Optional[OutOfCore] = None
    type_error: Optional[TypeErrorLMH] = None
    error_message: Optional[str] = None
    notes: Tuple[str, ...] = ()


_CHANCES_MAP = {
    "zéro": 0, "zero": 0, "une": 1, "un": 1, "1": 1, "deux": 2, "2": 2,
    "trois": 3, "3": 3, "quatre": 4, "4": 4, "cinq": 5, "5": 5,
    "six": 6, "6": 6, "sept": 7, "7": 7, "huit": 8, "8": 8,
    "neuf": 9, "9": 9, "dix": 10, "10": 10,
}

_HEDGE_WORDS: Tuple[Tuple[str, HedgeOp], ...] = (
    ("vraiment pas mal", HedgeOp.PAS_MAL),
    ("ben ben", HedgeOp.BEN_BEN),
    ("pas mal", HedgeOp.PAS_MAL),
    ("à moitié", HedgeOp.A_MOITIE),
    ("a moitie", HedgeOp.A_MOITIE),
    ("un peu", HedgeOp.UN_PEU),
    ("vraiment", HedgeOp.VRAIMENT),
    ("trop", HedgeOp.TROP),
)


def _strip_punct(s: str) -> str:
    return s.strip().rstrip(".!?").strip()


def _mk_agent(raw: str) -> Const:
    r = raw.strip().lower()
    if r in ("j'", "je", "j", "moi"):
        return Const("je", Sort.A)
    if r in ("t'", "tu", "t", "toi"):
        return Const("tu", Sort.A)
    if r in ("il", "lui", "elle", "on"):
        return Const("lui" if r in ("il", "lui") else r, Sort.A)
    return Const(re.sub(r"[^a-z0-9_]", "_", r) or "agent", Sort.A)


def parse_natural_qc(
    raw_text: str,
    ctx_name: str = "?k_ctx",
    t_now: str = "t0",
    t_next: str = "t1",
) -> NaturalParseResult:
    """
    Parse une phrase québécoise naturelle libre vers un AST LMH-Cosmos certifié Ring-0.
    Par défaut, le contexte est une référence anaphorique ouverte '?k_ctx' (zéro
    remplissage silencieux par une constante locale inventée).
    """
    norm = normalize_qc(raw_text)
    if norm.status == "AMBIGUOUS_INPUT":
        return NaturalParseResult(
            status="AMBIGUOUS_INPUT",
            ast=None,
            normalization=norm,
            out_of_core=OutOfCore(
                category=OutOfCoreCategory.AMBIGUOUS_INPUT,
                reason="; ".join(a.reason for a in norm.ambiguous_tokens),
                raw_text=raw_text,
            ),
        )

    ooc = detect_out_of_core(raw_text) or detect_out_of_core(norm.normalized_text)
    if ooc is not None:
        return NaturalParseResult(
            status="OUT_OF_CORE",
            ast=None,
            normalization=norm,
            out_of_core=ooc,
        )

    ctx = Const(ctx_name, Sort.K)
    t0 = Const(t_now, Sort.T)
    t1 = Const(t_next, Sort.T)
    notes: List[str] = []

    try:
        ast, tc_t = _parse_top(norm.normalized_text, ctx, t0, t1, notes)
    except ValueError as exc:
        return NaturalParseResult(
            status="PARSE_ERROR",
            ast=None,
            normalization=norm,
            error_message=str(exc),
            notes=tuple(notes),
        )

    tc = type_check(ast, t_c=tc_t)
    if isinstance(tc, TypeErrorLMH):
        return NaturalParseResult(
            status="TYPE_ERROR",
            ast=ast,
            normalization=norm,
            type_error=tc,
            error_message=f"[{tc.code.value}] {tc.message}",
            notes=tuple(notes),
        )

    return NaturalParseResult(
        status="OK",
        ast=ast,
        normalization=norm,
        notes=tuple(notes),
    )


def _parse_top(text: str, ctx: Const, t0: Const, t1: Const, notes: List[str]) -> Tuple[ASTNode, Const]:
    s = text.strip()
    is_q = s.endswith("?")
    s_clean = _strip_punct(s)
    low = s_clean.lower()

    je, tu = Const("je", Sort.A), Const("tu", Sort.A)

    # 1. Performatif racine : "J'te promets que ..." / "Je te jure que ..."
    m = re.match(r"^(?:j'te|je te)\s+(promets|promet|jure|gage)\s+que\s+(.+)$", s_clean, re.IGNORECASE)
    if m:
        verb, rest = m.group(1).lower(), m.group(2).strip()
        kind = PerfKind.SERMENT if verb == "jure" else (PerfKind.GAGE if verb == "gage" else PerfKind.PROMESSE)
        body = _parse_clause(rest, ctx, t0, t1, notes, default_time=t1, default_agent=je)
        return Utterance(Force.PERFORM, body, je, tu, ctx, t0, kind), t0

    # 2. Question racine avec morphème "-tu" : "Tu penses-tu (vraiment) que ..." / "Tu viens-tu ..."
    m = re.match(r"^tu\s+(penses|crois)-tu(\s+vraiment)?\s+que\s+(.+)$", s_clean, re.IGNORECASE)
    if m:
        has_vraiment = bool(m.group(2))
        rest = m.group(3).strip()
        use_t = t1 if "depuis que" in rest.lower() else t0
        inner = _parse_clause(rest, ctx, t0, t1, notes, default_time=use_t, default_agent=tu)
        belief: Formula = Believe(tu, inner)
        if has_vraiment:
            belief = Emph(belief)
        return Utterance(Force.QUEST, belief, je, tu, ctx, use_t), use_t

    m = re.match(r"^tu\s+viens-tu\s+ou\s+tu\s+viens?\s+pu$", s_clean, re.IGNORECASE)
    if m:
        ev = EventPred("Venir", (tu,), ctx, (t0,))
        return Utterance(Force.QUEST, Or(ev, Not(ev)), je, tu, ctx, t0), t0

    m = re.match(r"^tu\s+viens-tu$", s_clean, re.IGNORECASE)
    if m:
        return Utterance(Force.QUEST, EventPred("Venir", (tu,), ctx, (t0,)), je, tu, ctx, t0), t0

    # 3. Impératif racine : "Ferme la porte" / "Ouvre la porte"
    m = re.match(r"^(ferme|ouvre)\s+(?:la|le|l')\s*(\w+)$", s_clean, re.IGNORECASE)
    if m:
        pname = "Fermer" if m.group(1).lower() == "ferme" else "Ouvrir"
        obj = Const(m.group(2).lower(), Sort.E)
        return Utterance(Force.IMP, EventPred(pname, (tu, obj), ctx, (t1,)), je, tu, ctx, t0), t0

    # 4. Conditionnelle indicative : "Si <A>, <B>"
    m = re.match(r"^si\s+([^,]+),\s*(.+)$", s_clean, re.IGNORECASE)
    if m:
        left = _parse_clause(m.group(1).strip(), ctx, t0, t1, notes, default_time=t0, default_agent=tu)
        right = _parse_clause(m.group(2).strip(), ctx, t0, t1, notes, default_time=t0, default_agent=je)
        return Implies(left, right), t0

    # 5. Formule générale (ou question libre si '?')
    body = _parse_clause(s_clean, ctx, t0, t1, notes, default_time=t0, default_agent=je)
    if is_q:
        return Utterance(Force.QUEST, body, je, tu, ctx, t0), t0
    return body, t0


def _project_graded_recursive(phi: Formula, notes: List[str], reason: str = "T22") -> Formula:
    """
    v4.2.2 : Projette récursivement tout GradedPred ou Hedge non enveloppé dans
    ThresholdProj(node, tau_eff) où tau_eff est le degré effectif Zadeh du nœud
    (évite le contresens 'un peu fatigué' 0.22 >= 0.70 et gère And/Mais/Depuis).
    """
    match phi:
        case ThresholdProj(_, _):
            return phi
        case GradedPred() | Hedge():
            eff = effective_degree(phi)
            tau = round(eff[1], 4) if eff else 0.50
            notes.append(f"{reason}: prédicat gradué projeté dynamiquement via ThresholdProj(tau={tau:.4f})")
            return ThresholdProj(phi, tau)
        case And(l, r):
            return And(_project_graded_recursive(l, notes, reason), _project_graded_recursive(r, notes, reason))
        case Or(l, r):
            return Or(_project_graded_recursive(l, notes, reason), _project_graded_recursive(r, notes, reason))
        case Implies(l, r):
            return Implies(_project_graded_recursive(l, notes, reason), _project_graded_recursive(r, notes, reason))
        case Mais(l, r):
            return Mais(_project_graded_recursive(l, notes, reason), _project_graded_recursive(r, notes, reason))
        case Not(b):
            return Not(_project_graded_recursive(b, notes, reason))
        case Box(m, b):
            return Box(m, _project_graded_recursive(b, notes, reason))
        case Diamond(m, b):
            return Diamond(m, _project_graded_recursive(b, notes, reason))
        case Emph(b):
            return Emph(_project_graded_recursive(b, notes, reason))
        case Depuis(s, d, ta):
            return Depuis(_project_graded_recursive(s, notes, reason), _project_graded_recursive(d, notes, reason), ta)
        case Until(s, j, ta):
            return Until(_project_graded_recursive(s, notes, reason), _project_graded_recursive(j, notes, reason), ta)
        case Changement(b, a, t1, t2):
            return Changement(_project_graded_recursive(b, notes, reason), _project_graded_recursive(a, notes, reason), t1, t2)
        case Tension(l, r, t):
            return Tension(_project_graded_recursive(l, notes, reason), _project_graded_recursive(r, notes, reason), t)
    return phi


def _parse_clause(
    s: str,
    ctx: Const,
    t0: Const,
    t1: Const,
    notes: List[str],
    default_time: Const,
    default_agent: Const,
) -> Formula:
    s = s.strip().rstrip(",;.")
    low = s.lower()

    # 1. Conjonction "pis" / ", et " (priorité basse : coupe avant "mais là" interne)
    m = re.search(r",\s*pis\s+", low)
    if m:
        l_str, r_str = s[:m.start()].strip(), s[m.end():].strip()
        return And(
            _parse_clause(l_str, ctx, t0, t1, notes, default_time=default_time, default_agent=default_agent),
            _parse_clause(r_str, ctx, t0, t1, notes, default_time=default_time, default_agent=default_agent),
        )

    # 2. Changement diachronique : "<avant au passé>,? mais là <après au présent>"
    m = re.search(r",?\s*mais\s+l[àa]\s+", low)
    if m:
        b_str, a_str = s[:m.start()].strip(), s[m.end():].strip()
        before = _parse_clause(b_str, ctx, t0, t1, notes, default_time=t0, default_agent=default_agent)
        after = _parse_clause(a_str, ctx, t0, t1, notes, default_time=t1, default_agent=default_agent)
        return Changement(before, after, t0, t1)

    # 3. Contraste synchrone : "<A>, mais <B>" (ou " mais " hors "mais là")
    m = re.search(r",\s*mais\s+|\s+mais\s+", low)
    if m:
        l_str, r_str = s[:m.start()].strip(), s[m.end():].strip()
        return Mais(
            _parse_clause(l_str, ctx, t0, t1, notes, default_time=default_time, default_agent=default_agent),
            _parse_clause(r_str, ctx, t0, t1, notes, default_time=default_time, default_agent=default_agent),
        )

    # 4. Until : "<sustained> jusqu'à temps que <jusqua>"
    m = re.search(r"\s+jusqu'[àa]\s+temps\s+que\s+", low)
    if m:
        sus_str, jus_str = s[:m.start()].strip(), s[m.end():].strip()
        sus = _parse_clause(sus_str, ctx, t0, t1, notes, default_time=t0, default_agent=default_agent)
        jus = _parse_clause(jus_str, ctx, t0, t1, notes, default_time=t1, default_agent=default_agent)
        return Until(sus, jus, t1)

    # 5. Attitudes épistémiques / doxastiques AVANT Depuis pour préserver la portée :
    #    "je crois que (t'es à moitié fatigué depuis que ...)"
    m = re.match(r"^(je|tu|il|elle|alix)\s+(pense|penses|crois|croit|sais|sait)\s+que\s+(.+)$", s, re.IGNORECASE)
    if m:
        ag = _mk_agent(m.group(1))
        verb = m.group(2).lower()
        rest = m.group(3).strip()
        inner = _parse_clause(rest, ctx, t0, t1, notes, default_time=default_time, default_agent=ag)
        if verb in ("sais", "sait"):
            inner = _project_graded_recursive(inner, notes, reason="T22")
            return Know(ag, inner)
        return Believe(ag, inner)

    # "je te dise que φ" -> acte communicatif NON-FACTIF Inform(je, tu, φ) (JAMAIS Know_S5 !)
    m = re.match(r"^je\s+te\s+dise\s+que\s+(.+)$", s, re.IGNORECASE)
    if m:
        inner = _parse_clause(m.group(1).strip(), ctx, t0, t1, notes, default_time=default_time, default_agent=Const("je", Sort.A))
        return Inform(Const("je", Sort.A), Const("tu", Sort.A), inner, ctx, default_time)

    # 6. Depuis : "<sustained> depuis que <depuis>"
    m = re.search(r"\s+depuis\s+que\s+", low)
    if m:
        sus_str, dep_str = s[:m.start()].strip(), s[m.end():].strip()
        sus = _parse_clause(sus_str, ctx, t0, t1, notes, default_time=t1, default_agent=default_agent)
        dep = _parse_clause(dep_str, ctx, t0, t1, notes, default_time=t0, default_agent=default_agent)
        return Depuis(sus, dep, t0)

    # 7. Probabilité : "(dans ce contexte-là)? y'a <N> chances sur dix que <body>"
    m = re.match(
        r"^(?:dans\s+ce\s+contexte(?:-l[àa])?\s*,?\s*)?y'a\s+(\w+)\s+chances?\s+sur\s+(?:dix|10)\s+que\s+(.+)$",
        s, re.IGNORECASE,
    )
    if m:
        n_word, rest = m.group(1).lower(), m.group(2).strip()
        if n_word not in _CHANCES_MAP:
            raise ValueError(f"Nombre de chances non reconnu : {n_word!r}")
        p = round(_CHANCES_MAP[n_word] / 10.0, 1)
        body = _parse_clause(rest, ctx, t0, t1, notes, default_time=default_time, default_agent=default_agent)
        body = _project_graded_recursive(body, notes, reason="T25")
        return Prob(body, ctx, p)

    # 8. Modalités déontiques : "T'es pogné pour <action>", "faut que <clause>"
    m = re.match(r"^(?:t'es|tu es|je suis|j'suis|il est)\s+pogn[ée]\s+pour\s+(.+)$", s, re.IGNORECASE)
    if m:
        subj = Const("je", Sort.A) if low.startswith(("je", "j'")) else (Const("tu", Sort.A) if low.startswith(("t'", "tu")) else Const("lui", Sort.A))
        rest = m.group(1).strip()
        inner = _parse_infinitive_or_clause(rest, subj, ctx, t0, t1, notes, default_time)
        return Box(Modal.CONTRAINTE, inner)

    m = re.match(r"^(?:il\s+)?faut\s+que\s+(.+)$", s, re.IGNORECASE)
    if m:
        rest = m.group(1).strip()
        inner = _parse_clause(rest, ctx, t0, t1, notes, default_time=default_time, default_agent=default_agent)
        return Box(Modal.OBLIGATION, inner)

    # 9. Tension anaphorique : "ça tiraille entre les deux" -> RefProp(?phi), RefProp(?psi) (ZÉRO prédicat inventé !)
    if re.match(r"^ça\s+tiraille\s+entre\s+les\s+deux$", low):
        return Tension(
            RefProp("?phi", ctx, default_time),
            RefProp("?psi", ctx, default_time),
            default_time,
        )

    # 10. Atomiques naturels (états, négations "pu"/"pas", hedges, événements)
    return _parse_atomic_natural(s, ctx, default_time, t0, t1, default_agent, notes)


def _parse_infinitive_or_clause(
    rest: str,
    subj: Const,
    ctx: Const,
    t0: Const,
    t1: Const,
    notes: List[str],
    default_time: Const,
) -> Formula:
    low = rest.lower().strip()
    if low == "rester":
        return Not(EventPred("Partir", (subj,), ctx, (default_time,)))
    if low == "partir":
        return EventPred("Partir", (subj,), ctx, (default_time,))
    if low == "venir":
        return EventPred("Venir", (subj,), ctx, (default_time,))
    m = re.match(r"^d[ée]pendre\s+de\s+(\w+)\s+pour\s+(?:ton|mon|son)\s+(\w+)$", low)
    if m:
        other = _mk_agent(m.group(1))
        res = Const(m.group(2), Sort.F)
        return StatePred("Dependance", (subj, other, res), Intensity.NEUTRE, ctx, default_time)
    return _parse_clause(rest, ctx, t0, t1, notes, default_time=default_time, default_agent=subj)


def _parse_atomic_natural(
    s: str,
    ctx: Const,
    t: Const,
    t0: Const,
    t1: Const,
    default_agent: Const,
    notes: List[str],
) -> Formula:
    low = s.lower().strip()

    # Transition impersonnelle "ça change" -> Transition(?ca, ctx, t0, t1) (ZÉRO sujet je / verbe Creer inventé !)
    if low in ("ça change", "ca change"):
        return Transition(Const("?ca", Sort.E), ctx, t0, t1)

    # "je vais te protéger" / "je te protège"
    m = re.match(r"^(je|tu)\s+(?:vais\s+te|vas\s+me|te|me)\s+prot[ée]g(?:er|e)$", low)
    if m:
        ag = _mk_agent(m.group(1))
        other = Const("tu", Sort.A) if ag.name == "je" else Const("je", Sort.A)
        return EventPred("Proteger", (ag, other), ctx, (t,))

    # Extraction sujet naturel : "j'ai", "j'avais", "tu vas avoir", "t'es", "je suis", "je sois", "il ment"
    subj = default_agent
    body = low
    negated = False

    m_subj = re.match(
        r"^(j'ai|j'avais|tu as|tu vas avoir|t'as|je suis|j'suis|je sois|t'es|tu es|il est|elle est|il|elle|je|tu)\s+(.+)$",
        low,
    )
    if m_subj:
        lead, body = m_subj.group(1), m_subj.group(2).strip()
        if lead.startswith(("j'", "je")):
            subj = Const("je", Sort.A)
        elif lead.startswith(("t'", "tu")):
            subj = Const("tu", Sort.A)
        elif lead.startswith("il"):
            subj = Const("lui", Sort.A)
        elif lead.startswith("elle"):
            subj = Const("elle", Sort.A)

    # Négation québécoise : "pu" / "pas" (sans avaler le hedge "pas mal" !)
    if body.startswith("pu "):
        negated = True
        body = body[3:].strip()
    elif body.startswith("pas ") and not body.startswith("pas mal "):
        negated = True
        body = body[4:].strip()

    # Détection d'un Hedge québécois éventuel
    hedge_op: Optional[HedgeOp] = None
    for hw, hop in _HEDGE_WORDS:
        if body.startswith(hw + " "):
            hedge_op = hop
            body = body[len(hw) + 1:].strip()
            break

    # Mapping vers prédicat du noyau
    atom: Optional[Formula] = None
    if body in ("la chienne",):
        # Préserve TOUJOURS la base FORTE de "la chienne" (un peu la chienne = Hedge(UN_PEU, Peur(FORTE)))
        atom = StatePred("Peur", (subj,), Intensity.FORTE, ctx, t)
    elif body in ("peur",):
        atom = StatePred("Peur", (subj,), Intensity.NEUTRE, ctx, t)
    elif body in ("calme",):
        atom = StatePred("Calme", (subj,), Intensity.NEUTRE, ctx, t)
    elif body in ("fatigué", "fatigue", "brûlé", "brule"):
        if hedge_op is not None:
            atom = GradedPred("Fatigue", (subj,), "fatigue", 0.50, ctx, t)
        else:
            inten = Intensity.FORTE if body in ("brûlé", "brule") else Intensity.NEUTRE
            atom = StatePred("Fatigue", (subj,), inten, ctx, t)
    elif body in ("faim",):
        atom = StatePred("Faim", (subj,), Intensity.NEUTRE, ctx, t)
    elif body in ("fâché", "fache", "en colère", "en colere"):
        atom = StatePred("Colere", (subj,), Intensity.NEUTRE, ctx, t)
    elif body in ("triste",):
        atom = StatePred("Tristesse", (subj,), Intensity.NEUTRE, ctx, t)
    elif body in ("content", "heureux"):
        atom = StatePred("Joie", (subj,), Intensity.NEUTRE, ctx, t)
    elif body in ("seul", "seule"):
        atom = StatePred("Solitude", (subj,), Intensity.NEUTRE, ctx, t)
    elif body in ("ment", "mens"):
        atom = StatePred("Mensonge", (subj,), Intensity.NEUTRE, ctx, t)
    elif body in ("vient", "viens"):
        atom = EventPred("Venir", (subj,), ctx, (t,))
    elif body in ("part", "pars"):
        atom = EventPred("Partir", (subj,), ctx, (t,))

    if atom is None:
        raise ValueError(f"Expression naturelle non reconnue dans le noyau : {s!r}")

    if hedge_op is not None:
        atom = Hedge(hedge_op, atom)
    if negated:
        atom = Not(atom)
    return atom
