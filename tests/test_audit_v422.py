# -*- coding: utf-8 -*-
"""
Suite de certification v4.2.2 — Non-régression sur les 5 correctifs d'audit + ⊕ Qualia_opaque(id).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lmh_cosmos.core import (
    Const, Forall, GradedPred, Hedge, HedgeOp, Intensity, Know, PREDICATES,
    PredicateSpec, Prob, Sort, StatePred, ThresholdProj, Var,
    register_predicate,
)
from lmh_cosmos.cosmos import audit_cosmic_purity, expand_cosmos
from lmh_cosmos.parser_qc_naturel import parse_natural_qc
from lmh_cosmos.typecheck import OK, TC, TypeErrorLMH, type_check


def test_1_t22_dynamic_tau_and_recursive():
    # 1a. "je sais que je suis un peu fatigué" -> tau = 0.2176 (PAS 0.70!)
    res = parse_natural_qc("je sais que je suis un peu fatigué")
    assert res.status == "OK", res
    assert isinstance(res.ast, Know)
    assert isinstance(res.ast.body, ThresholdProj)
    assert abs(res.ast.body.tau - 0.2176) < 1e-4, f"tau attendu ~0.2176, reçu {res.ast.body.tau}"
    cos = expand_cosmos(res.ast)
    assert "deg=0.22 ≥ 0.22" in cos, cos

    # 1b. T22 récursif sur conjonction And ("pis")
    res2 = parse_natural_qc("je sais que je suis pas mal fatigué, pis j'ai peur")
    assert res2.status == "OK", f"Échec T22 récursif : {res2}"
    assert type_check(res2.ast) == OK
    print("  [PASS] 1. T22 tau dynamique (0.2176) + projection récursive sur And")


def test_2_prob_scope_under_quantifier():
    k0 = Const("k0", Sort.K)
    t0 = Const("t0", Sort.T)
    x = Var("x", Sort.A)
    y = Var("y", Sort.A)

    # Close sous Forall : doit PASSER
    f_closed = Forall(Sort.A, "x", Prob(StatePred("Peur", (x,), Intensity.NEUTRE, k0, t0), k0, 0.5))
    r_ok = type_check(f_closed)
    assert r_ok == OK, f"Prob sous Forall rejeté à tort : {r_ok}"

    # Variable y non liée : doit être REJETÉ (T5)
    f_open = Forall(Sort.A, "x", Prob(StatePred("Peur", (y,), Intensity.NEUTRE, k0, t0), k0, 0.5))
    r_err = type_check(f_open)
    assert isinstance(r_err, TypeErrorLMH) and r_err.code == TC.T5_PROB_NOT_CLOSED, r_err
    print("  [PASS] 2. Prob lié sous Forall validé + variable libre encore rejetée (T5)")


def test_3_hedge_open_interval_guard():
    a0, k0, t0 = Const("je", Sort.A), Const("k0", Sort.K), Const("t0", Sort.T)
    # Bornes fermées 0.0 et 1.0 interdites sous Hedge (évite écrasement Zadeh)
    for bad_d in (0.0, 1.0):
        h = Hedge(HedgeOp.UN_PEU, GradedPred("Fatigue", (a0,), "fatigue", bad_d, k0, t0))
        r = type_check(h)
        assert isinstance(r, TypeErrorLMH) and r.code == TC.T18_DEGREE_RANGE, r

    # Valeur intérieure (0.50) valide
    h_ok = Hedge(HedgeOp.UN_PEU, GradedPred("Fatigue", (a0,), "fatigue", 0.50, k0, t0))
    assert type_check(h_ok) == OK
    print("  [PASS] 3. Hedge bornes ouvertes (0, 1) appliquées (0.0 et 1.0 rejetés)")


def test_4_dynamic_purity_and_anonymize():
    # 4a. Prédicat enregistré dynamiquement surveillé immédiatement
    custom_name = "NostalgieTestV422"
    register_predicate(PredicateSpec(custom_name, "state", (Sort.A,), None))
    try:
        rep_leak = audit_cosmic_purity(f"Signal(a_1→a_2) : {custom_name}(a_1)")
        assert not rep_leak.is_pure and custom_name in rep_leak.leaked_labels, rep_leak
    finally:
        PREDICATES.pop(custom_name, None)

    # 4b. Zéro mot anglais terrestre résiduel + mode anonymize=True pur sur strict_constants
    je, tu = Const("je", Sort.A), Const("tu", Sort.A)
    k_at, t0 = Const("k_atelier", Sort.K), Const("t0", Sort.T)
    f = StatePred("Peur", (je,), Intensity.FORTE, k_at, t0)
    cos_anon = expand_cosmos(f, anonymize=True)
    pur = audit_cosmic_purity(cos_anon, strict_constants=True)
    assert pur.is_pure, f"Fuite détectée : {pur} dans {cos_anon}"
    assert "threat" not in cos_anon and "k_atelier" not in cos_anon and "je" not in cos_anon
    print(f"  [PASS] 4. Auditeur dynamique + anonymize=True pur : {cos_anon}")


def test_5_qualia_orthogonal_marker():
    a0, a1 = Const("je", Sort.A), Const("tu", Sort.A)
    k0, t0 = Const("k0", Sort.K), Const("t0", Sort.T)
    amour = StatePred("Amour", (a0, a1), Intensity.FORTE, k0, t0)

    cos_q = expand_cosmos(amour, mark_qualia=True)
    assert "⊕ Qualia_opaque(q_" in cos_q, cos_q
    assert audit_cosmic_purity(cos_q).is_pure, cos_q

    cos_no_q = expand_cosmos(amour, mark_qualia=False)
    assert "Qualia_opaque" not in cos_no_q
    print(f"  [PASS] 5. Axe orthogonal ouvert : {cos_q}")


if __name__ == "__main__":
    print("=== CERTIFICATION AUDIT v4.2.2 ===")
    test_1_t22_dynamic_tau_and_recursive()
    test_2_prob_scope_under_quantifier()
    test_3_hedge_open_interval_guard()
    test_4_dynamic_purity_and_anonymize()
    test_5_qualia_orthogonal_marker()
    print("✅ 5/5 TESTS AUDIT v4.2.2 PASSÉS")
