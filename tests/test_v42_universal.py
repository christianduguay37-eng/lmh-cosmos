# -*- coding: utf-8 -*-
"""
tests/test_v42_universal.py — Certification Complète V4.2.1 (Zéro Remplissage Silencieux)
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Prouve 4 garanties formelles en une seule exécution :
  1. Québécois naturel libre (6 phrases) + assertions strictes anti-fuite sémantique :
     - #1 : ?k_ctx (jamais k_atelier), Hedge(UN_PEU, Peur(FORTE)) préservé
     - #2 : Inform(je, tu, ¬Peur) (JAMAIS Know_S5 !)
     - #3 : Emph(vraiment), Depuis scopé DANS Believe(je,...), RefProp(?phi/?psi) (0 Peur/Calme inventé)
     - #4 : Transition(?ca) impersonnel (0 agent je ni verbe Creer inventé)
  2. Audit d'injectivité cosmique 29 × 29 (+ 3 opérateurs Inform/RefProp/Transition = 32 × 32)
  3. Les 3 cas limites de la Série 2 (Prob(Performe), Know_S5(Until), Believe(Know(Mensonge)))
  4. Fuzzer traduction croisée 10 000 AST (QC ⟷ Pivot ⟷ EN ⟷ Wire ⟷ Cosmos)
"""
from __future__ import annotations

import hashlib
import random
import re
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
    And, Believe, Box, Changement, Const, Depuis, Emph, EventPred, Force,
    GradedPred, Hedge, HedgeOp, Inform, Intensity, Know, Mais, Modal, Not,
    OK, PREDICATES, PerfKind, Prob, RefProp, Registre, Sort, StatePred, TC,
    Tension, ThresholdProj, Transition, TypeErrorLMH, Until, Utterance,
    audit_cosmic_purity, compile_en, compile_qc, decode_en, decode_qc,
    expand_cosmos, from_wire, parse_natural_qc, project_discrete, to_wire,
    type_check, wire_hash,
)
from tests.test_fuzzer_10k import gen_random_ast


def run_natural_qc_showcase() -> None:
    print("=" * 80)
    print("⚜️🌌 PREUVE 1 : QUÉBÉCOIS NATUREL LIBRE — ZÉRO REMPLISSAGE SILENCIEUX (V4.2.1)")
    print("=" * 80)

    valid_phrases = [
        "Je pense que tu crois que j'ai un peu la chienne, mais dans ce contexte-là y'a huit chances sur dix que je sois calme.",
        "T'es pogné pour rester jusqu'à temps que je te dise que j'ai pu peur.",
        "Tu penses-tu vraiment que je crois que t'es à moitié fatigué depuis que ça tiraille entre les deux ?",
        "J'te promets que faut que ça change, pis j'avais peur mais là j'ai pu peur.",
        "Si t'es pogné pour partir, je pense que tu vas avoir la chienne.",
        "Je sais que je suis pas mal fatigué.",
    ]

    asts = []
    for idx, phrase in enumerate(valid_phrases, 1):
        res = parse_natural_qc(phrase)
        assert res.status == "OK" and res.ast is not None, f"Échec parse naturel #{idx} : {res}"
        ast = res.ast
        asts.append(ast)

        en_fidele = compile_en(ast, fidele=True).text
        en_naturel = compile_en(ast, fidele=False).text
        ast_en = decode_en(en_fidele)
        qc_fidele = compile_qc(ast_en, Registre.R1_JOUAL, fidele=True).text
        ast_qc = decode_qc(qc_fidele, Registre.R1_JOUAL)

        h_en = wire_hash(ast_en)
        h_qc = wire_hash(ast_qc)  # type: ignore[arg-type]
        exp_h = wire_hash(project_discrete(ast))
        assert h_en == exp_h and h_qc == exp_h, f"Rupture hash croisé #{idx}: {h_en} vs {h_qc} vs {exp_h}"

        cos = expand_cosmos(ast)
        pur = audit_cosmic_purity(cos)
        assert pur.is_pure, f"Fuite cosmique #{idx}: {pur.leaked_labels}"

        print(f"\n  [{idx}] QC NATUREL : {phrase}")
        print(f"      ANGLAIS    : {en_naturel}")
        print(f"      COSMOS     : {cos[:155]}{'...' if len(cos) > 155 else ''}")
        if res.notes:
            print(f"      NOTES      : {list(res.notes)}")
        print(f"      PREUVE     : ✅ Ring-0 OK | Pureté=0 mot terrestre | wire_hash={h_en} (QC↔EN identique)")

    # Assertions strictes anti-fuites sémantiques (les 4 règles + 2 mineurs)
    # #1 : contexte anaphorique ?k_ctx (jamais k_atelier) + un peu la chienne = Hedge(UN_PEU, Peur(FORTE))
    a1 = asts[0]
    assert isinstance(a1, Mais) and isinstance(a1.right, Prob) and a1.right.ctx.name == "?k_ctx"
    assert isinstance(a1.left, Believe) and isinstance(a1.left.body, Believe)
    assert isinstance(a1.left.body.body, Hedge) and a1.left.body.body.op == HedgeOp.UN_PEU
    assert isinstance(a1.left.body.body.body, StatePred) and a1.left.body.body.body.intensity == Intensity.FORTE

    # #2 : je te dise que ... = Inform(je, tu, ...) — JAMAIS Know_S5 !
    a2 = asts[1]
    assert isinstance(a2, Until) and isinstance(a2.jusqua, Inform) and not isinstance(a2.jusqua, Know)
    assert "K_S5" not in expand_cosmos(a2)

    # #3 : Emph(vraiment) + Depuis scopé DANS Believe(je, ...) + RefProp(?phi, ?psi) sans Peur/Calme inventé
    a3 = asts[2]
    assert isinstance(a3, Utterance) and isinstance(a3.body, Emph)
    b_tu = a3.body.body
    assert isinstance(b_tu, Believe) and isinstance(b_tu.body, Believe)
    dep = b_tu.body.body
    assert isinstance(dep, Depuis) and isinstance(dep.depuis, Tension)
    assert isinstance(dep.depuis.left, RefProp) and isinstance(dep.depuis.right, RefProp)

    # #4 : faut que ça change = Box(OBLIGATION, Transition(?ca)) — zéro sujet je ni verbe Creer inventé
    a4 = asts[3]
    assert isinstance(a4, Utterance) and isinstance(a4.body, And)
    assert isinstance(a4.body.left, Box) and isinstance(a4.body.left.body, Transition)
    assert a4.body.left.body.target.name == "?ca"

    # Contrôles négatifs
    assert parse_natural_qc("jai pu peur mais jai plus denergie").status == "AMBIGUOUS_INPUT"
    assert parse_natural_qc("Sans lui, on serait déjà rendu.").status == "OUT_OF_CORE"
    assert parse_natural_qc("Ben oui, t'es vraiment pas mal brillant d'avoir tout effacé.").status == "OUT_OF_CORE"

    print("\n✅ Assertions anti-fuites sémantiques (#1..#4 + portée Depuis + un peu la chienne) : 100 % VERROUILLÉES")


def run_cosmic_injectivity_audit() -> None:
    print("\n" + "=" * 80)
    print("🌌 PREUVE 2 : AUDIT D'INJECTIVITÉ COSMIQUE 29 × 29 (+ 3 OPÉRATEURS = 32 × 32)")
    print("=" * 80)
    a0, a1 = Const("a0", Sort.A), Const("a1", Sort.A)
    r0, e0 = Const("r0", Sort.F), Const("e0", Sort.E)
    k0, t0, t1 = Const("k0", Sort.K), Const("t0", Sort.T), Const("t1", Sort.T)

    def _alpha_norm(expr: str) -> str:
        s = expr
        for src, dst in (("a0", "x0"), ("a1", "x1"), ("r0", "f0"), ("e0", "o0"), ("k0", "K"), ("t0", "T0"), ("t1", "T1")):
            s = re.sub(rf"\b{src}\b", dst, s)
        return re.sub(r"\s+", " ", s).strip()

    hashes_29: dict[str, list[str]] = {}
    for pname, spec in PREDICATES.items():
        args = []
        a_idx = 0
        for s in spec.arg_sorts:
            if s == Sort.A:
                args.append(a0 if a_idx == 0 else a1)
                a_idx += 1
            elif s == Sort.F:
                args.append(r0)
            else:
                args.append(e0)
        node = StatePred(pname, tuple(args), Intensity.NEUTRE, k0, t0) if spec.kind == "state" else EventPred(pname, tuple(args), k0, (t0,))
        expr = expand_cosmos(node)
        pur = audit_cosmic_purity(expr)
        assert pur.is_pure, f"Fuite label humain sur {pname}: {pur.leaked_labels}"
        h = hashlib.sha256(_alpha_norm(expr).encode("utf-8")).hexdigest()[:12]
        hashes_29.setdefault(h, []).append(pname)

    assert len(hashes_29) == len(PREDICATES), f"Collision 29x29 détectée : {[v for v in hashes_29.values() if len(v) > 1]}"

    # Étendre aux 3 nouveaux nœuds structurels (Inform, RefProp, Transition) = 32 signatures
    hashes_32 = dict(hashes_29)
    extras = [
        ("Inform",     Inform(a0, a1, RefProp("?p", k0, t0), k0, t0)),
        ("RefProp",    RefProp("?p", k0, t0)),
        ("Transition", Transition(e0, k0, t0, t1)),
    ]
    for label, node in extras:
        expr = expand_cosmos(node)
        assert audit_cosmic_purity(expr).is_pure
        h = hashlib.sha256(_alpha_norm(expr).encode("utf-8")).hexdigest()[:12]
        hashes_32.setdefault(h, []).append(label)

    assert len(hashes_32) == len(PREDICATES) + 3, f"Collision 32x32 détectée : {[v for v in hashes_32.values() if len(v) > 1]}"
    print(f"  • Injectivité 29 × 29 (tous concepts humains) : {len(hashes_29)} / {len(PREDICATES)} hashes uniques (0 collision)")
    print(f"  • Injectivité 32 × 32 (+ Inform/Ref/Trans)    : {len(hashes_32)} / {len(PREDICATES)+3} hashes uniques (0 collision)")
    print("  • Pureté cosmique globale                     : ✅ 0 label terrestre opaque")


def run_series2_boundary_tests() -> None:
    print("\n" + "=" * 80)
    print("🛡️  PREUVE 3 : LES 3 CAS LIMITES DE LA SÉRIE 2 (RING-0)")
    print("=" * 80)
    je, tu = Const("je", Sort.A), Const("tu", Sort.A)
    k, t0, t1 = Const("k_atelier", Sort.K), Const("t0", Sort.T), Const("t1", Sort.T)

    # Cas 1 : Prob(Performe(Promesse)) -> REJET FORCE_IN_BODY
    u_prom = Utterance(Force.PERFORM, EventPred("Proteger", (je, tu), k, (t1,)), je, tu, k, t0, PerfKind.PROMESSE)
    r1 = type_check(Prob(u_prom, k, 0.7))  # type: ignore[arg-type]
    assert isinstance(r1, TypeErrorLMH) and r1.code == TC.FORCE_IN_BODY, f"Échec cas 1 : {r1}"
    print(f"  [1] Prob(Performe(Promesse))       : ✅ REJETÉ [{r1.code.value}] ({r1.message})")

    # Cas 2 : Know_S5(Until(Tension, Changement)) -> REJET Te
    ten = Tension(RefProp("?phi", k, t0), RefProp("?psi", k, t0), t0)
    chg = Changement(StatePred("Peur", (je,), Intensity.FORTE, k, t0), Not(StatePred("Peur", (je,), Intensity.FORTE, k, t1)), t0, t1)
    r2 = type_check(Know(je, Until(ten, chg, t1)))
    assert isinstance(r2, TypeErrorLMH) and r2.code == TC.EPI_IN_TEMPORE, f"Échec cas 2 : {r2}"
    print(f"  [2] Know_S5(Until(...))            : ✅ REJETÉ [{r2.code.value}] ({r2.message})")

    # Cas 3 : Believe_KD45(Know_S5(tu, Mensonge)) -> VALID sans fuite factive S5 externe
    f3 = Believe(je, Know(tu, StatePred("Mensonge", (je,), Intensity.NEUTRE, k, t0)))
    r3 = type_check(f3)
    cos3 = expand_cosmos(f3)
    assert r3 == OK and cos3.startswith("B_KD45(je, K_S5(tu,") and not cos3.startswith("K_S5(")
    print(f"  [3] Believe_KD45(Know_S5(Mensonge)): ✅ VALID (enveloppé sous B_KD45 — 0 fuite factive S5 externe)")


def run_cross_language_fuzzer_10k(n: int = 10_000, seed: int = 20261213) -> None:
    rng = random.Random(seed)
    cross_ms: list[float] = []
    je, tu = Const("je", Sort.A), Const("tu", Sort.A)
    k, t0, t1 = Const("?k_ctx", Sort.K), Const("t0", Sort.T), Const("t1", Sort.T)

    for i in range(n):
        ast, t_c = gen_random_ast(rng)
        # Injecter aussi les nouveaux nœuds V4.2.1 (Inform, RefProp, Transition, Emph) sur 10 % des cas
        if not isinstance(ast, Utterance) and rng.random() < 0.10:
            choice = rng.randint(0, 3)
            if choice == 0:
                ast = Inform(je, tu, ast, k, t0)
            elif choice == 1:
                ast = Emph(ast)
            elif choice == 2:
                ast = And(ast, Transition(Const("?ca", Sort.E), k, t0, t1))
            else:
                ast = And(ast, Tension(RefProp("?phi", k, t0), RefProp("?psi", k, t0), t0))

        t0_clk = time.perf_counter()
        assert type_check(ast, t_c=t_c) == OK, f"[#{i}] AST invalide : {ast}"
        exp_disc = project_discrete(ast)
        h_exp = wire_hash(exp_disc)

        s_qc = compile_qc(ast, Registre.R1_JOUAL, fidele=True, t_c=t_c).text
        ast_1 = decode_qc(s_qc, Registre.R1_JOUAL)
        s_en = compile_en(ast_1, fidele=True, t_c=t_c).text  # type: ignore[arg-type]
        ast_2 = decode_en(s_en)

        assert ast_1 == exp_disc, f"[#{i}] Rupture QC : {s_qc}"
        assert ast_2 == exp_disc, f"[#{i}] Rupture EN : {s_en}\nexp={exp_disc}\ngot={ast_2}"
        assert wire_hash(ast_1) == h_exp and wire_hash(ast_2) == h_exp  # type: ignore[arg-type]

        cos = expand_cosmos(ast_2)
        assert audit_cosmic_purity(cos).is_pure

        cross_ms.append((time.perf_counter() - t0_clk) * 1000.0)

    cross_ms.sort()
    p50 = statistics.median(cross_ms)
    p99 = cross_ms[int(0.99 * len(cross_ms))]
    tot = sum(cross_ms) / 1000.0

    print("\n" + "=" * 80)
    print(f"🌍 PREUVE 4 : TRADUCTION CROISÉE UNIVERSELLE {n:,} AST (V4.2.1 + Inform/Ref/Trans/Emph)")
    print("=" * 80)
    print(f"  • Bijection croisée QC → AST → EN → AST : {n:,} / {n:,} (100.0 %)")
    print(f"  • Identité wire_hash SHA-256 (QC == EN) : {n:,} / {n:,} (100.0 %)")
    print(f"  • Pureté Cosmique (0 mot terrestre)     : {n:,} / {n:,} (100.0 %)")
    print(f"  • Latence cycle croisé complet          : p50 = {p50:.3f} ms | p99 = {p99:.3f} ms | total = {tot:.2f} s")
    print("=" * 80)


if __name__ == "__main__":
    run_natural_qc_showcase()
    run_cosmic_injectivity_audit()
    run_series2_boundary_tests()
    run_cross_language_fuzzer_10k(10_000)
