# -*- coding: utf-8 -*-
"""
lmh_cosmos/wire.py — Protocole de Transport Universel LMH-Wire (Bijectif 100 %)
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Sérialisation compacte, neutre et indépendante d'Alix pour l'échange AST ⟷ Machine/IA :
  - to_wire(node)   -> chaîne JSON canonique compacte (zéro espace superflu, ordre déterministe)
  - from_wire(data) -> ASTNode strictement égal (from_wire(to_wire(ast)) == ast)
  - wire_hash(node) -> empreinte SHA-256 canonique (intégrité / vérification inter-systèmes)
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict

from .core import (
    ASTNode, And, Believe, Box, CatPred, Changement, Const, Depuis, Diamond,
    Emph, EventPred, Exists, Forall, Force, Formula, GradedPred, Hedge,
    HedgeOp, Implies, Inform, Intensity, Know, Mais, Modal, Not, Or, PerfKind,
    Prob, RefProp, Sort, StatePred, Tension, Term, ThresholdProj, Transition,
    Until, Utterance, Var,
)

WIRE_VERSION = "LMH-WIRE/4.0"


def _enc_term(t: Term) -> list:
    if isinstance(t, Var):
        return ["V", t.name, t.sort.value]
    return ["C", t.name, t.sort.value]


def _dec_term(raw: list) -> Term:
    tag, name, s = raw
    sort = Sort(s)
    return Var(name, sort) if tag == "V" else Const(name, sort)


def _enc_node(node: ASTNode) -> list:
    match node:
        case Utterance(force, body, spk, addr, ctx, t, kind):
            return [
                "U", force.value, _enc_node(body), _enc_term(spk),
                _enc_term(addr) if addr is not None else None,
                _enc_term(ctx), _enc_term(t),
                kind.value if kind is not None else None,
            ]
        case StatePred(name, args, inten, ctx, time):
            return ["SP", name, [_enc_term(a) for a in args], inten.value, _enc_term(ctx), _enc_term(time)]
        case EventPred(name, args, ctx, times):
            return ["EP", name, [_enc_term(a) for a in args], _enc_term(ctx), [_enc_term(t) for t in times]]
        case GradedPred(name, args, scale, deg, ctx, time):
            return ["GP", name, [_enc_term(a) for a in args], scale, deg, _enc_term(ctx), _enc_term(time)]
        case CatPred(name, args, thr, ctx, time):
            return ["CP", name, [_enc_term(a) for a in args], thr, _enc_term(ctx), _enc_term(time)]
        case Hedge(op, body):
            return ["HD", op.value, _enc_node(body)]
        case ThresholdProj(body, tau):
            return ["TP", _enc_node(body), tau]
        case Not(body):
            return ["NOT", _enc_node(body)]
        case And(l, r):
            return ["AND", _enc_node(l), _enc_node(r)]
        case Or(l, r):
            return ["OR", _enc_node(l), _enc_node(r)]
        case Implies(l, r):
            return ["IMP", _enc_node(l), _enc_node(r)]
        case Mais(l, r):
            return ["MAIS", _enc_node(l), _enc_node(r)]
        case Box(modal, body):
            return ["BOX", modal.value, _enc_node(body)]
        case Diamond(modal, body):
            return ["DIA", modal.value, _enc_node(body)]
        case Exists(sort, var, body):
            return ["EX", sort.value, var, _enc_node(body)]
        case Forall(sort, var, body):
            return ["FA", sort.value, var, _enc_node(body)]
        case Prob(body, ctx, p):
            return ["PR", _enc_node(body), _enc_term(ctx), p]
        case Tension(l, r, t):
            return ["TN", _enc_node(l), _enc_node(r), _enc_term(t)]
        case Changement(b, a, t1, t2):
            return ["CH", _enc_node(b), _enc_node(a), _enc_term(t1), _enc_term(t2)]
        case Until(s, j, ta):
            return ["UN", _enc_node(s), _enc_node(j), _enc_term(ta)]
        case Depuis(s, d, ta):
            return ["DP", _enc_node(s), _enc_node(d), _enc_term(ta)]
        case Know(a, body):
            return ["K", _enc_term(a), _enc_node(body)]
        case Believe(a, body):
            return ["B", _enc_term(a), _enc_node(body)]
        case Inform(s, r, body, ctx, time):
            return ["INF", _enc_term(s), _enc_term(r), _enc_node(body), _enc_term(ctx), _enc_term(time)]
        case RefProp(name, ctx, time):
            return ["REF", name, _enc_term(ctx), _enc_term(time)]
        case Transition(target, ctx, t1, t2):
            return ["TR", _enc_term(target), _enc_term(ctx), _enc_term(t1), _enc_term(t2)]
        case Emph(body):
            return ["EM", _enc_node(body)]
    raise ValueError(f"Type AST inconnu pour LMH-Wire : {type(node).__name__}")


def _dec_node(raw: list) -> ASTNode:
    tag = raw[0]
    if tag == "U":
        _, fv, body, spk, addr, ctx, t, kv = raw
        return Utterance(
            force=Force(fv),
            body=_dec_node(body),  # type: ignore[arg-type]
            speaker=_dec_term(spk),
            addressee=_dec_term(addr) if addr is not None else None,
            ctx=_dec_term(ctx),    # type: ignore[arg-type]
            t=_dec_term(t),        # type: ignore[arg-type]
            kind=PerfKind(kv) if kv is not None else None,
        )
    if tag == "SP":
        _, name, args, iv, ctx, time = raw
        return StatePred(name, tuple(_dec_term(a) for a in args), Intensity(iv), _dec_term(ctx), _dec_term(time))  # type: ignore[arg-type]
    if tag == "EP":
        _, name, args, ctx, times = raw
        return EventPred(name, tuple(_dec_term(a) for a in args), _dec_term(ctx), tuple(_dec_term(t) for t in times))  # type: ignore[arg-type]
    if tag == "GP":
        _, name, args, scale, deg, ctx, time = raw
        return GradedPred(name, tuple(_dec_term(a) for a in args), scale, float(deg), _dec_term(ctx), _dec_term(time))  # type: ignore[arg-type]
    if tag == "CP":
        _, name, args, thr, ctx, time = raw
        return CatPred(name, tuple(_dec_term(a) for a in args), thr, _dec_term(ctx), _dec_term(time))  # type: ignore[arg-type]
    if tag == "HD":
        return Hedge(HedgeOp(raw[1]), _dec_node(raw[2]))  # type: ignore[arg-type]
    if tag == "TP":
        return ThresholdProj(_dec_node(raw[1]), float(raw[2]))  # type: ignore[arg-type]
    if tag == "NOT":
        return Not(_dec_node(raw[1]))  # type: ignore[arg-type]
    if tag == "AND":
        return And(_dec_node(raw[1]), _dec_node(raw[2]))  # type: ignore[arg-type]
    if tag == "OR":
        return Or(_dec_node(raw[1]), _dec_node(raw[2]))  # type: ignore[arg-type]
    if tag == "IMP":
        return Implies(_dec_node(raw[1]), _dec_node(raw[2]))  # type: ignore[arg-type]
    if tag == "MAIS":
        return Mais(_dec_node(raw[1]), _dec_node(raw[2]))  # type: ignore[arg-type]
    if tag == "BOX":
        return Box(Modal(raw[1]), _dec_node(raw[2]))  # type: ignore[arg-type]
    if tag == "DIA":
        return Diamond(Modal(raw[1]), _dec_node(raw[2]))  # type: ignore[arg-type]
    if tag == "EX":
        return Exists(Sort(raw[1]), raw[2], _dec_node(raw[3]))  # type: ignore[arg-type]
    if tag == "FA":
        return Forall(Sort(raw[1]), raw[2], _dec_node(raw[3]))  # type: ignore[arg-type]
    if tag == "PR":
        return Prob(_dec_node(raw[1]), _dec_term(raw[2]), float(raw[3]))  # type: ignore[arg-type]
    if tag == "TN":
        return Tension(_dec_node(raw[1]), _dec_node(raw[2]), _dec_term(raw[3]))  # type: ignore[arg-type]
    if tag == "CH":
        return Changement(_dec_node(raw[1]), _dec_node(raw[2]), _dec_term(raw[3]), _dec_term(raw[4]))  # type: ignore[arg-type]
    if tag == "UN":
        return Until(_dec_node(raw[1]), _dec_node(raw[2]), _dec_term(raw[3]))  # type: ignore[arg-type]
    if tag == "DP":
        return Depuis(_dec_node(raw[1]), _dec_node(raw[2]), _dec_term(raw[3]))  # type: ignore[arg-type]
    if tag == "K":
        return Know(_dec_term(raw[1]), _dec_node(raw[2]))  # type: ignore[arg-type]
    if tag == "B":
        return Believe(_dec_term(raw[1]), _dec_node(raw[2]))  # type: ignore[arg-type]
    if tag == "INF":
        return Inform(_dec_term(raw[1]), _dec_term(raw[2]), _dec_node(raw[3]), _dec_term(raw[4]), _dec_term(raw[5]))  # type: ignore[arg-type]
    if tag == "REF":
        return RefProp(raw[1], _dec_term(raw[2]), _dec_term(raw[3]))  # type: ignore[arg-type]
    if tag == "TR":
        return Transition(_dec_term(raw[1]), _dec_term(raw[2]), _dec_term(raw[3]), _dec_term(raw[4]))  # type: ignore[arg-type]
    if tag == "EM":
        return Emph(_dec_node(raw[1]))  # type: ignore[arg-type]
    raise ValueError(f"Tag LMH-Wire inconnu : {tag!r}")


def to_wire(node: ASTNode) -> str:
    """Sérialise un AST LMH-Cosmos en chaîne LMH-Wire compacte et canonique."""
    payload: Dict[str, Any] = {"v": WIRE_VERSION, "ast": _enc_node(node)}
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def from_wire(wire_str: str) -> ASTNode:
    """Désérialise une chaîne LMH-Wire en ASTNode exact (bijection certifiée)."""
    obj = json.loads(wire_str)
    if obj.get("v") != WIRE_VERSION:
        raise ValueError(f"Version LMH-Wire incompatible : {obj.get('v')!r} != {WIRE_VERSION!r}")
    return _dec_node(obj["ast"])


def wire_hash(node: ASTNode) -> str:
    """Empreinte SHA-256 canonique (16 hex) de l'AST sérialisé."""
    return hashlib.sha256(to_wire(node).encode("utf-8")).hexdigest()[:16]
