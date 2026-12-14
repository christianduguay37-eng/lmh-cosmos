# -*- coding: utf-8 -*-
"""
tests/test_adversarial_v4.py — Batterie Adversariale 5 Séries sur LMH-Cosmos V4.0
Exécutée à froid (sans retouche préalable) pour exposer chaque fissure réelle.
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from lmh_cosmos import (
    And, Believe, Box, COSMIC_DICT, CatPred, Changement, Const, Depuis,
    EventPred, Force, GradedPred, Hedge, HedgeOp, Intensity, Know, Mais,
    Modal, Not, OK, OutOfCore, PREDICATES, PerfKind, Prob, Registre, Sort,
    StatePred, Tension, ThresholdProj, TypeErrorLMH, Until, Utterance,
    audit_cosmic_purity, compile_qc, decode_qc, detect_out_of_core,
    expand_cosmos, from_wire, normalize_qc, to_wire, type_check, wire_hash,
)


def section(title: str) -> None:
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


# ==============================================================================
# SÉRIE 1 : FRONTIÈRE D'ENTRÉE (normaliseur_qc.py)
# ==============================================================================
def test_serie_1() -> None:
    section("SÉRIE 1 : FRONTIÈRE D'ENTRÉE (normaliseur_qc.py) — Pièges phonétiques")
    cases = [
        ("jai pu peur mais jai plus denergie", "pu -> négation, plus -> AMBIGUOUS_INPUT"),
        ("tu vien tu ou tu vien pu", "Quest disjonction + négation pu"),
        ("sa dlair quil cest pas quil ment", "cest -> sait ou AMBIGUOUS_INPUT (JAMAIS c'est !)"),
        ("ces sur que ces projet la marchent", "1er ces -> c'est, 2e ces -> intact (ces projet la)"),
        ("jtavais promis mais jte promet pu", "constatif passé vs performatif nié"),
    ]
    for raw, expected in cases:
        res = normalize_qc(raw)
        print(f"\n  ENTRÉE   : {raw!r}")
        print(f"  ATTENDU  : {expected}")
        print(f"  STATUS   : {res.status} | amb={res.ambiguity_score} | reg={res.detected_register.name}")
        print(f"  SORTIE   : {res.normalized_text!r}")
        if res.diffs:
            print(f"  DIFFS    : {[(d.original, '->', d.replacement, d.rule) for d in res.diffs]}")
        if res.ambiguous_tokens:
            print(f"  AMBIGUS  : {[(a.token, a.candidates, a.reason) for a in res.ambiguous_tokens]}")


# ==============================================================================
# SÉRIE 2 : VERROUS INTER-MODULES RING-0 (typecheck.py, T22–T25)
# ==============================================================================
def test_serie_2() -> None:
    section("SÉRIE 2 : VERROUS INTER-MODULES RING-0 (typecheck.py, T22–T25)")
    je, tu = Const("je", Sort.A), Const("tu", Sort.A)
    k, t0, t1 = Const("k_atelier", Sort.K), Const("t0", Sort.T), Const("t1", Sort.T)

    peur_tu_g = GradedPred("Peur", (tu,), "peur", 0.50, k, t0)
    peur_tu_s = StatePred("Peur", (tu,), Intensity.NEUTRE, k, t0)
    h_peur_g  = Hedge(HedgeOp.PAS_MAL, peur_tu_g)
    h_peur_s  = Hedge(HedgeOp.PAS_MAL, peur_tu_s)

    # 1a & 1b : Know_S5 sur Hedge(pas_mal, Peur) (GradedPred vs StatePred)
    r1a = type_check(Know(je, h_peur_g))
    r1b = type_check(Know(je, h_peur_s))
    print(f"  [2.1a] Know_S5(je, Hedge(pas_mal, GradedPred(Peur))) : {r1a}")
    print(f"  [2.1b] Know_S5(je, Hedge(pas_mal, StatePred(Peur)))  : {r1b}")

    # 2 : ThresholdProj & Believe_KD45
    r2a = type_check(Know(je, ThresholdProj(h_peur_g, 0.6)))
    r2b = type_check(Believe(je, h_peur_g))
    print(f"  [2.2a] Know_S5(je, ThresholdProj(Hedge, 0.6))        : {r2a}")
    print(f"  [2.2b] Believe_KD45(je, Hedge(pas_mal, Peur))        : {r2b}")

    # 3 : Prob sur Utterance(Performe(Promesse))
    u_prom = Utterance(Force.PERFORM, EventPred("Proteger", (je, tu), k, (t1,)), je, tu, k, t0, PerfKind.PROMESSE)
    try:
        r3 = type_check(Prob(u_prom, k, 0.7))  # type: ignore[arg-type]
    except Exception as exc:
        r3 = f"EXCEPTION {type(exc).__name__}: {exc}"
    print(f"  [2.3 ] Prob(Utterance(Performe(Promesse)), k, 0.7)   : {r3}")

    # 4 : Know_S5(je, Until(Tension(...), Changement(...)))
    ten = Tension(
        StatePred("Peur", (je,), Intensity.NEUTRE, k, t0),
        StatePred("Calme", (je,), Intensity.NEUTRE, k, t0),
        t0,
    )
    chg = Changement(
        StatePred("Peur", (je,), Intensity.FORTE, k, t0),
        Not(StatePred("Peur", (je,), Intensity.FORTE, k, t1)),
        t0, t1,
    )
    r4 = type_check(Know(je, Until(ten, chg, t1)))
    print(f"  [2.4 ] Know_S5(je, Until(Tension, Changement))       : {r4}")

    # 5 : Believe_KD45(je, Know_S5(tu, Mensonge))
    r5 = type_check(Believe(je, Know(tu, StatePred("Mensonge", (je,), Intensity.NEUTRE, k, t0))))
    print(f"  [2.5 ] Believe_KD45(je, Know_S5(tu, Mensonge))       : {r5}")


# ==============================================================================
# SÉRIE 3 : AUDIT D'INJECTIVITÉ COSMIQUE (cosmos.py)
# ==============================================================================
def _alpha_normalize(expr: str) -> str:
    """Remplace les constantes d'arguments/contexte/temps par des variables canoniques x0, x1..."""
    s = expr
    for src, dst in (("a0", "x0"), ("a1", "x1"), ("r0", "f0"), ("e0", "o0"), ("k0", "K"), ("t0", "T")):
        s = re.sub(rf"\b{src}\b", dst, s)
    return re.sub(r"\s+", " ", s).strip()


def test_serie_3() -> None:
    section("SÉRIE 3 : AUDIT D'INJECTIVITÉ DE LA COUCHE COSMIQUE (cosmos.py)")
    a0, a1 = Const("a0", Sort.A), Const("a1", Sort.A)
    r0, e0 = Const("r0", Sort.F), Const("e0", Sort.E)
    k0, t0, t1 = Const("k0", Sort.K), Const("t0", Sort.T), Const("t1", Sort.T)

    # 3A : 4 paires proches
    print("\n  --- 3A. Comparaison des 4 paires proches (sans noms humains) ---")
    paires = [
        ("Peur", expand_cosmos(StatePred("Peur", (a0,), Intensity.FORTE, k0, t0)),
         "Box(CONTRAINTE, Venir)", expand_cosmos(Box(Modal.CONTRAINTE, EventPred("Venir", (a0,), k0, (t0,))))),
        ("Respect", expand_cosmos(StatePred("Respect", (a0, a1), Intensity.NEUTRE, k0, t0)),
         "Cooperation", expand_cosmos(EventPred("Cooperation", (a0, a1), k0, (t0,)))),
        ("Performe(Promesse)", expand_cosmos(Utterance(Force.PERFORM, EventPred("Venir", (a0,), k0, (t1,)), a0, a1, k0, t0, PerfKind.PROMESSE)),
         "Box(OBLIGATION, Venir)", expand_cosmos(Box(Modal.OBLIGATION, EventPred("Venir", (a0,), k0, (t1,))))),
        ("Fatigue", expand_cosmos(StatePred("Fatigue", (a0,), Intensity.FORTE, k0, t0)),
         "Dependance", expand_cosmos(StatePred("Dependance", (a0, a1, r0), Intensity.NEUTRE, k0, t0))),
    ]
    for n1, e1, n2, e2 in paires:
        toks1 = set(re.findall(r"[A-Za-z_Δ∂□◇∀∃¬∧∨→]+", e1))
        toks2 = set(re.findall(r"[A-Za-z_Δ∂□◇∀∃¬∧∨→]+", e2))
        jaccard = len(toks1 & toks2) / max(1, len(toks1 | toks2))
        print(f"\n  Paire : {n1}  vs  {n2}  (similarité lexicale Jaccard={jaccard:.2f}, égal={e1==e2})")
        print(f"    [{n1}] : {e1}")
        print(f"    [{n2}] : {e2}")

    # 3B : Test d'unicité globale 29 x 29
    print("\n  --- 3B. Test d'unicité globale (29 x 29) + Pureté ---")
    hashes: dict[str, list[str]] = {}
    leaks: list[tuple[str, tuple[str, ...]]] = []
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
        if spec.kind == "state":
            node = StatePred(pname, tuple(args), Intensity.NEUTRE, k0, t0)
        else:
            node = EventPred(pname, tuple(args), k0, (t0,))
        expr = expand_cosmos(node)
        pur = audit_cosmic_purity(expr)
        if not pur.is_pure:
            leaks.append((pname, pur.leaked_labels))
        canon = _alpha_normalize(expr)
        h = hashlib.sha256(canon.encode("utf-8")).hexdigest()[:12]
        hashes.setdefault(h, []).append(pname)

    print(f"  Concepts testés    : {len(PREDICATES)}")
    print(f"  Hashes uniques     : {len(hashes)} / {len(PREDICATES)}")
    collisions = [v for v in hashes.values() if len(v) > 1]
    print(f"  Collisions 29x29   : {collisions if collisions else 'AUCUNE (0)'}")
    print(f"  Fuites de labels   : {leaks if leaks else 'AUCUNE (0)'}")


# ==============================================================================
# SÉRIE 4 : FRONTIÈRE OUT_OF_CORE (Faux positifs & Faux négatifs)
# ==============================================================================
def test_serie_4() -> None:
    section("SÉRIE 4 : FRONTIÈRE OUT_OF_CORE (Faux positifs & Faux négatifs)")
    cases = [
        ("J'aurais dû partir avant, là chu pogné.", "OUT_OF_CORE (COUNTERFACTUAL)"),
        ("Sans lui, on serait déjà rendu.", "OUT_OF_CORE (COUNTERFACTUAL sans 'si')"),
        ("Ben oui, t'es vraiment pas mal brillant d'avoir tout effacé.", "OUT_OF_CORE (IRONY avec Hedge)"),
        ("Si t'es pogné pour partir, je pense que tu vas avoir la chienne.", "DOIT PASSER (conditionnelle indicative, PAS OUT_OF_CORE)"),
    ]
    for phrase, expected in cases:
        ooc = detect_out_of_core(phrase)
        nr = normalize_qc(phrase)
        got = f"OUT_OF_CORE({ooc.category.value})" if ooc else "PASS (non rejeté par detect_out_of_core)"
        print(f"\n  PHRASE   : {phrase!r}")
        print(f"  ATTENDU  : {expected}")
        print(f"  OBTENU   : {got}  | norm.status={nr.status}")


# ==============================================================================
# SÉRIE 5 : STRESS-TEST DE BIJECTION BOUT-EN-BOUT (4 PHRASES RÉALISTES)
# ==============================================================================
def test_serie_5() -> None:
    section("SÉRIE 5 : STRESS-TEST BOUT-EN-BOUT (4 phrases naturelles + 4 AST équivalents)")
    phrases = [
        "Je pense que tu crois que j'ai un peu la chienne, mais dans ce contexte-là y'a huit chances sur dix que je sois calme.",
        "T'es pogné pour rester jusqu'à temps que je te dise que j'ai pu peur.",
        "Tu penses-tu vraiment que je crois que t'es à moitié fatigué depuis que ça tiraille entre les deux ?",
        "J'te promets que faut que ça change, pis j'avais peur mais là j'ai pu peur.",
    ]

    print("\n  --- 5A. Passage DIRECT des 4 phrases naturelles brutes dans decode_qc() ---")
    for idx, p in enumerate(phrases, 1):
        nr = normalize_qc(p)
        ooc = detect_out_of_core(p)
        try:
            dec = decode_qc(nr.normalized_text, Registre.R1_JOUAL)
            dec_str = f"OK -> {dec}"
        except Exception as exc:
            dec_str = f"ECHEC PARSEUR ({type(exc).__name__}): {exc}"
        print(f"  [5A.{idx}] norm={nr.status} (amb={nr.ambiguity_score}) | ooc={ooc} | decode_qc={dec_str}")

    print("\n  --- 5B. Passage des 4 AST prof. 4–5 correspondants (AST → Wire → Cosmos → QC → AST → Wire) ---")
    je, tu = Const("je", Sort.A), Const("tu", Sort.A)
    k, t0, t1 = Const("k_atelier", Sort.K), Const("t0", Sort.T), Const("t1", Sort.T)

    # AST 1 : Mais(Believe(je, Believe(tu, StatePred(Peur, je, FAIBLE))), Prob(StatePred(Calme, je), k, 0.8))
    ast1 = Mais(
        Believe(je, Believe(tu, StatePred("Peur", (je,), Intensity.FAIBLE, k, t0))),
        Prob(StatePred("Calme", (je,), Intensity.NEUTRE, k, t0), k, 0.8),
    )
    # AST 2 : Until(Box(CONTRAINTE, Not(Partir(tu))), Know(tu, Not(Peur(je)))) -- test si Ring-0 accepte ou rejette !
    ast2 = Until(
        Box(Modal.CONTRAINTE, Not(EventPred("Partir", (tu,), k, (t0,)))),
        Know(tu, Not(StatePred("Peur", (je,), Intensity.NEUTRE, k, t1))),
        t1,
    )
    # AST 3 : Quest(je->tu, Believe(tu, Believe(je, Depuis(Hedge(A_MOITIE, Fatigue(tu)), Tension(...))))) -- test Ring-0 !
    ast3 = Utterance(
        Force.QUEST,
        Believe(tu, Believe(je, Depuis(
            Hedge(HedgeOp.A_MOITIE, GradedPred("Fatigue", (tu,), "fatigue", 0.50, k, t1)),
            Tension(StatePred("Peur", (tu,), Intensity.NEUTRE, k, t0), StatePred("Calme", (tu,), Intensity.NEUTRE, k, t0), t0),
            t0,
        ))),
        je, tu, k, t1,
    )
    # AST 4 : And(Utterance? non, Performe à la racine) : Performe(Promesse, And(Box(OBLIGATION, ...), Changement(Peur, not Peur)))
    ast4 = Utterance(
        Force.PERFORM,
        And(
            Box(Modal.OBLIGATION, EventPred("Creer", (je, Const("pont", Sort.E)), k, (t1,))),
            Changement(
                StatePred("Peur", (je,), Intensity.FORTE, k, t0),
                Not(StatePred("Peur", (je,), Intensity.FORTE, k, t1)),
                t0, t1,
            ),
        ),
        je, tu, k, t0, PerfKind.PROMESSE,
    )

    for idx, (ast, tc_t) in enumerate([(ast1, t0), (ast2, t0), (ast3, t1), (ast4, t0)], 1):
        tc = type_check(ast, t_c=tc_t)
        print(f"\n  [5B.{idx}] type_check = {tc}")
        if tc == OK:
            h_in = wire_hash(ast)
            w = to_wire(ast)
            cos = expand_cosmos(ast)
            pur = audit_cosmic_purity(cos)
            r1 = compile_qc(ast, Registre.R1_JOUAL, fidele=True, t_c=tc_t)
            r3 = compile_qc(ast, Registre.R3_CHIRURGICAL, fidele=True, t_c=tc_t)
            back_r1 = decode_qc(r1.text, Registre.R1_JOUAL)
            back_r3 = decode_qc(r3.text, Registre.R3_CHIRURGICAL)
            h_out_r1 = wire_hash(back_r1)  # type: ignore[arg-type]
            h_out_r3 = wire_hash(back_r3)  # type: ignore[arg-type]
            print(f"    R1       : {r1.text}")
            print(f"    Cosmos   : {cos[:140]}{'...' if len(cos) > 140 else ''}")
            print(f"    Pureté   : {pur.is_pure} | hash_in={h_in} | hash_R1={h_out_r1} ({h_in==h_out_r1}) | hash_R3={h_out_r3} ({h_in==h_out_r3})")


if __name__ == "__main__":
    test_serie_1()
    test_serie_2()
    test_serie_3()
    test_serie_4()
    test_serie_5()
