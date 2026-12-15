# -*- coding: utf-8 -*-
"""
lmh_cosmos/typecheck.py — Vérificateur de Types Ring-0 Unifié (T1–T25)
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Couvre en une seule passe déterministe (< 0.1 ms) :
  - T1–T7   : Noyau LMH v2.0 (intensités, arités, Mais synchrone, modalités, Prob clos, Tension, contextes)
  - T8–T10  : Module A — Actes de langage (Performe, Quest, Imp, pas de Force imbriquée)
  - T11–T13 : Module B — Temporalité (Changement, Until, Depuis, interdiction dans Prob/Tension/Mais)
  - T14–T17 : Module C — Épistémique/Doxastique (Know S5, Believe KD45, involontarisme doxastique)
  - T18–T21 : Module D — Gradation continue & Hedges (bornes, profondeur <= 2, anti-self, anti-Not)
  - T22–T25 : Matrice de couplage inter-modules (nouveaux verrous formels) :
      * T22 : Know_S5 interdit sur GradedPred/Hedge non projeté (exige ThresholdProj ou Believe_KD45)
      * T23 : ThresholdProj exige un corps graduable et tau ∈ [scale.lo, scale.hi]
      * T24 : Changement étendu aux prédicats gradués / hedges (contraste scalaire ou polaire exigé)
      * T25 : Prob interdit sur GradedPred/Hedge brut non projeté (exige événement booléen / ThresholdProj)
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional, Tuple, Union

from .core import (
    ASTNode, And, Believe, Box, CatPred, Changement, Const, Depuis, Diamond,
    Emph, EventPred, Exists, Forall, Force, Formula, GradedPred, Hedge,
    Implies, Inform, Intensity, Know, Mais, Modal, Not, Or, PREDICATES, Prob,
    RefProp, SCALES, Sort, StatePred, Tension, Term, ThresholdProj,
    Transition, Until, Utterance, Var, agents_of, all_terms, contexts_of,
    effective_degree, free_vars, times_of,
)


class TC(Enum):
    # v2.0 (T1–T7)
    T1_INTENSITY_ON_EVENT   = "T1"
    T2_EVENT_ARITY          = "T2"
    T3_MAIS_SCOPE           = "T3"
    T4_MODAL_FLOATING       = "T4"
    T5_PROB_NOT_CLOSED      = "T5"
    T6_TENSION_MISMATCH     = "T6"
    T7_UNCONTEXTUALIZED     = "T7"
    SIG_UNKNOWN             = "SIG_UNKNOWN"
    SIG_KIND                = "SIG_KIND"
    SIG_ARITY               = "SIG_ARITY"
    SORT_MISMATCH           = "SORT_MISMATCH"
    # Module A — Force (T8–T10)
    T8_PERFORM_TIME         = "T8a"
    T8_PERFORM_AGENT        = "T8b"
    T8_PERFORM_KIND         = "T8c"
    T9_QUEST_ADDRESSEE      = "T9"
    T10_IMP_AGENT           = "T10a"
    T10_IMP_ASPECT          = "T10b"
    T10_IMP_FUTURE          = "T10c"
    FORCE_IN_BODY           = "F_body"
    # Module B — Temporel (T11–T13)
    T11_SAME_TIME           = "T11a"
    T11_NON_STATE           = "T11b"
    T11_DIFF_PRED           = "T11c"
    T11_DIFF_AGENT          = "T11d"
    T11_NOT_CONTRAST        = "T11e"
    T12_AGENT_MISMATCH      = "T12a"
    T12_CTX_MISMATCH        = "T12b"
    T13_CTX_MISMATCH        = "T13"
    T_SORT                  = "Ts"
    T_IN_PROB               = "Tp"
    T_IN_TENSION            = "Tt"
    T_IN_MAIS               = "Tma"
    # Module C — Épistémique (T14–T17)
    T14_AGENT_SORT          = "T14"
    T15_PROB_EPI            = "T15"
    T16_DEONTIC_EPI         = "T16"
    T17_TENSION_EPI         = "T17"
    EPI_IN_TEMPORE          = "Te"
    # Module D — Gradation (T18–T21)
    T18_UNGRADABLE          = "T18a"
    T18_DEGREE_RANGE        = "T18b"
    T18_SCALE_MISMATCH      = "T18c"
    T19_HEDGE_NON_GRAD      = "T19"
    T20_BAD_THRESHOLD       = "T20"
    T21_HEDGE_DEPTH         = "T21a"
    T21_HEDGE_SELF          = "T21b"
    T21_HEDGE_ON_NOT        = "T21c"
    # Matrice de couplage inter-modules (T22–T25)
    T22_KNOW_UNPROJECTED_GRADED = "T22"
    T23_THRESHOLD_INVALID       = "T23"
    T24_GRADED_NO_CONTRAST      = "T24"
    T25_PROB_UNPROJECTED_GRADED = "T25"


@dataclass(frozen=True)
class Valid:
    ok: bool = True


@dataclass(frozen=True)
class TypeErrorLMH:
    code: TC
    message: str
    hint: Optional[str] = None


OK = Valid()
TypeResult = Union[Valid, TypeErrorLMH]


# ==============================================================================
# HELPERS STRUCTURELS
# ==============================================================================
def _err(code: TC, msg: str, hint: Optional[str] = None) -> TypeErrorLMH:
    return TypeErrorLMH(code=code, message=msg, hint=hint)


def _has_open_future_temporal(phi: Formula) -> bool:
    """Détecte un opérateur temporel ouvert vers le futur (Until)."""
    match phi:
        case Until(_, _, _):
            return True
        case Hedge(_, b) | ThresholdProj(b, _) | Not(b) | Box(_, b) | Diamond(_, b) | Prob(b, _, _) | Know(_, b) | Believe(_, b) | Exists(_, _, b) | Forall(_, _, b) | Emph(b) | Inform(_, _, b, _, _):
            return _has_open_future_temporal(b)
        case And(l, r) | Or(l, r) | Implies(l, r) | Mais(l, r) | Tension(l, r, _):
            return _has_open_future_temporal(l) or _has_open_future_temporal(r)
        case Changement(l, r, _, _) | Depuis(l, r, _):
            return _has_open_future_temporal(l) or _has_open_future_temporal(r)
    return False


def _has_temporal(phi: Formula) -> bool:
    match phi:
        case Changement(_, _, _, _) | Until(_, _, _) | Depuis(_, _, _) | Transition(_, _, _, _):
            return True
        case Hedge(_, b) | ThresholdProj(b, _) | Not(b) | Box(_, b) | Diamond(_, b) | Prob(b, _, _) | Know(_, b) | Believe(_, b) | Exists(_, _, b) | Forall(_, _, b) | Emph(b) | Inform(_, _, b, _, _):
            return _has_temporal(b)
        case And(l, r) | Or(l, r) | Implies(l, r) | Mais(l, r) | Tension(l, r, _):
            return _has_temporal(l) or _has_temporal(r)
    return False


def _has_epistemic(phi: Formula) -> bool:
    match phi:
        case Know(_, _) | Believe(_, _):
            return True
        case Hedge(_, b) | ThresholdProj(b, _) | Not(b) | Box(_, b) | Diamond(_, b) | Prob(b, _, _) | Exists(_, _, b) | Forall(_, _, b) | Emph(b) | Inform(_, _, b, _, _):
            return _has_epistemic(b)
        case And(l, r) | Or(l, r) | Implies(l, r) | Mais(l, r) | Tension(l, r, _):
            return _has_epistemic(l) or _has_epistemic(r)
        case Changement(l, r, _, _) | Until(l, r, _) | Depuis(l, r, _):
            return _has_epistemic(l) or _has_epistemic(r)
    return False


def _has_unprojected_graded(phi: Formula) -> bool:
    """Détecte un GradedPred ou Hedge non enveloppé par ThresholdProj."""
    match phi:
        case GradedPred(_, _, _, _, _, _) | Hedge(_, _):
            return True
        case ThresholdProj(_, _):
            return False  # Explicitement projeté en booléen !
        case Not(b) | Box(_, b) | Diamond(_, b) | Prob(b, _, _) | Exists(_, _, b) | Forall(_, _, b) | Emph(b) | Inform(_, _, b, _, _):
            return _has_unprojected_graded(b)
        case And(l, r) | Or(l, r) | Implies(l, r) | Mais(l, r) | Tension(l, r, _):
            return _has_unprojected_graded(l) or _has_unprojected_graded(r)
        case Changement(l, r, _, _) | Until(l, r, _) | Depuis(l, r, _):
            return _has_unprojected_graded(l) or _has_unprojected_graded(r)
    return False


def _hedge_depth(phi: Formula) -> int:
    depth = 0
    cur = phi
    while isinstance(cur, Hedge):
        depth += 1
        cur = cur.body
    return depth


def _state_signature(phi: Formula) -> Optional[Tuple[bool, str, Tuple[Term, ...], Const, Const, Optional[Intensity], Optional[float]]]:
    """
    Extrait la signature d'un état (positif ou nié, simple ou gradué) pour T11 & T24 :
    (negated, name, args, ctx, time, intensity_or_None, degree_or_None)
    """
    neg = False
    cur = phi
    if isinstance(cur, Not):
        neg = True
        cur = cur.body

    if isinstance(cur, StatePred):
        eff = effective_degree(cur)
        return (neg, cur.name, cur.args, cur.ctx, cur.time, cur.intensity, eff[1] if eff else None)
    if isinstance(cur, GradedPred):
        return (neg, cur.name, cur.args, cur.ctx, cur.time, None, cur.degree)
    if isinstance(cur, CatPred):
        eff = effective_degree(cur)
        return (neg, cur.name, cur.args, cur.ctx, cur.time, None, eff[1] if eff else None)
    if isinstance(cur, Hedge):
        # Descendre jusqu'au noyau graduable
        leaf = cur
        while isinstance(leaf, Hedge):
            leaf = leaf.body
        if isinstance(leaf, (StatePred, GradedPred, CatPred)):
            eff = effective_degree(cur)
            return (neg, leaf.name, leaf.args, leaf.ctx, leaf.time, None, eff[1] if eff else None)
    return None


def _check_term(term: Term, expected: Sort, env: Dict[str, Sort]) -> Optional[TypeErrorLMH]:
    if isinstance(term, Var):
        if term.name in env and env[term.name] != expected:
            return _err(TC.SORT_MISMATCH, f"variable '{term.name}' liée à {env[term.name].value}, attendue {expected.value}")
        if term.sort != expected:
            return _err(TC.SORT_MISMATCH, f"variable '{term.name}' de sorte {term.sort.value}, attendue {expected.value}")
    elif isinstance(term, Const):
        if term.sort != expected:
            return _err(TC.SORT_MISMATCH, f"constante '{term.name}' de sorte {term.sort.value}, attendue {expected.value}")
    return None


def _check_pred_args(name: str, expected_kind: str, args: Tuple[Term, ...], env: Dict[str, Sort]) -> Optional[TypeErrorLMH]:
    spec = PREDICATES.get(name)
    if spec is None:
        return _err(TC.SIG_UNKNOWN, f"prédicat inconnu '{name}' (enregistre-le via register_predicate)")
    if spec.kind != expected_kind:
        if expected_kind == "state" and spec.kind == "event":
            return _err(TC.T1_INTENSITY_ON_EVENT, f"'{name}' est un événement, ne peut pas porter une intensité d'état")
        return _err(TC.SIG_KIND, f"'{name}' est de genre '{spec.kind}', attendu '{expected_kind}'")
    if len(args) != len(spec.arg_sorts):
        return _err(TC.SIG_ARITY, f"'{name}' attend {len(spec.arg_sorts)} arguments, reçu {len(args)}")
    for arg, exp_sort in zip(args, spec.arg_sorts):
        err = _check_term(arg, exp_sort, env)
        if err:
            return err
    return None


# ==============================================================================
# VÉRIFICATEUR PRINCIPAL (T1–T25)
# ==============================================================================
def type_check(node: ASTNode, env: Optional[Dict[str, Sort]] = None, t_c: Optional[Const] = None) -> TypeResult:
    """
    Vérifie une formule ou une Utterance selon les 25 règles Ring-0 (T1–T25).
    Pour Utterance avec Force.PERFORM ou Force.IMP, t_c est l'instant d'énonciation
    (par défaut u.t si non fourni).
    """
    e = dict(env) if env else {}

    if isinstance(node, Utterance):
        return _tc_utterance(node, e, t_c or node.t)

    return _tc_formula(node, e)


def _tc_utterance(u: Utterance, env: Dict[str, Sort], t_c: Const) -> TypeResult:
    if isinstance(u.body, Utterance):
        return _err(TC.FORCE_IN_BODY, "une Utterance (Force) ne peut pas être imbriquée dans un corps")
    if u.ctx.sort != Sort.K or u.t.sort != Sort.T or t_c.sort != Sort.T:
        return _err(TC.T7_UNCONTEXTUALIZED, "ctx doit être de sorte K et t/t_c de sorte T")
    if u.speaker.sort != Sort.A:
        return _err(TC.SORT_MISMATCH, f"speaker '{u.speaker.name}' doit être de sorte A")
    if u.addressee is not None and u.addressee.sort != Sort.A:
        return _err(TC.SORT_MISMATCH, f"addressee '{u.addressee.name}' doit être de sorte A")

    r_body = _tc_formula(u.body, env)
    if isinstance(r_body, TypeErrorLMH):
        return r_body

    # T8 : Performe
    if u.force == Force.PERFORM:
        if u.kind is None:
            return _err(TC.T8_PERFORM_KIND, "Performe exige un PerfKind explicite (Promesse, Serment, etc.)")
        if u.t != t_c:
            return _err(TC.T8_PERFORM_TIME, f"Performe exige l'instant d'énonciation t == t_c ({u.t.name} != {t_c.name})")
        body_agents = agents_of(u.body)
        if body_agents and u.speaker not in body_agents:
            return _err(TC.T8_PERFORM_AGENT, f"Performe exige que le locuteur '{u.speaker.name}' soit agent du corps")

    # T9 : Quest
    elif u.force == Force.QUEST:
        terms = all_terms(u.body)
        fvs = free_vars(u.body)
        if (u.addressee is None or u.addressee not in terms) and not fvs:
            return _err(TC.T9_QUEST_ADDRESSEE, "Quest exige soit le destinataire dans le corps, soit une variable libre")

    # T10 : Imp
    elif u.force == Force.IMP:
        if not isinstance(u.body, EventPred):
            return _err(TC.T10_IMP_ASPECT, f"Imp exige un EventPred en corps, reçu {type(u.body).__name__}")
        if u.addressee is None or agents_of(u.body) != {u.addressee}:
            return _err(TC.T10_IMP_AGENT, "Imp exige que l'agent exclusif de l'action soit le destinataire")
        if any(ts == t_c for ts in u.body.times):
            return _err(TC.T10_IMP_FUTURE, "Imp exige une action future (t != t_c)")

    return OK


def _tc_formula(phi: Formula, env: Dict[str, Sort]) -> TypeResult:
    if isinstance(phi, Utterance):
        return _err(
            TC.FORCE_IN_BODY,
            "une Utterance (Performe/Quest/Imp/Assert) est un acte illocutoire racinaire et ne peut pas être imbriquée dans une formule",
        )
    match phi:
        case StatePred(name, args, intensity, ctx, time):
            if not isinstance(intensity, Intensity):
                return _err(TC.SORT_MISMATCH, "intensity doit être un membre de Intensity")
            if ctx.sort != Sort.K or time.sort != Sort.T:
                return _err(TC.T7_UNCONTEXTUALIZED, "StatePred exige ctx:K et time:T")
            err = _check_pred_args(name, "state", args, env)
            return err if err else OK

        case EventPred(name, args, ctx, times):
            if ctx.sort != Sort.K:
                return _err(TC.T7_UNCONTEXTUALIZED, "EventPred exige ctx:K")
            if not (1 <= len(times) <= 2) or any(t.sort != Sort.T for t in times):
                return _err(TC.T2_EVENT_ARITY, "EventPred exige 1 (ponctuel) ou 2 (duratif) timestamps de sorte T")
            spec = PREDICATES.get(name)
            if spec and not spec.durative and len(times) == 2:
                return _err(TC.T2_EVENT_ARITY, f"l'événement ponctuel '{name}' n'accepte qu'un seul timestamp")
            err = _check_pred_args(name, "event", args, env)
            return err if err else OK

        case GradedPred(name, args, scale, degree, ctx, time):
            if ctx.sort != Sort.K or time.sort != Sort.T:
                return _err(TC.T7_UNCONTEXTUALIZED, "GradedPred exige ctx:K et time:T")
            err = _check_pred_args(name, "state", args, env)
            if err:
                return err
            spec = PREDICATES[name]
            if spec.scale is None:
                return _err(TC.T18_UNGRADABLE, f"'{name}' n'est pas un prédicat graduable")
            if spec.scale != scale or scale not in SCALES:
                return _err(TC.T18_SCALE_MISMATCH, f"échelle '{scale}' incompatible avec '{name}' (attendue '{spec.scale}')")
            sc = SCALES[scale]
            if not (sc.lo <= degree <= sc.hi):
                return _err(TC.T18_DEGREE_RANGE, f"degré {degree} hors [{sc.lo}, {sc.hi}] pour '{scale}'")
            return OK

        case CatPred(name, args, threshold, ctx, time):
            if ctx.sort != Sort.K or time.sort != Sort.T:
                return _err(TC.T7_UNCONTEXTUALIZED, "CatPred exige ctx:K et time:T")
            err = _check_pred_args(name, "state", args, env)
            if err:
                return err
            spec = PREDICATES[name]
            if spec.scale is None:
                return _err(TC.T18_UNGRADABLE, f"'{name}' n'est pas un prédicat graduable")
            if threshold not in ("theta_faible", "theta_forte"):
                return _err(TC.T20_BAD_THRESHOLD, f"seuil '{threshold}' invalide (attendu 'theta_faible' ou 'theta_forte')")
            return OK

        case Hedge(op, body):
            if isinstance(body, Not):
                return _err(TC.T21_HEDGE_ON_NOT, "un Hedge ne peut pas s'appliquer directement sur Not")
            if not isinstance(body, (GradedPred, CatPred, StatePred, Hedge)):
                return _err(TC.T19_HEDGE_NON_GRAD, f"Hedge '{op.value}' exige un corps graduable, reçu {type(body).__name__}")
            if isinstance(body, StatePred) and PREDICATES.get(body.name) and PREDICATES[body.name].scale is None:
                return _err(TC.T19_HEDGE_NON_GRAD, f"StatePred '{body.name}' n'est pas graduable")
            # v4.2.2 : la loi de Zadeh u^gamma n'est injective que sur l'ouvert (lo, hi) ;
            # aux bornes fermées 0.0 / 1.0, tous les hedges s'écraseraient sur la même valeur.
            if isinstance(body, GradedPred) and body.scale in SCALES:
                sc = SCALES[body.scale]
                if not (sc.lo < body.degree < sc.hi):
                    return _err(
                        TC.T18_DEGREE_RANGE,
                        f"Hedge '{op.value}' exige un degré strictement dans ({sc.lo}, {sc.hi}) pour préserver l'injectivité de Zadeh (reçu {body.degree})",
                        hint="Utilise un degré dans l'intervalle ouvert (0, 1) sous un Hedge",
                    )
            if isinstance(body, Hedge) and body.op == op:
                return _err(TC.T21_HEDGE_SELF, f"Hedge '{op.value}' ne peut pas s'appliquer à lui-même")
            if _hedge_depth(phi) > 2:
                return _err(TC.T21_HEDGE_DEPTH, "profondeur maximale de Hedge = 2")
            return _tc_formula(body, env)

        case ThresholdProj(body, tau):
            if not isinstance(body, (GradedPred, CatPred, Hedge)):
                return _err(TC.T23_THRESHOLD_INVALID, f"ThresholdProj exige GradedPred/CatPred/Hedge, reçu {type(body).__name__}")
            r = _tc_formula(body, env)
            if isinstance(r, TypeErrorLMH):
                return r
            eff = effective_degree(body)
            if eff is None:
                return _err(TC.T23_THRESHOLD_INVALID, "impossible d'évaluer l'échelle de ThresholdProj")
            sc, _ = eff
            if not (sc.lo <= tau <= sc.hi):
                return _err(TC.T23_THRESHOLD_INVALID, f"seuil tau={tau} hors [{sc.lo}, {sc.hi}] pour '{sc.name}'")
            return OK

        case Not(body):
            return _tc_formula(body, env)

        case And(l, r) | Or(l, r) | Implies(l, r):
            rl = _tc_formula(l, env)
            return rl if isinstance(rl, TypeErrorLMH) else _tc_formula(r, env)

        case Mais(l, r):
            if _has_temporal(l) or _has_temporal(r):
                return _err(TC.T_IN_MAIS, "Mais est strictement synchrone : pas d'opérateur temporel interne")
            rl = _tc_formula(l, env)
            if isinstance(rl, TypeErrorLMH):
                return rl
            rr = _tc_formula(r, env)
            if isinstance(rr, TypeErrorLMH):
                return rr
            tl, tr = times_of(l), times_of(r)
            cl, cr = contexts_of(l), contexts_of(r)
            if len(tl) != 1 or tl != tr or cl != cr:
                return _err(TC.T3_MAIS_SCOPE, f"Mais exige même instant unique et même contexte (t:{tl} vs {tr}, k:{cl} vs {cr})")
            return OK

        case Box(modal, body) | Diamond(modal, body):
            if not isinstance(modal, Modal):
                return _err(TC.T4_MODAL_FLOATING, "modalité invalide")
            if modal in (Modal.OBLIGATION, Modal.CONTRAINTE) and _has_epistemic(body):
                return _err(TC.T16_DEONTIC_EPI, "involontarisme doxastique : pas d'obligation/contrainte sur Know/Believe")
            return _tc_formula(body, env)

        case Exists(sort, var, body) | Forall(sort, var, body):
            env2 = dict(env)
            env2[var] = sort
            return _tc_formula(body, env2)

        case Prob(body, ctx, p):
            if isinstance(body, Utterance):
                return _err(
                    TC.FORCE_IN_BODY,
                    "Prob ne peut pas s'appliquer sur une Utterance (un acte performatif/illocutoire n'est pas un événement aléatoire)",
                )
            if ctx.sort != Sort.K:
                return _err(TC.T7_UNCONTEXTUALIZED, "Prob exige ctx:K")
            if not (0.0 <= p <= 1.0):
                return _err(TC.T5_PROB_NOT_CLOSED, f"probabilité p={p} hors [0, 1]")
            if _has_temporal(body):
                return _err(TC.T_IN_PROB, "opérateur temporel interdit dans Prob")
            if _has_epistemic(body):
                return _err(TC.T15_PROB_EPI, "opérateur épistémique interdit dans Prob")
            if _has_unprojected_graded(body):
                return _err(
                    TC.T25_PROB_UNPROJECTED_GRADED,
                    "Prob exige un événement booléen : projette le prédicat gradué avec ThresholdProj(body, tau) ou CatPred",
                    hint="Enveloppe le corps gradué dans ThresholdProj(body, tau)",
                )
            if free_vars(body, bound=frozenset(env.keys())):
                return _err(TC.T5_PROB_NOT_CLOSED, "Prob exige une formule close dans son environnement (zéro variable libre non liée)")
            r = _tc_formula(body, env)
            if isinstance(r, TypeErrorLMH):
                return r
            if ctx not in contexts_of(body):
                return _err(TC.T5_PROB_NOT_CLOSED, f"le corps de Prob doit être contextualisé par {ctx.name}")
            return OK

        case Tension(l, r, t):
            if t.sort != Sort.T:
                return _err(TC.T_SORT, "Tension exige t:T")
            if _has_temporal(l) or _has_temporal(r):
                return _err(TC.T_IN_TENSION, "opérateur temporel interdit dans Tension")
            if _has_epistemic(l) or _has_epistemic(r):
                return _err(TC.T17_TENSION_EPI, "opérateur épistémique interdit dans Tension")
            rl = _tc_formula(l, env)
            if isinstance(rl, TypeErrorLMH):
                return rl
            rr = _tc_formula(r, env)
            if isinstance(rr, TypeErrorLMH):
                return rr
            al, ar = agents_of(l), agents_of(r)
            tl, tr = times_of(l), times_of(r)
            # Autorise Tension(RefProp, RefProp, t) si les deux référents anaphoriques sont ouverts (0 agent inventé)
            both_open = isinstance(l, RefProp) and isinstance(r, RefProp)
            if (not both_open and (len(al) != 1 or al != ar)) or tl != {t} or tr != {t}:
                return _err(TC.T6_TENSION_MISMATCH, "Tension exige le même agent unique (ou deux RefProp anaphoriques) et le même instant t")
            return OK

        case Changement(before, after, t1, t2):
            if t1.sort != Sort.T or t2.sort != Sort.T:
                return _err(TC.T_SORT, "Changement exige t1:T et t2:T")
            if t1 == t2:
                return _err(TC.T11_SAME_TIME, f"Changement exige t1 != t2 (reçu {t1.name})")
            rb = _tc_formula(before, env)
            if isinstance(rb, TypeErrorLMH):
                return rb
            ra = _tc_formula(after, env)
            if isinstance(ra, TypeErrorLMH):
                return ra
            sb = _state_signature(before)
            sa = _state_signature(after)
            if sb is None or sa is None:
                return _err(TC.T11_NON_STATE, "Changement exige deux états (simples ou gradués)")
            neg_b, name_b, args_b, ctx_b, tb, int_b, deg_b = sb
            neg_a, name_a, args_a, ctx_a, ta, int_a, deg_a = sa
            if args_b[:1] != args_a[:1]:
                return _err(TC.T11_DIFF_AGENT, "Changement exige le même agent")
            if name_b != name_a or args_b != args_a or ctx_b != ctx_a:
                return _err(TC.T11_DIFF_PRED, "Changement exige même prédicat, mêmes arguments et même contexte")
            if tb != t1 or ta != t2:
                return _err(TC.T11_SAME_TIME, "les instants internes doivent correspondre à t1 et t2")
            # Vérification contraste réel (T11e + T24 gradué)
            if neg_b == neg_a:
                if int_b is not None and int_a is not None:
                    if int_b == int_a:
                        return _err(TC.T11_NOT_CONTRAST, "Changement exige un changement de polarité ou d'intensité")
                elif deg_b is not None and deg_a is not None:
                    if abs(deg_b - deg_a) < 1e-9:
                        return _err(TC.T24_GRADED_NO_CONTRAST, "Changement gradué exige un écart de degré non nul")
                else:
                    return _err(TC.T11_NOT_CONTRAST, "aucun contraste détecté entre before et after")
            return OK

        case Until(sustained, jusqua, t_anchor):
            if t_anchor.sort != Sort.T:
                return _err(TC.T_SORT, "Until exige t_anchor:T")
            rs = _tc_formula(sustained, env)
            if isinstance(rs, TypeErrorLMH):
                return rs
            rj = _tc_formula(jusqua, env)
            if isinstance(rj, TypeErrorLMH):
                return rj
            if contexts_of(sustained) != contexts_of(jusqua):
                return _err(TC.T12_CTX_MISMATCH, "Until exige le même contexte des deux côtés")
            if agents_of(sustained) and agents_of(jusqua) and not (agents_of(sustained) & agents_of(jusqua)):
                return _err(TC.T12_AGENT_MISMATCH, "Until exige au moins un agent commun")
            return OK

        case Depuis(sustained, depuis, t_anchor):
            if t_anchor.sort != Sort.T:
                return _err(TC.T_SORT, "Depuis exige t_anchor:T")
            rs = _tc_formula(sustained, env)
            if isinstance(rs, TypeErrorLMH):
                return rs
            rd = _tc_formula(depuis, env)
            if isinstance(rd, TypeErrorLMH):
                return rd
            if contexts_of(sustained) != contexts_of(depuis):
                return _err(TC.T13_CTX_MISMATCH, "Depuis exige le même contexte des deux côtés")
            return OK

        case Know(agent, body):
            if agent.sort != Sort.A:
                return _err(TC.T14_AGENT_SORT, f"Know exige un agent de sorte A, reçu {agent.sort.value}")
            if _has_temporal(body):
                return _err(TC.EPI_IN_TEMPORE, "opérateur temporel direct interdit dans Know")
            if _has_unprojected_graded(body):
                return _err(
                    TC.T22_KNOW_UNPROJECTED_GRADED,
                    "T22 : Know_S5 exige une proposition booléenne (axiome Kφ→φ) — un GradedPred/Hedge brut ne peut pas entrer directement dans Know",
                    hint="Utilise ThresholdProj(body, tau) pour projeter en booléen, ou rétrograde vers Believe(agent, body) en KD45",
                )
            return _tc_formula(body, env)

        case Believe(agent, body):
            if agent.sort != Sort.A:
                return _err(TC.T14_AGENT_SORT, f"Believe exige un agent de sorte A, reçu {agent.sort.value}")
            # Raffinement V4.1 : Believe (KD45) autorise Depuis/Changement (accompli), mais interdit Until (futur ouvert)
            if _has_open_future_temporal(body):
                return _err(TC.EPI_IN_TEMPORE, "opérateur temporel ouvert (Until) interdit directement dans Believe")
            return _tc_formula(body, env)

        case Inform(sender, receiver, body, ctx, time):
            if sender.sort != Sort.A or receiver.sort != Sort.A:
                return _err(TC.T14_AGENT_SORT, "Inform exige sender:A et receiver:A")
            if ctx.sort != Sort.K or time.sort != Sort.T:
                return _err(TC.T7_UNCONTEXTUALIZED, "Inform exige ctx:K et time:T")
            return _tc_formula(body, env)

        case RefProp(name, ctx, time):
            if not name:
                return _err(TC.SIG_UNKNOWN, "RefProp exige un identifiant anaphorique non vide")
            if ctx.sort != Sort.K or time.sort != Sort.T:
                return _err(TC.T7_UNCONTEXTUALIZED, "RefProp exige ctx:K et time:T")
            return OK

        case Transition(target, ctx, t1, t2):
            if ctx.sort != Sort.K or t1.sort != Sort.T or t2.sort != Sort.T:
                return _err(TC.T7_UNCONTEXTUALIZED, "Transition exige ctx:K, t1:T et t2:T")
            if t1 == t2:
                return _err(TC.T11_SAME_TIME, f"Transition exige t1 != t2 (reçu {t1.name})")
            return OK

        case Emph(body):
            return _tc_formula(body, env)

    return _err(TC.SIG_UNKNOWN, f"nœud AST non reconnu : {type(phi).__name__}")
