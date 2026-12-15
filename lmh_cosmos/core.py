# -*- coding: utf-8 -*-
"""
lmh_cosmos/core.py — Noyau AST Unifié de LMH-Cosmos v4.0 (Interlingua Universel)
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Unifie dans une seule grammaire immuable et extensible :
  - LMH v2.0 (StatePred, EventPred, Not, And, Or, Implies, Mais, Box, Diamond, Exists, Forall, Prob, Tension)
  - Module A : Force illocutoire (Utterance, Force, PerfKind)
  - Module B : Treillis temporel (Changement, Until, Depuis)
  - Module C : Épistémique / Doxastique multi-agent (Know S5, Believe KD45)
  - Module D : Gradation continue, CatPred, Hedge, et projection booléenne explicite ThresholdProj
  - Registre ouvert de prédicats et d'échelles (non figé à 7 états)
  - Marqueur explicite OutOfCore (ironie, contrefactuels, focus, ambiguïté)
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional, Tuple, Union


# ==============================================================================
# 1. SORTES, MODALITÉS, INTENSITÉS, FORCES & HEDGES
# ==============================================================================
class Sort(Enum):
    A = "A"  # Agent (système persistant à budget énergétique fini)
    C = "C"  # Action
    T = "T"  # Temps (instant ou intervalle)
    K = "K"  # Contexte
    F = "F"  # Ressource / Flux
    I = "I"  # Intensité
    E = "E"  # Entité / Événement / Objet générique


class Intensity(Enum):
    FAIBLE = "faible"
    NEUTRE = "neutre"
    FORTE  = "forte"


class Modal(Enum):
    OBLIGATION  = "obligation"
    CONTRAINTE  = "contrainte"
    EPISTEMIQUE = "epistemique"
    DOXASTIQUE  = "doxastique"


class Force(Enum):
    ASSERT  = "Assert"
    QUEST   = "Quest"
    IMP     = "Imp"
    PERFORM = "Performe"


class PerfKind(Enum):
    PROMESSE = "Promesse"
    MENACE   = "Menace"
    GAGE     = "Gage"
    EXCUSE   = "Excuse"
    SERMENT  = "Serment"


class HedgeOp(Enum):
    PAS_MAL  = "pas_mal"   # Zadeh gamma = 0.75 (boost léger sur (0,1))
    UN_PEU   = "un_peu"    # Zadeh gamma = 2.20 (atténuation forte : un_peu < a_moitie)
    A_MOITIE = "a_moitie"  # Zadeh gamma = 1.60 (atténuation moyenne)
    BEN_BEN  = "ben_ben"   # Zadeh gamma = 0.50 (boost fort : sqrt(u))
    VRAIMENT = "vraiment"  # Zadeh gamma = 1.00 (neutre scalaire, insistance discursive)
    TROP     = "trop"      # Zadeh gamma = 0.30 (boost critique / dépassement seuil)


class OutOfCoreCategory(Enum):
    IRONY           = "IRONY"
    COUNTERFACTUAL  = "COUNTERFACTUAL"
    INFO_FOCUS      = "INFO_FOCUS"
    AMBIGUOUS_INPUT = "AMBIGUOUS_INPUT"
    SUBJECTIVE_QUALIA = "SUBJECTIVE_QUALIA"


# ==============================================================================
# 2. TERMES
# ==============================================================================
@dataclass(frozen=True)
class Var:
    name: str
    sort: Sort


@dataclass(frozen=True)
class Const:
    name: str
    sort: Sort


Term = Union[Var, Const]


# ==============================================================================
# 3. ÉCHELLES & REGISTRE OUVERT DE PRÉDICATS
# ==============================================================================
@dataclass(frozen=True)
class Scale:
    name: str
    lo: float = 0.0
    hi: float = 1.0
    theta_faible: float = 0.3
    theta_forte: float = 0.7


@dataclass(frozen=True)
class PredicateSpec:
    name: str
    kind: str                       # "state" | "event"
    arg_sorts: Tuple[Sort, ...]
    scale: Optional[str] = None     # Si graduable
    durative: bool = False          # True => 2 timestamps autorisés pour event


SCALES: Dict[str, Scale] = {
    "peur":      Scale("peur",      0.0, 1.0, 0.3, 0.7),
    "fatigue":   Scale("fatigue",   0.0, 1.0, 0.3, 0.7),
    "confiance": Scale("confiance", 0.0, 1.0, 0.3, 0.7),
    "faim":      Scale("faim",      0.0, 1.0, 0.3, 0.7),
    "colere":    Scale("colere",    0.0, 1.0, 0.3, 0.7),
    "douleur":   Scale("douleur",   0.0, 1.0, 0.3, 0.7),
    "joie":      Scale("joie",      0.0, 1.0, 0.3, 0.7),
    "tristesse": Scale("tristesse", 0.0, 1.0, 0.3, 0.7),
    "calme":     Scale("calme",     0.0, 1.0, 0.3, 0.7),
    "solitude":  Scale("solitude",  0.0, 1.0, 0.3, 0.7),
    "espoir":    Scale("espoir",    0.0, 1.0, 0.3, 0.7),
    "danger":    Scale("danger",    0.0, 1.0, 0.3, 0.7),
    "besoin":    Scale("besoin",    0.0, 1.0, 0.3, 0.7),
    "respect":   Scale("respect",   0.0, 1.0, 0.3, 0.7),
    "amour":     Scale("amour",     0.0, 1.0, 0.3, 0.7),
}


PREDICATES: Dict[str, PredicateSpec] = {
    # États mono-agent graduables (vitalité, énergie, homéostasie, cognition)
    "Peur":       PredicateSpec("Peur",       "state", (Sort.A,), scale="peur"),
    "Fatigue":    PredicateSpec("Fatigue",    "state", (Sort.A,), scale="fatigue"),
    "Faim":       PredicateSpec("Faim",       "state", (Sort.A,), scale="faim"),
    "Colere":     PredicateSpec("Colere",     "state", (Sort.A,), scale="colere"),
    "Douleur":    PredicateSpec("Douleur",    "state", (Sort.A,), scale="douleur"),
    "Joie":       PredicateSpec("Joie",       "state", (Sort.A,), scale="joie"),
    "Tristesse":  PredicateSpec("Tristesse",  "state", (Sort.A,), scale="tristesse"),
    "Calme":      PredicateSpec("Calme",      "state", (Sort.A,), scale="calme"),
    "Solitude":   PredicateSpec("Solitude",   "state", (Sort.A,), scale="solitude"),
    "Espoir":     PredicateSpec("Espoir",     "state", (Sort.A,), scale="espoir"),
    "Danger":     PredicateSpec("Danger",     "state", (Sort.A,), scale="danger"),
    "Mensonge":   PredicateSpec("Mensonge",   "state", (Sort.A,)),
    "Verite":     PredicateSpec("Verite",     "state", (Sort.A,)),
    # États relationnels multi-agents / ressources
    "Confiance":  PredicateSpec("Confiance",  "state", (Sort.A, Sort.A), scale="confiance"),
    "Respect":    PredicateSpec("Respect",    "state", (Sort.A, Sort.A), scale="respect"),
    "Amour":      PredicateSpec("Amour",      "state", (Sort.A, Sort.A), scale="amour"),
    "Conflit":    PredicateSpec("Conflit",    "state", (Sort.A, Sort.A)),
    "Besoin":     PredicateSpec("Besoin",     "state", (Sort.A, Sort.F), scale="besoin"),
    "Dependance": PredicateSpec("Dependance", "state", (Sort.A, Sort.A, Sort.F)),
    # Événements / Actions
    "Venir":      PredicateSpec("Venir",      "event", (Sort.A,)),
    "Partir":     PredicateSpec("Partir",     "event", (Sort.A,)),
    "Fermer":     PredicateSpec("Fermer",     "event", (Sort.A, Sort.E)),
    "Ouvrir":     PredicateSpec("Ouvrir",     "event", (Sort.A, Sort.E)),
    "Aider":      PredicateSpec("Aider",      "event", (Sort.A, Sort.A), durative=True),
    "Proteger":   PredicateSpec("Proteger",   "event", (Sort.A, Sort.A), durative=True),
    "Donner":     PredicateSpec("Donner",     "event", (Sort.A, Sort.A, Sort.F)),
    "Apprendre":  PredicateSpec("Apprendre",  "event", (Sort.A, Sort.E), durative=True),
    "Creer":      PredicateSpec("Creer",      "event", (Sort.A, Sort.E), durative=True),
    "Cooperation":PredicateSpec("Cooperation","event", (Sort.A, Sort.A), durative=True),
}


def register_scale(scale: Scale) -> None:
    """Enregistre dynamiquement une nouvelle échelle continue dans le noyau."""
    SCALES[scale.name] = scale


def register_predicate(spec: PredicateSpec) -> None:
    """Enregistre dynamiquement un nouveau prédicat dans le noyau ouvert."""
    PREDICATES[spec.name] = spec


def lift_intensity(intensity: Intensity, scale: Scale) -> float:
    """Projection rétro-compatible d'une intensité discrète v2 sur une échelle continue."""
    if intensity == Intensity.FAIBLE:
        return round((scale.lo + scale.theta_faible) / 2.0, 4)
    if intensity == Intensity.FORTE:
        return round((scale.theta_forte + scale.hi) / 2.0, 4)
    return round((scale.theta_faible + scale.theta_forte) / 2.0, 4)


_HEDGE_GAMMA: Dict[HedgeOp, float] = {
    HedgeOp.TROP:     0.30,  # boost critique (monotone strict sur (0,1))
    HedgeOp.BEN_BEN:  0.50,  # boost fort (sqrt)
    HedgeOp.PAS_MAL:  0.75,  # boost léger
    HedgeOp.VRAIMENT: 1.00,  # neutre scalaire (insistance discursive)
    HedgeOp.A_MOITIE: 1.60,  # atténuation moyenne (plus intense que "un peu")
    HedgeOp.UN_PEU:   2.20,  # atténuation forte ("un peu" < "à moitié")
}


def apply_hedge_degree(op: HedgeOp, d: float, scale: Scale) -> float:
    """
    Loi de composition monotone de Zadeh sur (lo, hi) : u -> u^gamma.
    Préserve strictement le signe, l'ordre et l'injectivité sur (0, 1)
    sans jamais écraser à 0 ni saturer à 1 (zéro collision 18/18).
    """
    span = scale.hi - scale.lo
    if span <= 0.0:
        return scale.lo
    u = max(0.0, min(1.0, (d - scale.lo) / span))
    gamma = _HEDGE_GAMMA[op]
    u_out = u ** gamma
    return round(scale.lo + span * u_out, 4)


# ==============================================================================
# 4. NŒUDS DE L'AST UNIFIÉ (LMH-COSMOS v4.0)
# ==============================================================================
@dataclass(frozen=True)
class StatePred:
    name: str
    args: Tuple[Term, ...]
    intensity: Intensity
    ctx: Const
    time: Const


@dataclass(frozen=True)
class EventPred:
    name: str
    args: Tuple[Term, ...]
    ctx: Const
    times: Tuple[Const, ...]  # len 1 (ponctuel) ou 2 (duratif)


@dataclass(frozen=True)
class GradedPred:
    name: str
    args: Tuple[Term, ...]
    scale: str
    degree: float
    ctx: Const
    time: Const


@dataclass(frozen=True)
class CatPred:
    name: str
    args: Tuple[Term, ...]
    threshold: str            # "theta_faible" | "theta_forte"
    ctx: Const
    time: Const


@dataclass(frozen=True)
class Hedge:
    op: HedgeOp
    body: "Formula"


@dataclass(frozen=True)
class ThresholdProj:
    """Projection booléenne explicite : deg(body) >= tau (pont Gradué -> S5/Prob)."""
    body: "Formula"
    tau: float


@dataclass(frozen=True)
class Not:
    body: "Formula"


@dataclass(frozen=True)
class And:
    left: "Formula"
    right: "Formula"


@dataclass(frozen=True)
class Or:
    left: "Formula"
    right: "Formula"


@dataclass(frozen=True)
class Implies:
    left: "Formula"
    right: "Formula"


@dataclass(frozen=True)
class Mais:
    left: "Formula"
    right: "Formula"


@dataclass(frozen=True)
class Box:
    modal: Modal
    body: "Formula"


@dataclass(frozen=True)
class Diamond:
    modal: Modal
    body: "Formula"


@dataclass(frozen=True)
class Exists:
    sort: Sort
    var: str
    body: "Formula"


@dataclass(frozen=True)
class Forall:
    sort: Sort
    var: str
    body: "Formula"


@dataclass(frozen=True)
class Prob:
    body: "Formula"
    ctx: Const
    p: float


@dataclass(frozen=True)
class Tension:
    left: "Formula"
    right: "Formula"
    t: Const


@dataclass(frozen=True)
class Changement:
    before: "Formula"
    after: "Formula"
    t1: Const
    t2: Const


@dataclass(frozen=True)
class Until:
    sustained: "Formula"
    jusqua: "Formula"
    t_anchor: Const


@dataclass(frozen=True)
class Depuis:
    sustained: "Formula"
    depuis: "Formula"
    t_anchor: Const


@dataclass(frozen=True)
class Know:
    agent: Const
    body: "Formula"


@dataclass(frozen=True)
class Believe:
    agent: Const
    body: "Formula"


@dataclass(frozen=True)
class Inform:
    """Transmission communicative non-factive (Module A/C) : dire != savoir S5."""
    sender: Term
    receiver: Term
    body: "Formula"
    ctx: Const
    time: Const


@dataclass(frozen=True)
class RefProp:
    """Référence propositionnelle anaphorique non résolue (ex. ?phi, ?psi pour 'les deux')."""
    name: str
    ctx: Const
    time: Const


@dataclass(frozen=True)
class Transition:
    """Changement d'état impersonnel sans agent inventé ('ça change')."""
    target: Term
    ctx: Const
    t1: Const
    t2: Const


@dataclass(frozen=True)
class Emph:
    """Marqueur d'insistance discursive ('vraiment' sur une attitude/question)."""
    body: "Formula"


Formula = Union[
    StatePred, EventPred, GradedPred, CatPred, Hedge, ThresholdProj,
    Not, And, Or, Implies, Mais, Box, Diamond, Exists, Forall, Prob, Tension,
    Changement, Until, Depuis, Know, Believe, Inform, RefProp, Transition, Emph,
]


@dataclass(frozen=True)
class Utterance:
    """Enveloppe racinaire illocutoire (Austin/Searle — Module A)."""
    force: Force
    body: Formula
    speaker: Term
    addressee: Optional[Term]
    ctx: Const
    t: Const
    kind: Optional[PerfKind] = None


@dataclass(frozen=True)
class OutOfCore:
    """Refus honnête hors-noyau : jamais forcé dans une règle logique voisine."""
    category: OutOfCoreCategory
    reason: str
    raw_text: str


ASTNode = Union[Formula, Utterance]


# ==============================================================================
# 5. EXTRACTEURS STRUCTURELS UNIFIÉS
# ==============================================================================
def free_vars(phi: Formula, bound: Optional[frozenset[str]] = None) -> set[Var]:
    b = bound or frozenset()
    match phi:
        case StatePred(_, args, _, _, _) | EventPred(_, args, _, _) | GradedPred(_, args, _, _, _, _) | CatPred(_, args, _, _, _):
            return {a for a in args if isinstance(a, Var) and a.name not in b}
        case RefProp(_, _, _):
            return set()
        case Transition(target, _, _, _):
            return {target} if isinstance(target, Var) and target.name not in b else set()
        case Inform(s, r, body, _, _):
            fvs = free_vars(body, b)
            for t in (s, r):
                if isinstance(t, Var) and t.name not in b:
                    fvs.add(t)
            return fvs
        case Hedge(_, body) | ThresholdProj(body, _) | Not(body) | Box(_, body) | Diamond(_, body) | Prob(body, _, _) | Know(_, body) | Believe(_, body) | Emph(body):
            return free_vars(body, b)
        case Exists(_, var, body) | Forall(_, var, body):
            return free_vars(body, b | {var})
        case And(l, r) | Or(l, r) | Implies(l, r) | Mais(l, r) | Tension(l, r, _):
            return free_vars(l, b) | free_vars(r, b)
        case Changement(l, r, _, _) | Until(l, r, _) | Depuis(l, r, _):
            return free_vars(l, b) | free_vars(r, b)
    return set()


def all_terms(phi: Formula) -> set[Term]:
    match phi:
        case StatePred(_, args, _, _, _) | EventPred(_, args, _, _) | GradedPred(_, args, _, _, _, _) | CatPred(_, args, _, _, _):
            return set(args)
        case RefProp(_, _, _):
            return set()
        case Transition(target, _, _, _):
            return {target}
        case Inform(s, r, body, _, _):
            return {s, r} | all_terms(body)
        case Hedge(_, body) | ThresholdProj(body, _) | Not(body) | Box(_, body) | Diamond(_, body) | Prob(body, _, _) | Emph(body):
            return all_terms(body)
        case Know(a, body) | Believe(a, body):
            return {a} | all_terms(body)
        case Exists(_, _, body) | Forall(_, _, body):
            return all_terms(body)
        case And(l, r) | Or(l, r) | Implies(l, r) | Mais(l, r) | Tension(l, r, _):
            return all_terms(l) | all_terms(r)
        case Changement(l, r, _, _) | Until(l, r, _) | Depuis(l, r, _):
            return all_terms(l) | all_terms(r)
    return set()


def agents_of(phi: Formula) -> set[Term]:
    match phi:
        case StatePred(_, args, _, _, _) | EventPred(_, args, _, _) | GradedPred(_, args, _, _, _, _) | CatPred(_, args, _, _, _):
            return {args[0]} if args and args[0].sort == Sort.A else set()
        case RefProp(_, _, _) | Transition(_, _, _, _):
            return set()
        case Inform(s, r, _, _, _):
            return {t for t in (s, r) if t.sort == Sort.A}
        case Know(a, _) | Believe(a, _):
            return {a}
        case Hedge(_, body) | ThresholdProj(body, _) | Not(body) | Box(_, body) | Diamond(_, body) | Prob(body, _, _) | Exists(_, _, body) | Forall(_, _, body) | Emph(body):
            return agents_of(body)
        case And(l, r) | Or(l, r) | Implies(l, r) | Mais(l, r) | Tension(l, r, _):
            return agents_of(l) | agents_of(r)
        case Changement(l, r, _, _) | Until(l, r, _) | Depuis(l, r, _):
            return agents_of(l) | agents_of(r)
    return set()


def contexts_of(phi: Formula) -> set[Const]:
    match phi:
        case StatePred(_, _, _, k, _) | EventPred(_, _, k, _) | GradedPred(_, _, _, _, k, _) | CatPred(_, _, _, k, _) | RefProp(_, k, _) | Transition(_, k, _, _):
            return {k}
        case Inform(_, _, body, k, _):
            return {k} | contexts_of(body)
        case Prob(body, k, _):
            return {k} | contexts_of(body)
        case Hedge(_, body) | ThresholdProj(body, _) | Not(body) | Box(_, body) | Diamond(_, body) | Know(_, body) | Believe(_, body) | Exists(_, _, body) | Forall(_, _, body) | Emph(body):
            return contexts_of(body)
        case And(l, r) | Or(l, r) | Implies(l, r) | Mais(l, r) | Tension(l, r, _):
            return contexts_of(l) | contexts_of(r)
        case Changement(l, r, _, _) | Until(l, r, _) | Depuis(l, r, _):
            return contexts_of(l) | contexts_of(r)
    return set()


def times_of(phi: Formula) -> set[Const]:
    match phi:
        case StatePred(_, _, _, _, t) | GradedPred(_, _, _, _, _, t) | CatPred(_, _, _, _, t) | RefProp(_, _, t):
            return {t}
        case Transition(_, _, t1, t2):
            return {t1, t2}
        case Inform(_, _, body, _, t):
            return {t} | times_of(body)
        case EventPred(_, _, _, ts):
            return set(ts)
        case Tension(l, r, t):
            return {t} | times_of(l) | times_of(r)
        case Changement(l, r, t1, t2):
            return {t1, t2} | times_of(l) | times_of(r)
        case Until(l, r, ta) | Depuis(l, r, ta):
            return {ta} | times_of(l) | times_of(r)
        case Hedge(_, body) | ThresholdProj(body, _) | Not(body) | Box(_, body) | Diamond(_, body) | Prob(body, _, _) | Know(_, body) | Believe(_, body) | Exists(_, _, body) | Forall(_, _, body) | Emph(body):
            return times_of(body)
        case And(l, r) | Or(l, r) | Implies(l, r) | Mais(l, r):
            return times_of(l) | times_of(r)
    return set()


def effective_degree(phi: Formula) -> Optional[Tuple[Scale, float]]:
    """Calcule le degré scalaire effectif d'une expression graduable (ou None)."""
    match phi:
        case GradedPred(_, _, sc_name, deg, _, _):
            sc = SCALES.get(sc_name)
            return (sc, deg) if sc else None
        case CatPred(name, _, thr, _, _):
            spec = PREDICATES.get(name)
            if not spec or not spec.scale or spec.scale not in SCALES:
                return None
            sc = SCALES[spec.scale]
            d = (sc.lo + sc.theta_faible) / 2.0 if thr == "theta_faible" else (sc.theta_forte + sc.hi) / 2.0
            return (sc, round(d, 4))
        case StatePred(name, _, inten, _, _):
            spec = PREDICATES.get(name)
            if not spec or not spec.scale or spec.scale not in SCALES:
                return None
            sc = SCALES[spec.scale]
            return (sc, lift_intensity(inten, sc))
        case Hedge(op, body):
            inner = effective_degree(body)
            if inner is None:
                return None
            sc, d = inner
            return (sc, apply_hedge_degree(op, d, sc))
    return None
