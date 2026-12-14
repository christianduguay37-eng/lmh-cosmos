# -*- coding: utf-8 -*-
"""
LMH-Cosmos v4.0 — Traducteur Cosmique Universel (Québécois ⟷ Mathématiques Universelles)
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)
"""
from .core import (
    ASTNode, And, Believe, Box, CatPred, Changement, Const, Depuis, Diamond,
    Emph, EventPred, Exists, Forall, Force, Formula, GradedPred, Hedge,
    HedgeOp, Implies, Inform, Intensity, Know, Mais, Modal, Not, Or,
    OutOfCore, OutOfCoreCategory, PREDICATES, PerfKind, PredicateSpec, Prob,
    RefProp, SCALES, Scale, Sort, StatePred, Tension, Term, ThresholdProj,
    Transition, Until, Utterance, Var, apply_hedge_degree, effective_degree,
    lift_intensity, register_predicate, register_scale,
)
from .cosmos import (
    BOOTSTRAP_HEADER, COSMIC_DICT, CosmicPurityReport, audit_cosmic_purity,
    expand_cosmos, register_cosmic_concept,
)
from .lang_en import EnglishOutput, compile_en, decode_en
from .lang_qc import (
    RenderOutput, compile_qc, decode_qc, detect_out_of_core, project_discrete,
)
from .normaliseur_qc import (
    AmbiguousToken, DiffEntry, NormalizationResult, Registre, detect_register,
    normalize_qc,
)
from .parser_qc_naturel import NaturalParseResult, parse_natural_qc
from .typecheck import OK, TC, TypeErrorLMH, TypeResult, Valid, type_check
from .wire import WIRE_VERSION, from_wire, to_wire, wire_hash

__version__ = "4.2.1"
__all__ = [
    "ASTNode", "And", "Believe", "Box", "CatPred", "Changement", "Const",
    "Depuis", "Diamond", "Emph", "EventPred", "Exists", "Forall", "Force",
    "Formula", "GradedPred", "Hedge", "HedgeOp", "Implies", "Inform",
    "Intensity", "Know", "Mais", "Modal", "Not", "Or", "OutOfCore",
    "OutOfCoreCategory", "PREDICATES", "PerfKind", "PredicateSpec", "Prob",
    "RefProp", "SCALES", "Scale", "Sort", "StatePred", "Tension", "Term",
    "ThresholdProj", "Transition", "Until", "Utterance", "Var",
    "apply_hedge_degree", "effective_degree", "lift_intensity",
    "register_predicate",
    "register_scale", "BOOTSTRAP_HEADER", "COSMIC_DICT", "CosmicPurityReport",
    "audit_cosmic_purity", "expand_cosmos", "register_cosmic_concept",
    "EnglishOutput", "compile_en", "decode_en",
    "RenderOutput", "compile_qc", "decode_qc", "detect_out_of_core",
    "project_discrete", "AmbiguousToken", "DiffEntry", "NormalizationResult",
    "Registre", "detect_register", "normalize_qc",
    "NaturalParseResult", "parse_natural_qc",
    "OK", "TC", "TypeErrorLMH", "TypeResult", "Valid", "type_check",
    "WIRE_VERSION", "from_wire", "to_wire", "wire_hash",
]
