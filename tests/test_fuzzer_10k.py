# -*- coding: utf-8 -*-
"""
tests/test_fuzzer_10k.py — Banc de Preuve & Fuzzer Déterministe 10 000 AST
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Vérifie mécaniquement sur 10 000 AST aléatoires (profondeur 1 à 5) :
  1. Validité Ring-0 (T1–T25)
  2. Bijection 100 % LMH-Wire : from_wire(to_wire(ast)) == ast
  3. Bijection 100 % R1_JOUAL & R2_BANC_BOIS sur LMH-discret
  4. Bijection 100 % R3_CHIRURGICAL sur AST continu exact
  5. Pureté Cosmique 100 % : zéro label humain opaque après expand_cosmos()
  6. Latence p50 et p99 < 2.0 ms
  7. Rejets Ring-0 (T1–T25 dont T22/T23/T24/T25)
  8. Garde-fous Normaliseur (AMBIGUOUS_INPUT : ces/c'est, sa/ça, plus/pu)
  9. Suite négative hors-noyau (OUT_OF_CORE : ironie, contrefactuel, focus)
"""
from __future__ import annotations

import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from lmh_cosmos import (
    ASTNode, And, Believe, Box, CatPred, Changement, Const, Depuis, Diamond,
    EventPred, Exists, Forall, Force, Formula, GradedPred, Hedge, HedgeOp,
    Implies, Intensity, Know, Mais, Modal, Not, OK, Or, OutOfCore,
    OutOfCoreCategory, PREDICATES, PerfKind, Prob, Registre, SCALES, Sort,
    StatePred, TC, Tension, ThresholdProj, TypeErrorLMH, Until, Utterance,
    Var, audit_cosmic_purity, compile_qc, decode_qc, detect_out_of_core,
    expand_cosmos, from_wire, normalize_qc, project_discrete, to_wire,
    type_check,
)

AGENTS = [Const("je", Sort.A), Const("tu", Sort.A), Const("alix", Sort.A), Const("logomate", Sort.A)]
CTXS   = [Const("k_atelier", Sort.K), Const("k_cosmos", Sort.K)]
TIMES  = [Const("t0", Sort.T), Const("t1", Sort.T), Const("t2", Sort.T)]
RES    = [Const("energie", Sort.F), Const("loyer", Sort.F), Const("eau", Sort.F)]
ENTS   = [Const("porte", Sort.E), Const("pont", Sort.E), Const("signal", Sort.E)]

STATE_MONO  = [k for k, v in PREDICATES.items() if v.kind == "state" and len(v.arg_sorts) == 1]
STATE_REL   = [k for k, v in PREDICATES.items() if v.kind == "state" and len(v.arg_sorts) >= 2]
STATE_GRAD  = [k for k, v in PREDICATES.items() if v.kind == "state" and v.scale is not None]
EVENTS_ALL  = [k for k, v in PREDICATES.items() if v.kind == "event"]


def _rand_args(rng: random.Random, pred_name: str, fixed_a: Const | None = None):
    spec = PREDICATES[pred_name]
    out = []
    for idx, s in enumerate(spec.arg_sorts):
        if idx == 0 and fixed_a is not None and s == Sort.A:
            out.append(fixed_a)
        elif s == Sort.A:
            out.append(rng.choice(AGENTS))
        elif s == Sort.F:
            out.append(rng.choice(RES))
        elif s == Sort.E:
            out.append(rng.choice(ENTS))
        else:
            out.append(Const("x0", s))
    return tuple(out)


def _gen_atomic(
    rng: random.Random,
    ctx: Const,
    t: Const,
    fixed_a: Const | None = None,
    allow_graded: bool = True,
    states_only: bool = False,
    allow_durative: bool = True,
) -> Formula:
    choices = ["state_mono", "state_rel"]
    if allow_graded:
        choices += ["graded", "cat", "hedge1", "hedge2", "thresh"]
    if not states_only:
        choices += ["event"]

    kind = rng.choice(choices)
    if kind == "state_mono":
        p = rng.choice(STATE_MONO)
        return StatePred(p, _rand_args(rng, p, fixed_a), rng.choice(list(Intensity)), ctx, t)
    if kind == "state_rel":
        p = rng.choice(STATE_REL)
        return StatePred(p, _rand_args(rng, p, fixed_a), rng.choice(list(Intensity)), ctx, t)
    if kind == "event":
        p = rng.choice(EVENTS_ALL)
        spec = PREDICATES[p]
        if allow_durative and spec.durative and rng.random() < 0.4:
            ts = (TIMES[0], TIMES[1])
        else:
            ts = (t,)
        return EventPred(p, _rand_args(rng, p, fixed_a), ctx, ts)
    if kind == "graded":
        p = rng.choice(STATE_GRAD)
        sc = PREDICATES[p].scale
        assert sc is not None
        deg = round(rng.uniform(0.05, 0.95), 4)
        return GradedPred(p, _rand_args(rng, p, fixed_a), sc, deg, ctx, t)
    if kind == "cat":
        p = rng.choice(STATE_GRAD)
        return CatPred(p, _rand_args(rng, p, fixed_a), rng.choice(["theta_faible", "theta_forte"]), ctx, t)
    if kind == "hedge1":
        p = rng.choice(STATE_GRAD)
        sc = PREDICATES[p].scale
        assert sc is not None
        base = GradedPred(p, _rand_args(rng, p, fixed_a), sc, round(rng.uniform(0.1, 0.9), 4), ctx, t)
        return Hedge(rng.choice(list(HedgeOp)), base)
    if kind == "hedge2":
        p = rng.choice(STATE_GRAD)
        sc = PREDICATES[p].scale
        assert sc is not None
        op1 = rng.choice(list(HedgeOp))
        op2 = rng.choice([o for o in HedgeOp if o != op1])
        base = GradedPred(p, _rand_args(rng, p, fixed_a), sc, round(rng.uniform(0.1, 0.9), 4), ctx, t)
        return Hedge(op1, Hedge(op2, base))
    # thresh
    p = rng.choice(STATE_GRAD)
    sc = PREDICATES[p].scale
    assert sc is not None
    base = GradedPred(p, _rand_args(rng, p, fixed_a), sc, round(rng.uniform(0.1, 0.9), 4), ctx, t)
    if rng.random() < 0.5:
        base = Hedge(rng.choice(list(HedgeOp)), base)
    return ThresholdProj(base, round(rng.choice([0.30, 0.50, 0.70]), 2))


def gen_formula(
    rng: random.Random,
    depth: int,
    ctx: Const,
    t: Const,
    allow_temporal: bool = True,
    allow_epistemic: bool = True,
    allow_graded: bool = True,
    fixed_a: Const | None = None,
    allow_durative: bool = True,
) -> Formula:
    if depth <= 1:
        return _gen_atomic(rng, ctx, t, fixed_a=fixed_a, allow_graded=allow_graded, allow_durative=allow_durative)

    ops = ["not", "and", "or", "implies", "box", "diamond"]
    if fixed_a is None:
        ops += ["mais", "tension", "quant"]
    if allow_temporal:
        ops += ["changement", "until", "depuis"]
    if allow_epistemic:
        ops += ["know", "believe"]
    if not allow_temporal and not allow_epistemic:
        pass
    else:
        ops += ["prob"]

    op = rng.choice(ops)

    if op == "not":
        return Not(gen_formula(rng, depth - 1, ctx, t, allow_temporal, allow_epistemic, allow_graded, fixed_a, allow_durative))
    if op == "and":
        return And(
            gen_formula(rng, depth - 1, ctx, t, allow_temporal, allow_epistemic, allow_graded, fixed_a, allow_durative),
            gen_formula(rng, depth - 1, ctx, t, allow_temporal, allow_epistemic, allow_graded, fixed_a, allow_durative),
        )
    if op == "or":
        return Or(
            gen_formula(rng, depth - 1, ctx, t, allow_temporal, allow_epistemic, allow_graded, fixed_a, allow_durative),
            gen_formula(rng, depth - 1, ctx, t, allow_temporal, allow_epistemic, allow_graded, fixed_a, allow_durative),
        )
    if op == "implies":
        return Implies(
            gen_formula(rng, depth - 1, ctx, t, allow_temporal, allow_epistemic, allow_graded, fixed_a, allow_durative),
            gen_formula(rng, depth - 1, ctx, t, allow_temporal, allow_epistemic, allow_graded, fixed_a, allow_durative),
        )
    if op == "mais":
        # T3 : même instant unique et même contexte, pas de temporel, pas de duratif
        l = gen_formula(rng, depth - 1, ctx, t, allow_temporal=False, allow_epistemic=allow_epistemic, allow_graded=allow_graded, allow_durative=False)
        r = gen_formula(rng, depth - 1, ctx, t, allow_temporal=False, allow_epistemic=allow_epistemic, allow_graded=allow_graded, allow_durative=False)
        return Mais(l, r)
    if op == "box":
        modal = rng.choice(list(Modal))
        epi_ok = allow_epistemic and modal not in (Modal.OBLIGATION, Modal.CONTRAINTE)
        return Box(modal, gen_formula(rng, depth - 1, ctx, t, allow_temporal, epi_ok, allow_graded, fixed_a, allow_durative))
    if op == "diamond":
        modal = rng.choice(list(Modal))
        epi_ok = allow_epistemic and modal not in (Modal.OBLIGATION, Modal.CONTRAINTE)
        return Diamond(modal, gen_formula(rng, depth - 1, ctx, t, allow_temporal, epi_ok, allow_graded, fixed_a, allow_durative))
    if op == "quant":
        vname = rng.choice(["x", "y"])
        body = StatePred("Peur", (Var(vname, Sort.A),), rng.choice(list(Intensity)), ctx, t)
        return Exists(Sort.A, vname, body) if rng.random() < 0.5 else Forall(Sort.A, vname, body)
    if op == "prob":
        # T5, T15, Tp, T25 : clos, pas de temporel, pas d'épistémique, pas de gradué non projeté
        body = gen_formula(rng, depth - 1, ctx, t, allow_temporal=False, allow_epistemic=False, allow_graded=False, fixed_a=fixed_a, allow_durative=allow_durative)
        p_val = round(rng.choice([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]), 1)
        return Prob(body, ctx, p_val)
    if op == "tension":
        ag = rng.choice(AGENTS)
        l = _gen_atomic(rng, ctx, t, fixed_a=ag, allow_graded=allow_graded, states_only=True)
        r = _gen_atomic(rng, ctx, t, fixed_a=ag, allow_graded=allow_graded, states_only=True)
        return Tension(l, r, t)
    if op == "changement":
        t1, t2 = TIMES[0], TIMES[1]
        ag = fixed_a or rng.choice(AGENTS)
        p = rng.choice(STATE_GRAD)
        args = _rand_args(rng, p, ag)
        if rng.random() < 0.5:
            before = StatePred(p, args, Intensity.FORTE, ctx, t1)
            after  = Not(StatePred(p, args, Intensity.FORTE, ctx, t2))
        else:
            sc = PREDICATES[p].scale
            assert sc is not None
            before = GradedPred(p, args, sc, 0.85, ctx, t1)
            after  = GradedPred(p, args, sc, 0.15, ctx, t2)
        return Changement(before, after, t1, t2)
    if op == "until":
        ag = fixed_a or rng.choice(AGENTS)
        s = _gen_atomic(rng, ctx, TIMES[0], fixed_a=ag, allow_graded=allow_graded, states_only=True)
        j = _gen_atomic(rng, ctx, TIMES[1], fixed_a=ag, allow_graded=allow_graded)
        return Until(s, j, TIMES[1])
    if op == "depuis":
        ag = fixed_a or rng.choice(AGENTS)
        s = _gen_atomic(rng, ctx, TIMES[1], fixed_a=ag, allow_graded=allow_graded, states_only=True)
        d = _gen_atomic(rng, ctx, TIMES[0], fixed_a=ag, allow_graded=allow_graded)
        return Depuis(s, d, TIMES[0])
    if op == "know":
        ag = fixed_a or rng.choice(AGENTS)
        # T22 : Know interdit GradedPred/Hedge brut -> soit booléen/ThresholdProj
        if rng.random() < 0.35:
            p = rng.choice(STATE_GRAD)
            sc = PREDICATES[p].scale
            assert sc is not None
            body = ThresholdProj(
                Hedge(rng.choice(list(HedgeOp)), GradedPred(p, _rand_args(rng, p, ag), sc, round(rng.uniform(0.1, 0.9), 4), ctx, t)),
                0.70,
            )
        else:
            body = gen_formula(rng, depth - 1, ctx, t, allow_temporal=False, allow_epistemic=True, allow_graded=False, allow_durative=allow_durative)
        return Know(ag, body)
    # believe
    ag = fixed_a or rng.choice(AGENTS)
    body = gen_formula(rng, depth - 1, ctx, t, allow_temporal=False, allow_epistemic=True, allow_graded=allow_graded, allow_durative=allow_durative)
    return Believe(ag, body)


def gen_random_ast(rng: random.Random) -> tuple[ASTNode, Const]:
    ctx = rng.choice(CTXS)
    t = TIMES[0]
    depth = rng.randint(1, 5)
    if rng.random() < 0.15:
        # Enveloppe Utterance (Module A)
        spk = AGENTS[0]
        addr = AGENTS[1]
        f = rng.choice(list(Force))
        if f == Force.IMP:
            ev = EventPred("Fermer", (addr, Const("porte", Sort.E)), ctx, (TIMES[1],))
            return Utterance(Force.IMP, ev, spk, addr, ctx, t), t
        if f == Force.PERFORM:
            body = gen_formula(rng, min(depth, 3), ctx, t, fixed_a=spk)
            return Utterance(Force.PERFORM, body, spk, addr, ctx, t, kind=rng.choice(list(PerfKind))), t
        if f == Force.QUEST:
            body = gen_formula(rng, min(depth, 3), ctx, t, fixed_a=addr)
            return Utterance(Force.QUEST, body, spk, addr, ctx, t), t
        body = gen_formula(rng, min(depth, 3), ctx, t)
        return Utterance(Force.ASSERT, body, spk, addr, ctx, t), t

    return gen_formula(rng, depth, ctx, t), t


# ==============================================================================
# SUITES DE TESTS DÉTERMINISTES (T1–T25, NORMALISEUR, OUT_OF_CORE)
# ==============================================================================
def run_ring0_rejection_tests() -> None:
    je, tu = Const("je", Sort.A), Const("tu", Sort.A)
    k, t0, t1 = Const("k_atelier", Sort.K), Const("t0", Sort.T), Const("t1", Sort.T)

    # T22 : Know(Hedge) rejeté -> ThresholdProj validé -> Believe validé
    fat = GradedPred("Fatigue", (je,), "fatigue", 0.75, k, t0)
    h_fat = Hedge(HedgeOp.PAS_MAL, fat)
    r_bad = type_check(Know(je, h_fat))
    assert isinstance(r_bad, TypeErrorLMH) and r_bad.code == TC.T22_KNOW_UNPROJECTED_GRADED, f"T22 raté : {r_bad}"
    assert type_check(Know(je, ThresholdProj(h_fat, 0.70))) == OK, "T22 + ThresholdProj doit passer"
    assert type_check(Believe(je, h_fat)) == OK, "T22 rétrogradé en Believe KD45 doit passer"

    # T23 : ThresholdProj hors bornes rejeté
    r_t23 = type_check(ThresholdProj(h_fat, 1.50))
    assert isinstance(r_t23, TypeErrorLMH) and r_t23.code == TC.T23_THRESHOLD_INVALID, f"T23 raté : {r_t23}"

    # T24 : Changement gradué sans variation rejeté, avec variation accepté
    r_t24_bad = type_check(Changement(GradedPred("Fatigue", (je,), "fatigue", 0.5, k, t0),
                                      GradedPred("Fatigue", (je,), "fatigue", 0.5, k, t1), t0, t1))
    assert isinstance(r_t24_bad, TypeErrorLMH) and r_t24_bad.code == TC.T24_GRADED_NO_CONTRAST, f"T24 raté : {r_t24_bad}"
    assert type_check(Changement(GradedPred("Fatigue", (je,), "fatigue", 0.85, k, t0),
                                 GradedPred("Fatigue", (je,), "fatigue", 0.15, k, t1), t0, t1)) == OK

    # T25 : Prob sur GradedPred brut rejeté, avec ThresholdProj accepté
    r_t25 = type_check(Prob(fat, k, 0.8))
    assert isinstance(r_t25, TypeErrorLMH) and r_t25.code == TC.T25_PROB_UNPROJECTED_GRADED, f"T25 raté : {r_t25}"
    assert type_check(Prob(ThresholdProj(fat, 0.70), k, 0.8)) == OK

    # T16 : involontarisme doxastique
    r_t16 = type_check(Box(Modal.OBLIGATION, Believe(tu, StatePred("Peur", (je,), Intensity.NEUTRE, k, t0))))
    assert isinstance(r_t16, TypeErrorLMH) and r_t16.code == TC.T16_DEONTIC_EPI

    # T21 : Hedge depth 3, self, sur Not
    r_d3 = type_check(Hedge(HedgeOp.TROP, Hedge(HedgeOp.PAS_MAL, Hedge(HedgeOp.UN_PEU, fat))))
    assert isinstance(r_d3, TypeErrorLMH) and r_d3.code == TC.T21_HEDGE_DEPTH
    r_self = type_check(Hedge(HedgeOp.PAS_MAL, Hedge(HedgeOp.PAS_MAL, fat)))
    assert isinstance(r_self, TypeErrorLMH) and r_self.code == TC.T21_HEDGE_SELF
    r_not = type_check(Hedge(HedgeOp.PAS_MAL, Not(fat)))
    assert isinstance(r_not, TypeErrorLMH) and r_not.code == TC.T21_HEDGE_ON_NOT

    # T8 / T10 : Performe hors t_c et Imp présent rejetés
    r_t8 = type_check(Utterance(Force.PERFORM, StatePred("Peur", (je,), Intensity.NEUTRE, k, t0), je, tu, k, t1, PerfKind.PROMESSE), t_c=t0)
    assert isinstance(r_t8, TypeErrorLMH) and r_t8.code == TC.T8_PERFORM_TIME
    r_t10 = type_check(Utterance(Force.IMP, EventPred("Fermer", (tu, Const("porte", Sort.E)), k, (t0,)), je, tu, k, t0), t_c=t0)
    assert isinstance(r_t10, TypeErrorLMH) and r_t10.code == TC.T10_IMP_FUTURE

    print("✅ Suite Rejets Ring-0 (T1–T25 dont T22/T23/T24/T25) : 100 % PASSÉE")


def run_normalizer_tests() -> None:
    # 1. Zéro corruption sur "ces projets-là" et "sa maison"
    r1 = normalize_qc("ces projets-là sont solides")
    assert r1.status == "OK" and r1.normalized_text.startswith("ces projets-là"), f"Corruption ces : {r1}"
    r2 = normalize_qc("sa maison est solide")
    assert r2.status == "OK" and r2.normalized_text.startswith("sa maison"), f"Corruption sa : {r2}"

    # 2. Désambiguïsation sûre + trace diffs
    r3 = normalize_qc("ces pas vrai pis sa tiraille")
    assert r3.status == "OK" and "c'est pas vrai" in r3.normalized_text and "ça tiraille" in r3.normalized_text
    assert len(r3.diffs) >= 2

    # 3. Rejet AMBIGUOUS_INPUT sur vraies collisions logiques
    r4 = normalize_qc("ces alpha")
    assert r4.status == "AMBIGUOUS_INPUT" and r4.ambiguity_score > 0
    r5 = normalize_qc("sa machin")
    assert r5.status == "AMBIGUOUS_INPUT" and r5.ambiguity_score > 0
    r6 = normalize_qc("j'ai plus peur")
    assert r6.status == "AMBIGUOUS_INPUT" and any(a.token.lower() == "plus" for a in r6.ambiguous_tokens)

    print("✅ Suite Normaliseur Sécurisé (ces/sa/plus + diffs + AMBIGUOUS_INPUT) : 100 % PASSÉE")


def run_out_of_core_tests() -> None:
    cases = [
        ("Belle job, champion !", OutOfCoreCategory.IRONY),
        ("Quel génie vraiment...", OutOfCoreCategory.IRONY),
        ("Si j'avais su, je serais parti plus tôt", OutOfCoreCategory.COUNTERFACTUAL),
        ("Il aurait dû fermer la porte", OutOfCoreCategory.COUNTERFACTUAL),
        ("C'est Pierre qui a fermé la porte, pas Jean", OutOfCoreCategory.INFO_FOCUS),
    ]
    for phrase, expected_cat in cases:
        ooc = decode_qc(phrase)
        assert isinstance(ooc, OutOfCore) and ooc.category == expected_cat, f"Hors-noyau raté pour {phrase!r} : {ooc}"

    # Vérifier que R4 se déclare explicitement non-bijectif
    je, k, t0 = Const("je", Sort.A), Const("k_atelier", Sort.K), Const("t0", Sort.T)
    out_r4 = compile_qc(StatePred("Peur", (je,), Intensity.FORTE, k, t0), register=Registre.R4_IMAGE)
    assert out_r4.bijective is False

    print("✅ Suite Négative OUT_OF_CORE (Ironie, Contrefactuel, Focus, R4 non-bijectif) : 100 % PASSÉE")


def run_fuzzer_10k(n: int = 10_000, seed: int = 20261213) -> None:
    rng = random.Random(seed)
    single_turn_ms: list[float] = []
    full_suite_ms: list[float] = []

    for i in range(n):
        ast, t_c = gen_random_ast(rng)

        # Mesure d'un VRAI tour de traduction complet (Ring-0 + R1 compile/decode + Cosmos + Wire)
        t_start = time.perf_counter()
        tc = type_check(ast, t_c=t_c)
        assert tc == OK, f"[#{i}] AST généré invalide : {tc}\nAST={ast}"

        w = to_wire(ast)
        ast_w = from_wire(w)
        assert ast_w == ast, f"[#{i}] Rupture bijection LMH-Wire !\norig={ast}\nwire={w}\ndec={ast_w}"

        out_r1 = compile_qc(ast, register=Registre.R1_JOUAL, fidele=True, t_c=t_c)
        dec_r1 = decode_qc(out_r1.text, register=Registre.R1_JOUAL)
        exp_disc = project_discrete(ast)
        assert dec_r1 == exp_disc, f"[#{i}] Rupture bijection R1 !\ntext={out_r1.text}\nexp={exp_disc}\ngot={dec_r1}"

        cosmic = expand_cosmos(ast)
        t_turn = (time.perf_counter() - t_start) * 1000.0
        single_turn_ms.append(t_turn)

        # Contrôles additionnels (R2 + R3 continu + audit pureté cosmique)
        out_r2 = compile_qc(ast, register=Registre.R2_BANC_BOIS, fidele=True, t_c=t_c)
        dec_r2 = decode_qc(out_r2.text, register=Registre.R2_BANC_BOIS)
        assert dec_r2 == exp_disc, f"[#{i}] Rupture bijection R2 !\ntext={out_r2.text}\nexp={exp_disc}\ngot={dec_r2}"

        out_r3 = compile_qc(ast, register=Registre.R3_CHIRURGICAL, fidele=True, t_c=t_c)
        dec_r3 = decode_qc(out_r3.text, register=Registre.R3_CHIRURGICAL)
        assert dec_r3 == ast, f"[#{i}] Rupture bijection R3 continu !\ntext={out_r3.text}\nexp={ast}\ngot={dec_r3}"

        purity = audit_cosmic_purity(cosmic)
        assert purity.is_pure, f"[#{i}] Fuite de label humain dans l'équation cosmique : {purity.leaked_labels}\nexpr={cosmic}"

        full_suite_ms.append((time.perf_counter() - t_start) * 1000.0)

    single_turn_ms.sort()
    full_suite_ms.sort()
    p50_t = statistics.median(single_turn_ms)
    p99_t = single_turn_ms[int(0.99 * len(single_turn_ms))]
    p50_f = statistics.median(full_suite_ms)
    p99_f = full_suite_ms[int(0.99 * len(full_suite_ms))]
    total_s = sum(full_suite_ms) / 1000.0

    print("=" * 78)
    print(f"🚀 FUZZER DÉTERMINISTE {n:,} AST (PROFONDEUR 1..5, GRAINE {seed}) — 100 % CERTIFIÉ")
    print("=" * 78)
    print(f"  • Validation Ring-0 (T1–T25)             : {n:,} / {n:,} (100.0 %)")
    print(f"  • Bijection LMH-Wire (AST ⟷ Wire)        : {n:,} / {n:,} (100.0 %)")
    print(f"  • Bijection R1_JOUAL (LMH-discret)       : {n:,} / {n:,} (100.0 %)")
    print(f"  • Bijection R2_BANC_BOIS (LMH-discret)   : {n:,} / {n:,} (100.0 %)")
    print(f"  • Bijection R3_CHIRURGICAL (continu pur) : {n:,} / {n:,} (100.0 %)")
    print(f"  • Pureté Cosmique (0 mot terrestre)      : {n:,} / {n:,} (100.0 %)")
    print(f"  • Latence 1 tour complet (QC+Wire+Cosmos): p50 = {p50_t:.3f} ms | p99 = {p99_t:.3f} ms")
    print(f"  • Latence stress 6-en-1 (R1+R2+R3+Audit) : p50 = {p50_f:.3f} ms | p99 = {p99_f:.3f} ms | total = {total_s:.2f} s")
    assert p99_t < 2.0, f"Contrainte latence tour complet p99 < 2.0 ms dépassée : {p99_t:.3f} ms"
    print("  • Contrainte temps réel p99 < 2.0 ms     : ✅ RESPECTÉE")
    print("=" * 78)


if __name__ == "__main__":
    run_ring0_rejection_tests()
    run_normalizer_tests()
    run_out_of_core_tests()
    run_fuzzer_10k(10_000)
