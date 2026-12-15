# -*- coding: utf-8 -*-
"""
lmh_cosmos/cosmos.py — Couche Cosmique Universelle (Strates 0, 1 et 2)
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Mission :
  Déplier tout AST LMH-Cosmos vers un langage mathématique pur compréhensible
  par n'importe quelle intelligence logomate dans le cosmos ne connaissant RIEN
  de la Terre, de la biologie humaine ni du français/québécois.

Strate 0 — Primitives Cosmiques Universelles (zéro référent terrestre) :
  - Logique & ensembles : ⊥, ⊤, ¬, ∧, ∨, →, ∀, ∃, =, ≠, ∈, ⊆
  - Nombres & probabilités : ℝ, [0,1], <, ≤, >, ≥, +, -, ×, Δ, d/dt, P(·|·)
  - Temps & causalité : t₁ < t₂, do(·), □, ◇
  - Thermodynamique & information : V (viabilité), E (énergie), C (capacité),
    R (ressource), U (utilité), H (entropie), I (information mutuelle)

Strate 1 — Ontologie d'un Agent Fini :
  - Agent a : système persistant maintenant V(a,t) > 0 sous budget E(a,t) ∈ [0,1],
    information partielle (K_S5, B_KD45), espace d'actions A_set(a,t),
    crédibilité Cred(b,a,t) ∈ [0,1], canal Signal(a→b,t).

Strate 2 — Décomposition de 29 concepts humains fondamentaux en équations pures :
  - Aucun label humain opaque (Peur, Fatigue, Respect, Promesse...) ne survit
    après expansion cosmique ; vérifié par audit_cosmic_purity().
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from .core import (
    ASTNode, And, Believe, Box, CatPred, Changement, Const, Depuis, Diamond,
    Emph, EventPred, Exists, Forall, Force, Formula, GradedPred, Hedge,
    Implies, Inform, Intensity, Know, Mais, Modal, Not, Or, PREDICATES,
    PerfKind, Prob, RefProp, SCALES, StatePred, Tension, Term, ThresholdProj,
    Transition, Until, Utterance, effective_degree, lift_intensity, times_of,
)


# ==============================================================================
# STRATE 0 & 1 — VOCABULAIRE COSMIQUE AUTORISÉ (BOOTSTRAP UNIVERSEL)
# ==============================================================================
BOOTSTRAP_HEADER = """\
# LMH-COSMOS BOOTSTRAP (STRATES 0-1 — ZERO REFERENT TERRESTRE)
# Logique/Ensembles : ¬ ∧ ∨ → ∀ ∃ = ≠ ∈ ⊆ ⊥ ⊤ □ ◇
# Ordre/Calcul      : < ≤ > ≥ + - × Δ d/dt P(X|Y) ∈ [0,1]
# Temps/Causalité   : t1 < t2, [t1,t2], do(X)
# Agent fini a      : V(a,t)∈[0,1] viabilité (0=dissolution) | E(a,t)∈[0,1] énergie
#                     C(a,t)∈[0,1] capacité | R(r,a,t) flux ressource r
#                     U(a,x)∈[-1,1] utilité | A_set(a,t) espace d'actions
#                     K(a,φ) savoir S5 | B(a,φ) croyance KD45
#                     Signal(a→b,t) | Cred(b,a,t)∈[0,1] | I(a,x,t) info mutuelle
#                     Dist(a,b,t) distance/couplage | Barr(e,t)∈{0,1}
# Axe orthogonal    : ⊕ Qualia_opaque(q_id) := dimension subjective irréductible
#                     (la formule U/V/E est la projection fonctionnelle physique ;
#                     l'axe intérieur biologique n'est jamais écrasé).
"""


# Prédicats portant une dimension subjective / vécue irréductible à la seule projection U/V
QUALIA_PREDICATES = frozenset({
    "Peur", "Fatigue", "Faim", "Colere", "Douleur", "Joie", "Tristesse",
    "Calme", "Solitude", "Espoir", "Amour", "Confiance", "Respect",
})


def _qualia_tag(pred_name: str, agent_str: str, time_str: str) -> str:
    """Identifiant opaque déterministe indexé par agent et instant (singularité du vécu)."""
    h = hashlib.sha256(f"qualia:{pred_name}".encode("utf-8")).hexdigest()[:4]
    return f" ⊕ Qualia_opaque(q_{h}, {agent_str}, {time_str})"


class _ConstAnonymizer:
    """Anonymise les constantes locales terrestres (je, tu, loyer, k_atelier) en a_1, r_1, k_1."""
    def __init__(self) -> None:
        self._map: Dict[Tuple[str, str], str] = {}
        self._counts: Dict[str, int] = {}

    def map_name(self, sort_prefix: str, name: str) -> str:
        key = (sort_prefix, name)
        if key not in self._map:
            n = self._counts.get(sort_prefix, 0) + 1
            self._counts[sort_prefix] = n
            self._map[key] = f"{sort_prefix}_{n}"
        return self._map[key]


_ACTIVE_ANON: Optional[_ConstAnonymizer] = None


def _t(term: Term) -> str:
    if _ACTIVE_ANON is not None and isinstance(term, Const):
        return _ACTIVE_ANON.map_name(term.sort.value.lower(), term.name)
    return term.name


def _k(ctx_name: str) -> str:
    if _ACTIVE_ANON is not None:
        return _ACTIVE_ANON.map_name("k", ctx_name)
    return ctx_name


def _tm(t_name: str) -> str:
    if _ACTIVE_ANON is not None:
        return _ACTIVE_ANON.map_name("t", t_name)
    return t_name


def _deg_str(d: float) -> str:
    return f"{d:.2f}"


# ==============================================================================
# STRATE 2 — TABLE DE DÉCOMPOSITION COSMIQUE DES 29 CONCEPTS HUMAINS
# ==============================================================================
# Chaque fonction reçoit (args, degree_or_None, ctx_name, times_tuple) -> str purement cosmique
CosmicExpander = Callable[[Tuple[Term, ...], Optional[float], str, Tuple[str, ...]], str]


def _exp_peur(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"B({a}, P(ΔV({a}, {t}+Δt) < -{thr} | {k}) ≥ {thr}) ∧ U({a}, ΔDist({a}, src_neg({k})) > 0) > 0"


def _exp_fatigue(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    e_max_rem = _deg_str(max(0.0, 1.0 - (d if d is not None else 0.50)))
    return f"(E({a}, {t}) ≤ {e_max_rem} ∧ dC({a}, {t})/dt < 0)@{k}"


def _exp_faim(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(ΔE_deficit({a}, {t}) ≥ {thr} ∧ R(E_input, {a}, {t}) = 0 ∧ U({a}, R(E_input, {a}, {t}+Δt) > 0) ≥ {thr})@{k}"


def _exp_colere(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(B({a}, ΔU({a}, {t}) ≤ -{thr} ∧ cause_ext({k})) ∧ U({a}, ΔA_set_op({a}, {t}+Δt) ≥ {thr}) > 0)@{k}"


def _exp_douleur(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(Signal_int({a}, ΔV({a}, {t}) ≤ -{thr}) ∧ U({a}, ¬Signal_int({a})) ≥ {thr})@{k}"


def _exp_joie(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(ΔU({a}, {t}) ≥ +{thr} ∧ ΔV({a}, {t}) ≥ 0)@{k}"


def _exp_tristesse(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(B({a}, ΔU_neg({a}, {t}) ≤ -{thr} ∧ ¬◇(ΔS_rev({t}+Δt))))@{k}"


def _exp_calme(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    var_max = _deg_str(max(0.0, 1.0 - (d if d is not None else 0.50)))
    return f"(|dE({a}, {t})/dt| ≤ {var_max} ∧ H_int({a}, {t}) ≤ {var_max} ∧ V({a}, {t}) ≥ {thr})@{k}"


def _exp_solitude(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(∀b ≠ {a} : I({a}, b, {t}) ≤ {_deg_str(max(0.0, 1.0 - (d if d is not None else 0.50)))} ∧ U({a}, ∃b : I({a}, b) > {thr}) > 0)@{k}"


def _exp_espoir(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(∃s_fut : U({a}, s_fut) > 0 ∧ B({a}, P(s_fut | {t}+Δt, {k}) ≥ {thr}))"


def _exp_danger(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(P(ΔV({a}, {t}+Δt) < -0.50 | {k}) ≥ {thr})"


def _exp_mensonge(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    return f"(∃φ : Signal({a}→ext, φ, {t}) ∧ B({a}, ¬φ))@{k}"


def _exp_verite(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    return f"(∃φ : Signal({a}→ext, φ, {t}) ∧ K({a}, φ))@{k}"


def _exp_confiance(args, d, k, ts):
    a, b, t = _t(args[0]), _t(args[1]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(Cred({a}, {b}, {t}) ≥ {thr} ∧ B({a}, P(ΔV({a}) ≥ 0 | do({b})) ≥ {thr}))@{k}"


def _exp_respect(args, d, k, ts):
    a, b, t = _t(args[0]), _t(args[1]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(∀π ∈ A_set({a}, {t}) : U({a}, π) > 0 → (ΔA_set({b}, π) ≥ 0 ∧ ΔV({b}, π) ≥ 0) ∧ w_norm({a}, {b}) ≥ {thr})@{k}"


def _exp_amour(args, d, k, ts):
    a, b, t = _t(args[0]), _t(args[1]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(∂U({a})/∂V({b}) ≥ {thr} ∧ ∂U({a})/∂U({b}) ≥ {thr})@{k},{t}"


def _exp_conflit(args, d, k, ts):
    a, b, t = _t(args[0]), _t(args[1]), ts[0]
    return f"(∃s : U({a}, s) > 0 ∧ U({b}, s) < 0 ∧ ¬◇(opt({a}) ∧ opt({b})))@{k},{t}"


def _exp_besoin(args, d, k, ts):
    a, r, t = _t(args[0]), _t(args[1]), ts[0]
    thr = _deg_str(d if d is not None else 0.50)
    return f"(R({r}, {a}, {t}) = 0 → ΔV({a}, {t}+Δt) ≤ -{thr})@{k}"


def _exp_dependance(args, d, k, ts):
    a, b, r, t = _t(args[0]), _t(args[1]), _t(args[2]), ts[0]
    return f"(∀π ∈ A_set({a}, {t}) : ¬R({r}, {b}→{a}, {t}) → V({a}, {t}+Δt) < V_crit)@{k}"


# Événements / Actions cosmiques
def _exp_venir(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    return f"do({a}, ΔDist({a}, loc({k}), {t}) < 0 → Dist = 0)"


def _exp_partir(args, d, k, ts):
    a, t = _t(args[0]), ts[0]
    return f"do({a}, ΔDist({a}, loc({k}), {t}) > 0)"


def _exp_fermer(args, d, k, ts):
    a, e, t = _t(args[0]), _t(args[1]), ts[0]
    return f"do({a}, Barr({e}, {t}) : 0 → 1)@{k}"


def _exp_ouvrir(args, d, k, ts):
    a, e, t = _t(args[0]), _t(args[1]), ts[0]
    return f"do({a}, Barr({e}, {t}) : 1 → 0)@{k}"


def _exp_aider(args, d, k, ts):
    a, b = _t(args[0]), _t(args[1])
    t_span = ts[0] if len(ts) == 1 else f"[{ts[0]},{ts[1]}]"
    return f"do({a}, ΔE({a}) < 0 ∧ (ΔV({b}) > 0 ∨ ΔC({b}) > 0))@{k},{t_span}"


def _exp_proteger(args, d, k, ts):
    a, b = _t(args[0]), _t(args[1])
    t_span = ts[0] if len(ts) == 1 else f"[{ts[0]},{ts[1]}]"
    return f"do({a}, ΔP(ΔV({b}) < 0 | {k}) < 0)@{t_span}"


def _exp_donner(args, d, k, ts):
    a, b, r, t = _t(args[0]), _t(args[1]), _t(args[2]), ts[0]
    return f"do({a}, Transfer({r}, {a}→{b}, {t}) ∧ ΔR({r},{b}) > 0)@{k}"


def _exp_apprendre(args, d, k, ts):
    a, e = _t(args[0]), _t(args[1])
    t_span = ts[0] if len(ts) == 1 else f"[{ts[0]},{ts[1]}]"
    return f"do({a}, ΔI({a}, {e}) > 0 ∧ ΔH({a}|{e}) < 0)@{k},{t_span}"


def _exp_creer(args, d, k, ts):
    a, e = _t(args[0]), _t(args[1])
    t_span = ts[0] if len(ts) == 1 else f"[{ts[0]},{ts[1]}]"
    return f"do({a}, Struct({e}) : ∅ → 1 ∧ ΔH_local({e}) < 0)@{k},{t_span}"


def _exp_cooperation(args, d, k, ts):
    a, b = _t(args[0]), _t(args[1])
    t_span = ts[0] if len(ts) == 1 else f"[{ts[0]},{ts[1]}]"
    return f"do({{{a},{b}}}, U({a}, {a}⊕{b}) > U({a}, {a}) ∧ U({b}, {a}⊕{b}) > U({b}, {b}))@{k},{t_span}"


COSMIC_DICT: Dict[str, CosmicExpander] = {
    "Peur":        _exp_peur,
    "Fatigue":     _exp_fatigue,
    "Faim":        _exp_faim,
    "Colere":      _exp_colere,
    "Douleur":     _exp_douleur,
    "Joie":        _exp_joie,
    "Tristesse":   _exp_tristesse,
    "Calme":       _exp_calme,
    "Solitude":    _exp_solitude,
    "Espoir":      _exp_espoir,
    "Danger":      _exp_danger,
    "Mensonge":    _exp_mensonge,
    "Verite":      _exp_verite,
    "Confiance":   _exp_confiance,
    "Respect":     _exp_respect,
    "Amour":       _exp_amour,
    "Conflit":     _exp_conflit,
    "Besoin":      _exp_besoin,
    "Dependance":  _exp_dependance,
    "Venir":       _exp_venir,
    "Partir":      _exp_partir,
    "Fermer":      _exp_fermer,
    "Ouvrir":      _exp_ouvrir,
    "Aider":       _exp_aider,
    "Proteger":    _exp_proteger,
    "Donner":      _exp_donner,
    "Apprendre":   _exp_apprendre,
    "Creer":       _exp_creer,
    "Cooperation": _exp_cooperation,
}


def register_cosmic_concept(pred_name: str, expander: CosmicExpander) -> None:
    """Ajoute dynamiquement une décomposition cosmique pour un nouveau concept."""
    COSMIC_DICT[pred_name] = expander


# ==============================================================================
# COMPILATEUR COSMIQUE UNIVERSEL (AST LMH -> ÉQUATION STRATES 0-2)
# ==============================================================================
def expand_cosmos(
    node: ASTNode,
    include_header: bool = False,
    anonymize: bool = False,
    mark_qualia: bool = True,
) -> str:
    """
    Traduit tout AST LMH-Cosmos en une équation mathématique universelle
    compréhensible sans aucune connaissance préalable de la Terre.
    - anonymize=True : remplace toutes les constantes terrestres (je, tu, loyer...)
      par des identifiants abstraits (a_1, r_1, k_1, t_1).
    - mark_qualia=True : appose ⊕ Qualia_opaque(q_xxxx) sur les prédicats subjectifs
      pour préserver l'axe orthogonal biologique (projection fonctionnelle sans écrasement).
    """
    global _ACTIVE_ANON, _MARK_QUALIA
    prev_anon, prev_q = _ACTIVE_ANON, _MARK_QUALIA
    _ACTIVE_ANON = _ConstAnonymizer() if anonymize else None
    _MARK_QUALIA = mark_qualia
    try:
        body = _exp_node(node)
    finally:
        _ACTIVE_ANON = prev_anon
        _MARK_QUALIA = prev_q
    if include_header:
        return f"{BOOTSTRAP_HEADER}\n{body}"
    return body


_MARK_QUALIA: bool = True


def _exp_node(node: ASTNode) -> str:
    if isinstance(node, Utterance):
        return _exp_utterance(node)
    return _exp_formula(node)


def _exp_utterance(u: Utterance) -> str:
    a = _t(u.speaker)
    b = _t(u.addressee) if u.addressee else "ext"
    phi_c = _exp_formula(u.body)
    t = u.t.name

    if u.force == Force.ASSERT:
        return f"Signal({a}→{b}, {_tm(t)}) : {phi_c}"

    if u.force == Force.QUEST:
        return f"Signal({a}→{b}, {_tm(t)}) : Q_info({a}, Val_bool({phi_c}))"

    if u.force == Force.IMP:
        return f"Signal({a}→{b}, {_tm(t)}) : Req_do({b}, {phi_c}, t'>{_tm(t)})"

    if u.force == Force.PERFORM:
        if u.kind == PerfKind.PROMESSE or u.kind == PerfKind.SERMENT:
            w = "2.0" if u.kind == PerfKind.SERMENT else "1.0"
            return (
                f"Signal({a}→{b}, {_tm(t)}) ∧ (A_set({a}, t'>{_tm(t)}) ⊆ {{π : {phi_c}}}) "
                f"∧ (¬({phi_c}) → ΔCred({b}, {a}) ≤ -{w})"
            )
        if u.kind == PerfKind.MENACE:
            return f"Signal({a}→{b}, {_tm(t)}) ∧ (do({a}, {phi_c}) → ΔV({b}) < 0 ∨ ΔU({b}) < 0)"
        if u.kind == PerfKind.EXCUSE:
            return f"Signal({a}→{b}, {_tm(t)}) ∧ K({a}, ΔU({b}) < 0 ∧ src={a}) ∧ (U({a}, ΔCred({b},{a}) > 0) > 0)"
        # GAGE
        return f"Signal({a}→{b}, {_tm(t)}) ∧ Bond_V({a}, {b}, {phi_c})"

    return phi_c


def _with_qualia(name: str, expr: str, args: Tuple[Term, ...], time_str: str) -> str:
    if _MARK_QUALIA and name in QUALIA_PREDICATES:
        ag = _t(args[0]) if args else "a_0"
        return f"({expr}{_qualia_tag(name, ag, time_str)})"
    return expr


def _exp_atomic_with_degree(phi: Formula, override_deg: Optional[float] = None) -> str:
    match phi:
        case StatePred(name, args, inten, ctx, time):
            spec = PREDICATES.get(name)
            deg = override_deg
            if deg is None and spec and spec.scale and spec.scale in SCALES:
                deg = lift_intensity(inten, SCALES[spec.scale])
            elif deg is None:
                deg = 0.15 if inten == Intensity.FAIBLE else (0.85 if inten == Intensity.FORTE else 0.50)
            exp = COSMIC_DICT.get(name)
            if exp is None:
                raise ValueError(f"Concept '{name}' sans décomposition cosmique enregistrée")
            k_s, t_s = _k(ctx.name), _tm(time.name)
            return _with_qualia(name, exp(args, deg, k_s, (t_s,)), args, t_s)

        case GradedPred(name, args, scale, deg, ctx, time):
            exp = COSMIC_DICT.get(name)
            if exp is None:
                raise ValueError(f"Concept '{name}' sans décomposition cosmique enregistrée")
            k_s, t_s = _k(ctx.name), _tm(time.name)
            return _with_qualia(name, exp(args, override_deg if override_deg is not None else deg, k_s, (t_s,)), args, t_s)

        case CatPred(name, args, thr, ctx, time):
            eff = effective_degree(phi)
            deg = override_deg if override_deg is not None else (eff[1] if eff else 0.50)
            exp = COSMIC_DICT.get(name)
            if exp is None:
                raise ValueError(f"Concept '{name}' sans décomposition cosmique enregistrée")
            k_s, t_s = _k(ctx.name), _tm(time.name)
            return _with_qualia(name, exp(args, deg, k_s, (t_s,)), args, t_s)

        case EventPred(name, args, ctx, times):
            exp = COSMIC_DICT.get(name)
            if exp is None:
                raise ValueError(f"Concept '{name}' sans décomposition cosmique enregistrée")
            return exp(args, None, _k(ctx.name), tuple(_tm(t.name) for t in times))

    raise ValueError(f"Attendu prédicat atomique, reçu {type(phi).__name__}")


def _exp_formula(phi: Formula) -> str:
    match phi:
        case StatePred() | GradedPred() | CatPred() | EventPred():
            return _exp_atomic_with_degree(phi)

        case Hedge(_, _):
            eff = effective_degree(phi)
            leaf = phi
            while isinstance(leaf, Hedge):
                leaf = leaf.body
            deg = eff[1] if eff else 0.50
            return _exp_atomic_with_degree(leaf, override_deg=deg)

        case ThresholdProj(body, tau):
            eff = effective_degree(body)
            d_eff = eff[1] if eff else 0.50
            inner = _exp_formula(body)
            return f"Bool[{inner} | deg={_deg_str(d_eff)} ≥ {_deg_str(tau)}]"

        case Not(b):
            return f"¬({_exp_formula(b)})"

        case And(l, r):
            return f"({_exp_formula(l)} ∧ {_exp_formula(r)})"

        case Or(l, r):
            return f"({_exp_formula(l)} ∨ {_exp_formula(r)})"

        case Implies(l, r):
            return f"({_exp_formula(l)} → {_exp_formula(r)})"

        case Mais(l, r):
            # Sémantique cosmique de Mais : conjonction + surprise bayésienne P(ψ|φ) < P(ψ)
            # Binding local (φ, ψ) pour éviter toute explosion exponentielle sur Mais imbriqués !
            el, er = _exp_formula(l), _exp_formula(r)
            return f"((φ:={el}; ψ:={er}) ⊢ φ ∧ ψ ∧ B_loc(P(ψ | φ) < P(ψ)))"

        case Box(modal, b):
            eb = _exp_formula(b)
            if modal == Modal.CONTRAINTE:
                return f"□_hard({eb} ∧ (¬({eb}) → V < V_crit))"
            if modal == Modal.OBLIGATION:
                return f"□_norm({eb} ∧ (¬({eb}) → ΔU_pen < 0))"
            return f"□_{modal.value[:3]}({eb})"

        case Diamond(modal, b):
            return f"◇_{modal.value[:3]}({_exp_formula(b)})"

        case Exists(sort, var, b):
            return f"∃{var}:{sort.value} ({_exp_formula(b)})"

        case Forall(sort, var, b):
            return f"∀{var}:{sort.value} ({_exp_formula(b)})"

        case Prob(b, ctx, p):
            return f"P({_exp_formula(b)} | {_k(ctx.name)}) = {p:.2f}"

        case Tension(l, r, t):
            el, er = _exp_formula(l), _exp_formula(r)
            return f"((α:={el}; β:={er}) ⊢ U_pos(α) ∧ U_pos(β) ∧ ¬◇(α ∧ β))@{_tm(t.name)}"

        case Changement(before, after, t1, t2):
            t1s, t2s = _tm(t1.name), _tm(t2.name)
            return f"(({t1s} < {t2s}) ∧ {_exp_formula(before)} ∧ {_exp_formula(after)})"

        case Until(sustained, jusqua, ta):
            tas = _tm(ta.name)
            ts_s = sorted(_tm(t.name) for t in times_of(sustained) if t.name != ta.name)
            if ts_s:
                return f"((∀t ∈ [{ts_s[0]}, {tas}) : {_exp_formula(sustained)}) ∧ ({_exp_formula(jusqua)}@{tas}))"
            return f"((∀t < {tas} : {_exp_formula(sustained)}) ∧ ({_exp_formula(jusqua)}@{tas}))"

        case Depuis(sustained, depuis, ta):
            tas = _tm(ta.name)
            return f"({_exp_formula(depuis)}@{tas} ∧ (∀t ≥ {tas} : {_exp_formula(sustained)}))"

        case Know(a, b):
            return f"K_S5({_t(a)}, {_exp_formula(b)})"

        case Believe(a, b):
            return f"B_KD45({_t(a)}, {_exp_formula(b)})"

        case Inform(s, r, b, ctx, t):
            # Transmission pure (NON factive : aucun K_S5 !)
            return f"Signal({_t(s)}→{_t(r)}, {_exp_formula(b)}, {_tm(t.name)})@{_k(ctx.name)}"

        case RefProp(name, ctx, t):
            return f"Prop_ref({name})@{_k(ctx.name)},{_tm(t.name)}"

        case Transition(target, ctx, t1, t2):
            t1s, t2s = _tm(t1.name), _tm(t2.name)
            tg = _t(target)
            return f"(({t1s} < {t2s}) ∧ ∃s1, s2 : State({tg}, {t1s})=s1 ∧ State({tg}, {t2s})=s2 ∧ s1 ≠ s2)@{_k(ctx.name)}"

        case Emph(b):
            return f"Emph({_exp_formula(b)})"

    raise ValueError(f"Nœud non supporté par expand_cosmos : {type(phi).__name__}")


# ==============================================================================
# AUDITEUR DE PURETÉ COSMIQUE DYNAMIQUE (v4.2.2 — ANTI-GOODHART)
# ==============================================================================
_FORBIDDEN_EARTH_WORDS = (
    "threat", "cause_extern", "restore", "Collateral", "Query_I", "Truth",
)
_KNOWN_LOCAL_CONSTANTS = (
    "je", "tu", "lui", "elle", "loyer", "k_atelier", "porte", "atelier",
)


@dataclass(frozen=True)
class CosmicPurityReport:
    is_pure: bool
    leaked_labels: Tuple[str, ...]
    leaked_constants: Tuple[str, ...] = ()


def audit_cosmic_purity(cosmic_expr: str, strict_constants: bool = False) -> CosmicPurityReport:
    """
    v4.2.2 : Reconstruit dynamiquement le filtre depuis PREDICATES.keys() (inclut tout
    prédicat ajouté par register_predicate) + surveille les mots terrestres résiduels.
    Si strict_constants=True (mode anonymize=True), signale aussi les constantes locales.
    """
    dyn_labels = tuple(PREDICATES.keys()) + _FORBIDDEN_EARTH_WORDS
    dyn_re = re.compile(r"\b(?:" + "|".join(re.escape(k) for k in dyn_labels) + r")\b")
    leaked = tuple(sorted(set(dyn_re.findall(cosmic_expr))))

    leaked_consts: Tuple[str, ...] = ()
    if strict_constants:
        c_re = re.compile(r"\b(?:" + "|".join(re.escape(k) for k in _KNOWN_LOCAL_CONSTANTS) + r")\b")
        leaked_consts = tuple(sorted(set(c_re.findall(cosmic_expr))))

    is_pure = (len(leaked) == 0) and (len(leaked_consts) == 0)
    return CosmicPurityReport(is_pure=is_pure, leaked_labels=leaked, leaked_constants=leaked_consts)
