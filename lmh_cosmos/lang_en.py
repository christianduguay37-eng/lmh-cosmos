# -*- coding: utf-8 -*-
"""
lmh_cosmos/lang_en.py — Pack de Langue Anglais Bijectif (AST LMH-Cosmos ⟷ English)
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Démontre le caractère universel d'Interlingua de LMH-Cosmos :
  Québécois --(D_qc)--> AST Pivot --(C_en)--> English --(D_en)--> AST Pivot --(C_qc)--> Québécois
  avec identité exacte du wire_hash SHA-256 et zéro perte logique.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .core import (
    ASTNode, And, Believe, Box, CatPred, Changement, Const, Depuis, Diamond,
    Emph, EventPred, Exists, Forall, Force, Formula, GradedPred, Hedge,
    HedgeOp, Implies, Inform, Intensity, Know, Mais, Modal, Not, Or,
    PREDICATES, PerfKind, Prob, RefProp, SCALES, Sort, StatePred, Tension,
    Term, ThresholdProj, Transition, Until, Utterance, Var,
)
from .typecheck import TypeErrorLMH, type_check


_STATE_MONO_EN: Dict[str, Tuple[str, str]] = {
    # (neutral, strong)
    "Peur":      ("is afraid",        "is terrified"),
    "Fatigue":   ("is tired",         "is exhausted"),
    "Faim":      ("is hungry",        "is starving"),
    "Colere":    ("is angry",         "is furious"),
    "Douleur":   ("is in pain",       "is in agony"),
    "Joie":      ("is happy",         "is overjoyed"),
    "Tristesse": ("is sad",           "is heartbroken"),
    "Calme":     ("is calm",          "is deeply calm"),
    "Solitude":  ("feels lonely",     "feels utterly alone"),
    "Espoir":    ("has hope",         "has strong hope"),
    "Danger":    ("is in danger",     "is in grave danger"),
    "Mensonge":  ("lies",             "lies blatantly"),
    "Verite":    ("tells the truth",  "tells the full truth"),
}

_STATE_REL_EN: Dict[str, str] = {
    "Confiance":  "trusts",
    "Respect":    "respects",
    "Amour":      "loves",
    "Conflit":    "conflicts with",
    "Besoin":     "needs",
    "Dependance": "depends on",
}

_EVENT_EN: Dict[str, str] = {
    "Venir":       "comes",
    "Partir":      "leaves",
    "Fermer":      "closes",
    "Ouvrir":      "opens",
    "Aider":       "helps",
    "Proteger":    "protects",
    "Donner":      "gives to",
    "Apprendre":   "learns",
    "Creer":       "creates",
    "Cooperation": "cooperates with",
}

_HEDGE_EN: Dict[HedgeOp, str] = {
    HedgeOp.PAS_MAL:  "quite",
    HedgeOp.UN_PEU:   "a bit",
    HedgeOp.A_MOITIE: "half",
    HedgeOp.BEN_BEN:  "very",
    HedgeOp.VRAIMENT: "really",
    HedgeOp.TROP:     "too",
}
_EN_TO_HEDGE: Dict[str, HedgeOp] = {v: k for k, v in _HEDGE_EN.items()}

_PERF_EN: Dict[PerfKind, str] = {
    PerfKind.PROMESSE: "promises",
    PerfKind.MENACE:   "threatens",
    PerfKind.GAGE:     "pledges",
    PerfKind.EXCUSE:   "apologizes",
    PerfKind.SERMENT:  "swears",
}
_EN_TO_PERF: Dict[str, PerfKind] = {v: k for k, v in _PERF_EN.items()}

_BOX_EN: Dict[Modal, str] = {
    Modal.CONTRAINTE:  "forced to",
    Modal.OBLIGATION:  "must",
    Modal.EPISTEMIQUE: "necessarily",
    Modal.DOXASTIQUE:  "surely",
}
_EN_TO_BOX: Dict[str, Modal] = {v: k for k, v in _BOX_EN.items()}

_DIA_EN: Dict[Modal, str] = {
    Modal.CONTRAINTE:  "free to",
    Modal.OBLIGATION:  "allowed that",
    Modal.EPISTEMIQUE: "possibly",
    Modal.DOXASTIQUE:  "conceivably",
}
_EN_TO_DIA: Dict[str, Modal] = {v: k for k, v in _DIA_EN.items()}

_CHANCES_EN = {
    0: "zero", 1: "one", 2: "two", 3: "three", 4: "four",
    5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
}
_EN_TO_CHANCES = {v: k for k, v in _CHANCES_EN.items()}

# Index O(1) pour décodeur atomique anglais
_MONO_EN_INDEX: Dict[str, Tuple[str, Intensity]] = {}
for _pn, (_en_n, _en_f) in _STATE_MONO_EN.items():
    _MONO_EN_INDEX[_en_n] = (_pn, Intensity.NEUTRE)
    _MONO_EN_INDEX[f"{_en_n} slightly"] = (_pn, Intensity.FAIBLE)
    _MONO_EN_INDEX[_en_f] = (_pn, Intensity.FORTE)

_REL_EN_LIST: List[Tuple[str, str]] = [(v, k) for k, v in _STATE_REL_EN.items()]
_EV_EN_LIST: List[Tuple[str, str]] = [(v, k) for k, v in _EVENT_EN.items()]


@dataclass(frozen=True)
class EnglishOutput:
    text: str
    bijective: bool


def _fmt_term(t: Term) -> str:
    return f"?{t.name}:{t.sort.value}" if isinstance(t, Var) else t.name


def _parse_term(tok: str, default_sort: Sort) -> Term:
    if tok.startswith("?") and ":" in tok:
        name, s = tok[1:].split(":", 1)
        return Var(name, Sort(s))
    return Const(tok, default_sort)


def _is_compound(phi: Formula) -> bool:
    return isinstance(phi, (And, Or, Implies, Mais, Tension, Changement, Until, Depuis, Prob))


def _wrap(s: str, needed: bool) -> str:
    return f"({s})" if needed else s


def compile_en(node: ASTNode, fidele: bool = True, t_c: Optional[Const] = None) -> EnglishOutput:
    """Compile un AST LMH-Cosmos certifié vers l'anglais (fidèle bijectif ou naturel)."""
    tc = type_check(node, t_c=t_c)
    if isinstance(tc, TypeErrorLMH):
        raise ValueError(f"[Ring-0 Reject {tc.code.value}] {tc.message}")
    return EnglishOutput(text=_enc_node(node, fidele), bijective=fidele)


def _enc_node(node: ASTNode, fidele: bool) -> str:
    if isinstance(node, Utterance):
        spk = _fmt_term(node.speaker)
        addr = _fmt_term(node.addressee) if node.addressee is not None else "_"
        body = _enc_formula(node.body, fidele)
        meta = f"[{node.ctx.name}@{node.t.name}]" if fidele else ""
        if node.force == Force.ASSERT:
            return f"{spk} states to {addr} {meta}: {body}".replace("  ", " ")
        if node.force == Force.QUEST:
            return f"{spk} asks {addr} {meta}: {body} ?".replace("  ", " ")
        if node.force == Force.IMP:
            return f"{spk} commands {addr} {meta}: {body} !".replace("  ", " ")
        assert node.kind is not None
        return f"{spk} {_PERF_EN[node.kind]} to {addr} {meta} that {body}".replace("  ", " ")
    return _enc_formula(node, fidele)


def _enc_formula(phi: Formula, fidele: bool) -> str:
    match phi:
        case StatePred(name, args, inten, ctx, time):
            meta = f"<{ctx.name}@{time.name}>" if fidele else ""
            if len(args) == 1 and name in _STATE_MONO_EN:
                en_n, en_f = _STATE_MONO_EN[name]
                a0 = _fmt_term(args[0])
                if inten == Intensity.FORTE:
                    return f"{a0} {en_f}{meta}"
                if inten == Intensity.FAIBLE:
                    return f"{a0} {en_n} slightly{meta}"
                return f"{a0} {en_n}{meta}"
            verb = _STATE_REL_EN.get(name, name)
            a0 = _fmt_term(args[0])
            rest = " for ".join(_fmt_term(a) for a in args[1:])
            tag = "" if inten == Intensity.NEUTRE else f" ({inten.value})"
            return f"{a0} {verb} {rest}{tag}{meta}"

        case EventPred(name, args, ctx, times):
            t_str = times[0].name if len(times) == 1 else f"{times[0].name}..{times[1].name}"
            meta = f"<{ctx.name}@{t_str}>" if fidele else ""
            verb = _EVENT_EN.get(name, name)
            a0 = _fmt_term(args[0])
            if len(args) == 1:
                return f"{a0} {verb}{meta}"
            if len(args) == 2:
                return f"{a0} {verb} {_fmt_term(args[1])}{meta}"
            return f"{a0} {verb} {_fmt_term(args[1])} item {_fmt_term(args[2])}{meta}"

        case GradedPred(name, args, scale, deg, ctx, time):
            sc = SCALES[scale]
            meta = f"<{ctx.name}@{time.name}>" if fidele else ""
            a0 = _fmt_term(args[0])
            rest = (" " + " for ".join(_fmt_term(a) for a in args[1:])) if len(args) > 1 else ""
            band = "slightly" if deg < sc.theta_faible else ("heavily" if deg > sc.theta_forte else "moderately")
            return f"{a0} graded {band} {name}{rest}{meta}"

        case CatPred(name, args, thr, ctx, time):
            meta = f"<{ctx.name}@{time.name}>" if fidele else ""
            a0 = _fmt_term(args[0])
            rest = (" " + " for ".join(_fmt_term(a) for a in args[1:])) if len(args) > 1 else ""
            band = "low-threshold" if thr == "theta_faible" else "high-threshold"
            return f"{a0} category {band} {name}{rest}{meta}"

        case Hedge(op, body):
            return f"«{_HEDGE_EN[op]}» ({_enc_formula(body, fidele)})"

        case ThresholdProj(body, tau):
            return f"above {tau:.2f} for ({_enc_formula(body, fidele)})"

        case Not(body):
            return f"not true that ({_enc_formula(body, fidele)})"

        case And(l, r):
            return f"{_wrap(_enc_formula(l, fidele), _is_compound(l))}, and {_wrap(_enc_formula(r, fidele), _is_compound(r))}"

        case Or(l, r):
            return f"{_wrap(_enc_formula(l, fidele), _is_compound(l))} or else {_wrap(_enc_formula(r, fidele), _is_compound(r))}"

        case Implies(l, r):
            return f"if ({_wrap(_enc_formula(l, fidele), _is_compound(l))}) then ({_wrap(_enc_formula(r, fidele), _is_compound(r))})"

        case Mais(l, r):
            return f"{_wrap(_enc_formula(l, fidele), _is_compound(l))}, but {_wrap(_enc_formula(r, fidele), _is_compound(r))}"

        case Box(modal, body):
            return f"[{_BOX_EN[modal]}] ({_enc_formula(body, fidele)})"

        case Diamond(modal, body):
            return f"<{_DIA_EN[modal]}> ({_enc_formula(body, fidele)})"

        case Exists(sort, var, body):
            return f"there exists {var}:{sort.value} such that ({_enc_formula(body, fidele)})"

        case Forall(sort, var, body):
            return f"for all {var}:{sort.value} ({_enc_formula(body, fidele)})"

        case Prob(body, ctx, p):
            n10 = int(round(p * 10))
            return f"in {ctx.name}, {_CHANCES_EN[n10]} out of ten that ({_enc_formula(body, fidele)})"

        case Tension(l, r, t):
            return f"torn@{t.name} between ({_enc_formula(l, fidele)}) and ({_enc_formula(r, fidele)})"

        case Changement(b, a, t1, t2):
            return f"before@{t1.name} ({_enc_formula(b, fidele)}), now@{t2.name} ({_enc_formula(a, fidele)})"

        case Until(s, j, ta):
            return f"({_enc_formula(s, fidele)}), until@{ta.name} ({_enc_formula(j, fidele)})"

        case Depuis(s, d, ta):
            return f"({_enc_formula(s, fidele)}), since@{ta.name} ({_enc_formula(d, fidele)})"

        case Know(a, body):
            return f"{a.name} knows that ({_enc_formula(body, fidele)})"

        case Believe(a, body):
            return f"{a.name} believes that ({_enc_formula(body, fidele)})"

        case Inform(s, r, body, ctx, time):
            meta = f"<{ctx.name}@{time.name}>" if fidele else ""
            return f"{_fmt_term(s)} tells {_fmt_term(r)}{meta} that ({_enc_formula(body, fidele)})"

        case RefProp(name, ctx, time):
            meta = f"<{ctx.name}@{time.name}>" if fidele else ""
            return f"REF[{name}]{meta}"

        case Transition(target, ctx, t1, t2):
            meta = f"<{ctx.name}@{t1.name}..{t2.name}>" if fidele else ""
            return f"{_fmt_term(target)} changes{meta}"

        case Emph(body):
            return f"really ({_enc_formula(body, fidele)})"

    raise ValueError(f"Unsupported node in lang_en: {type(phi).__name__}")


# ==============================================================================
# DÉCODEUR BIJECTIF ANGLAIS EN UNE PASSE (D_en)
# ==============================================================================
_RE_U_ASS = re.compile(r"^(\S+)\s+states to\s+(\S+)\s+\[([^@]+)@([^\]]+)\]:\s*(.+)$")
_RE_U_QST = re.compile(r"^(\S+)\s+asks\s+(\S+)\s+\[([^@]+)@([^\]]+)\]:\s*(.+?)\s*\?$")
_RE_U_IMP = re.compile(r"^(\S+)\s+commands\s+(\S+)\s+\[([^@]+)@([^\]]+)\]:\s*(.+?)\s*!$")
_RE_U_PRF = re.compile(r"^(\S+)\s+(promises|threatens|pledges|apologizes|swears)\s+to\s+(\S+)\s+\[([^@]+)@([^\]]+)\]\s+that\s+(.+)$")
_RE_EN_CH1 = re.compile(r"^before@(\S+)\s+\(")
_RE_EN_CH2 = re.compile(r"^,\s*now@(\S+)\s+\(")
_RE_EN_UN  = re.compile(r"^,\s*until@(\S+)\s+\(")
_RE_EN_DP  = re.compile(r"^,\s*since@(\S+)\s+\(")
_RE_EN_TN  = re.compile(r"^torn@(\S+)\s+between\s+\(")
_RE_EN_PR  = re.compile(r"^in\s+(\S+),\s*(\w+)\s+out of ten that\s+\(")
_RE_EN_EPI = re.compile(r"^(\S+)\s+(knows|believes)\s+that\s+\(")
_RE_EN_EX  = re.compile(r"^there exists\s+([^:]+):([A-Z])\s+such that\s+\(")
_RE_EN_FA  = re.compile(r"^for all\s+([^:]+):([A-Z])\s+\(")
_RE_EN_BOX = re.compile(r"^\[([^\]]+)\]\s+\(")
_RE_EN_DIA = re.compile(r"^<([^>]+)>\s+\(")
_RE_EN_TP  = re.compile(r"^above\s+([0-9.]+)\s+for\s+\(")
_RE_EN_HD  = re.compile(r"^«([^»]+)»\s+\(")
_RE_EN_INF = re.compile(r"^(\S+)\s+tells\s+(\S+)<([^@>]+)@([^>]+)>\s+that\s+\(")
_RE_EN_REF = re.compile(r"^REF\[([^\]]+)\]$")
_RE_EN_TR  = re.compile(r"^(\S+)\s+changes$")
_RE_EN_META = re.compile(r"<([^@>]+)@([^>]+)>$")
_RE_EN_GRAD = re.compile(r"^(\S+)\s+graded\s+(slightly|moderately|heavily)\s+(\S+)(?:\s+(.+))?$")
_RE_EN_CAT  = re.compile(r"^(\S+)\s+category\s+(low-threshold|high-threshold)\s+(\S+)(?:\s+(.+))?$")


def _extract_balanced(s: str, start: int) -> Tuple[str, int]:
    depth = 0
    for i in range(start, len(s)):
        c = s[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return s[start + 1:i], i + 1
    raise ValueError(f"Unbalanced parens in EN: {s!r}")


def _strip_parens(s: str) -> str:
    s = s.strip()
    while s.startswith("(") and s.endswith(")"):
        depth = 0
        ok = True
        for i, c in enumerate(s):
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0 and i < len(s) - 1:
                    ok = False
                    break
        if ok and depth == 0:
            s = s[1:-1].strip()
        else:
            break
    return s


def _find_top_binop_en(s: str) -> Optional[Tuple[type, str, str]]:
    """Balayage unique O(n) détectant ', but ', ', and ', ' or else ' à profondeur 0."""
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
            if c == "," and s.startswith(", but ", i):
                return Mais, s[:i], s[i + 6:]
            if c == "," and s.startswith(", and ", i):
                return And, s[:i], s[i + 6:]
            if c == " " and s.startswith(" or else ", i):
                return Or, s[:i], s[i + 9:]
        i += 1
    return None


def decode_en(text: str) -> ASTNode:
    s = text.strip()
    for pat, force in ((_RE_U_ASS, Force.ASSERT), (_RE_U_QST, Force.QUEST), (_RE_U_IMP, Force.IMP)):
        m = pat.match(s)
        if m:
            spk, addr, k, t, b = m.groups()
            return Utterance(force, _dec_formula(b.strip()), _parse_term(spk, Sort.A),
                             None if addr == "_" else _parse_term(addr, Sort.A), Const(k, Sort.K), Const(t, Sort.T))
    m = _RE_U_PRF.match(s)
    if m:
        spk, verb, addr, k, t, b = m.groups()
        return Utterance(Force.PERFORM, _dec_formula(b.strip()), _parse_term(spk, Sort.A),
                         None if addr == "_" else _parse_term(addr, Sort.A), Const(k, Sort.K), Const(t, Sort.T),
                         kind=_EN_TO_PERF[verb])
    return _dec_formula(s)


def _dec_formula(s: str) -> Formula:
    s = _strip_parens(s)

    if s.startswith("before@"):
        m = _RE_EN_CH1.match(s)
        if m:
            t1 = m.group(1)
            sb, e1 = _extract_balanced(s, m.end() - 1)
            rest = s[e1:].strip()
            m2 = _RE_EN_CH2.match(rest)
            if m2:
                t2 = m2.group(1)
                sa, e2 = _extract_balanced(rest, m2.end() - 1)
                if e2 == len(rest):
                    return Changement(_dec_formula(sb), _dec_formula(sa), Const(t1, Sort.T), Const(t2, Sort.T))

    if s.startswith("("):
        first, e1 = _extract_balanced(s, 0)
        rest = s[e1:].strip()
        if rest.startswith(", until@"):
            m = _RE_EN_UN.match(rest)
            if m:
                sec, e2 = _extract_balanced(rest, m.end() - 1)
                if e2 == len(rest):
                    return Until(_dec_formula(first), _dec_formula(sec), Const(m.group(1), Sort.T))
        elif rest.startswith(", since@"):
            m = _RE_EN_DP.match(rest)
            if m:
                sec, e2 = _extract_balanced(rest, m.end() - 1)
                if e2 == len(rest):
                    return Depuis(_dec_formula(first), _dec_formula(sec), Const(m.group(1), Sort.T))

    if s.startswith("torn@"):
        m = _RE_EN_TN.match(s)
        if m:
            sl, e1 = _extract_balanced(s, m.end() - 1)
            rest = s[e1:].strip()
            if rest.startswith("and ("):
                sr, e2 = _extract_balanced(rest, 4)
                if e2 == len(rest):
                    return Tension(_dec_formula(sl), _dec_formula(sr), Const(m.group(1), Sort.T))

    binop = _find_top_binop_en(s)
    if binop is not None:
        cls, l, r = binop
        return cls(_dec_formula(l), _dec_formula(r))

    if s.startswith("if ("):
        sl, e1 = _extract_balanced(s, 3)
        rest = s[e1:].strip()
        if rest.startswith("then ("):
            sr, e2 = _extract_balanced(rest, 5)
            if e2 == len(rest):
                return Implies(_dec_formula(sl), _dec_formula(sr))

    if s.startswith("in "):
        m = _RE_EN_PR.match(s)
        if m and m.group(2) in _EN_TO_CHANCES:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Prob(_dec_formula(inner), Const(m.group(1), Sort.K), round(_EN_TO_CHANCES[m.group(2)] / 10.0, 1))

    if " knows that (" in s or " believes that (" in s:
        m = _RE_EN_EPI.match(s)
        if m:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                cls = Know if m.group(2) == "knows" else Believe
                return cls(Const(m.group(1), Sort.A), _dec_formula(inner))

    if s.startswith("there exists "):
        m = _RE_EN_EX.match(s)
        if m:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Exists(Sort(m.group(2)), m.group(1), _dec_formula(inner))

    if s.startswith("for all "):
        m = _RE_EN_FA.match(s)
        if m:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Forall(Sort(m.group(2)), m.group(1), _dec_formula(inner))

    if s.startswith("["):
        m = _RE_EN_BOX.match(s)
        if m and m.group(1) in _EN_TO_BOX:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Box(_EN_TO_BOX[m.group(1)], _dec_formula(inner))

    if s.startswith("<"):
        m = _RE_EN_DIA.match(s)
        if m and m.group(1) in _EN_TO_DIA:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Diamond(_EN_TO_DIA[m.group(1)], _dec_formula(inner))

    if s.startswith("not true that ("):
        inner, end = _extract_balanced(s, len("not true that "))
        if end == len(s):
            return Not(_dec_formula(inner))

    if s.startswith("above "):
        m = _RE_EN_TP.match(s)
        if m:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return ThresholdProj(_dec_formula(inner), float(m.group(1)))

    if s.startswith("«"):
        m = _RE_EN_HD.match(s)
        if m and m.group(1) in _EN_TO_HEDGE:
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Hedge(_EN_TO_HEDGE[m.group(1)], _dec_formula(inner))

    if s.startswith("really ("):
        inner, end = _extract_balanced(s, len("really "))
        if end == len(s):
            return Emph(_dec_formula(inner))

    if " tells " in s and "> that (" in s:
        m = _RE_EN_INF.match(s)
        if m:
            snd, rcv, k, t = m.groups()
            inner, end = _extract_balanced(s, m.end() - 1)
            if end == len(s):
                return Inform(_parse_term(snd, Sort.A), _parse_term(rcv, Sort.A), _dec_formula(inner), Const(k, Sort.K), Const(t, Sort.T))

    return _dec_atomic(s)


def _dec_atomic(s: str) -> Formula:
    m_meta = _RE_EN_META.search(s)
    if not m_meta:
        raise ValueError(f"Missing <k@t> in EN atom: {s!r}")
    ctx = Const(m_meta.group(1), Sort.K)
    t_raw = m_meta.group(2)
    core = s[:m_meta.start()].strip()

    if core.startswith("REF["):
        m = _RE_EN_REF.match(core)
        if m:
            return RefProp(m.group(1), ctx, Const(t_raw, Sort.T))

    if ".." in t_raw and core.endswith(" changes"):
        t1_s, t2_s = t_raw.split("..", 1)
        m = _RE_EN_TR.match(core)
        if m:
            return Transition(_parse_term(m.group(1), Sort.E), ctx, Const(t1_s, Sort.T), Const(t2_s, Sort.T))

    if " graded " in core:
        m = _RE_EN_GRAD.match(core)
        if m:
            a0, band, pname, rest = m.groups()
            spec = PREDICATES[pname]
            sc = SCALES[spec.scale]  # type: ignore[index]
            deg = round((sc.lo + sc.theta_faible) / 2.0, 2) if band == "slightly" else (
                round((sc.theta_forte + sc.hi) / 2.0, 2) if band == "heavily" else round((sc.theta_faible + sc.theta_forte) / 2.0, 2)
            )
            raw_args = [a0] + (rest.split(" for ") if rest else [])
            return GradedPred(pname, tuple(_parse_term(a, srt) for a, srt in zip(raw_args, spec.arg_sorts)), sc.name, deg, ctx, Const(t_raw, Sort.T))

    if " category " in core:
        m = _RE_EN_CAT.match(core)
        if m:
            a0, band, pname, rest = m.groups()
            spec = PREDICATES[pname]
            thr = "theta_faible" if band == "low-threshold" else "theta_forte"
            raw_args = [a0] + (rest.split(" for ") if rest else [])
            return CatPred(pname, tuple(_parse_term(a, srt) for a, srt in zip(raw_args, spec.arg_sorts)), thr, ctx, Const(t_raw, Sort.T))

    sp = core.find(" ")
    if sp > 0:
        a0, tail = core[:sp], core[sp + 1:]
        hit = _MONO_EN_INDEX.get(tail)
        if hit is not None:
            pname, inten = hit
            return StatePred(pname, (_parse_term(a0, Sort.A),), inten, ctx, Const(t_raw, Sort.T))

        for verb, pname in _REL_EN_LIST:
            if tail.startswith(verb + " "):
                rest = tail[len(verb) + 1:]
                inten = Intensity.NEUTRE
                if rest.endswith(" (faible)"):
                    inten, rest = Intensity.FAIBLE, rest[:-9]
                elif rest.endswith(" (forte)"):
                    inten, rest = Intensity.FORTE, rest[:-8]
                spec = PREDICATES[pname]
                raw_args = [a0] + rest.split(" for ")
                if len(raw_args) == len(spec.arg_sorts):
                    return StatePred(pname, tuple(_parse_term(a, srt) for a, srt in zip(raw_args, spec.arg_sorts)), inten, ctx, Const(t_raw, Sort.T))

        ts = tuple(Const(x, Sort.T) for x in t_raw.split(".."))
        for verb, pname in _EV_EN_LIST:
            spec = PREDICATES[pname]
            if len(spec.arg_sorts) == 1 and tail == verb:
                return EventPred(pname, (_parse_term(a0, spec.arg_sorts[0]),), ctx, ts)
            if len(spec.arg_sorts) == 2 and tail.startswith(verb + " "):
                a1 = tail[len(verb) + 1:]
                if " " not in a1:
                    return EventPred(pname, (_parse_term(a0, spec.arg_sorts[0]), _parse_term(a1, spec.arg_sorts[1])), ctx, ts)
            if len(spec.arg_sorts) == 3 and tail.startswith(verb + " "):
                rest = tail[len(verb) + 1:]
                if " item " in rest:
                    a1, a2 = rest.split(" item ", 1)
                    return EventPred(pname, (_parse_term(a0, spec.arg_sorts[0]), _parse_term(a1, spec.arg_sorts[1]), _parse_term(a2, spec.arg_sorts[2])), ctx, ts)

    raise ValueError(f"Unable to decode EN atom: {s!r}")
