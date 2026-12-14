# -*- coding: utf-8 -*-
"""
demo_cli.py — Démonstrateur LMH-Cosmos v4.0 (Québécois ⟷ AST ⟷ Équation Cosmique ⟷ Wire)
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from lmh_cosmos import (
    BOOTSTRAP_HEADER, Believe, Box, Changement, Const, EventPred, Force,
    GradedPred, Hedge, HedgeOp, Intensity, Know, Mais, Modal, Not, PerfKind,
    Prob, Registre, Sort, StatePred, Tension, ThresholdProj, Utterance,
    audit_cosmic_purity, compile_qc, decode_qc, expand_cosmos, from_wire,
    normalize_qc, to_wire, type_check, wire_hash,
)


def show_case(title: str, ast, t_c=None) -> None:
    print(f"\n{'─' * 78}")
    print(f"🌌 {title}")
    print(f"{'─' * 78}")
    tc = type_check(ast, t_c=t_c)
    print(f"  [Ring-0 T1-T25]  : {tc}")
    r1 = compile_qc(ast, Registre.R1_JOUAL, fidele=True, t_c=t_c)
    r3 = compile_qc(ast, Registre.R3_CHIRURGICAL, fidele=True, t_c=t_c)
    r4 = compile_qc(ast, Registre.R4_IMAGE, fidele=True, t_c=t_c)
    cos = expand_cosmos(ast)
    pur = audit_cosmic_purity(cos)
    w = to_wire(ast)
    print(f"  [Québécois R1]   : {r1.text}")
    print(f"  [Voix orale]     : {r1.voix_courte}")
    print(f"  [Chirurgical R3] : {r3.text}")
    print(f"  [Imagé R4 libre] : {r4.text}  (bijectif={r4.bijective})")
    print(f"  [Cosmos Str 0-2] : {cos}")
    print(f"  [Pureté cosmique]: {'✅ 0 mot terrestre' if pur.is_pure else f'❌ FUITE {pur.leaked_labels}'}")
    print(f"  [LMH-Wire #{wire_hash(ast)}] : {w}")
    assert from_wire(w) == ast
    assert decode_qc(r3.text, Registre.R3_CHIRURGICAL) == ast


def main() -> None:
    je, tu = Const("je", Sort.A), Const("tu", Sort.A)
    k, t0, t1 = Const("k_atelier", Sort.K), Const("t0", Sort.T), Const("t1", Sort.T)
    loyer = Const("loyer", Sort.F)

    print(BOOTSTRAP_HEADER)

    # 1. « J'ai la chienne, mais je reste calme » (Mais = surprise bayésienne)
    show_case(
        "1. Contraste synchrone (« J'ai la chienne, mais je suis calme »)",
        Mais(
            StatePred("Peur", (je,), Intensity.FORTE, k, t0),
            StatePred("Calme", (je,), Intensity.NEUTRE, k, t0),
        ),
    )

    # 2. « T'es pogné pour dépendre de lui pour ton loyer »
    show_case(
        "2. Contrainte de dépendance vitale",
        Box(Modal.CONTRAINTE, StatePred("Dependance", (tu, je, loyer), Intensity.NEUTRE, k, t0)),
    )

    # 3. « Je sais que je suis pas mal fatigué » (T22 + ThresholdProj)
    show_case(
        "3. Savoir S5 sur état gradué via ThresholdProj (Règle T22)",
        Know(je, ThresholdProj(Hedge(HedgeOp.PAS_MAL, GradedPred("Fatigue", (je,), "fatigue", 0.72, k, t0)), 0.70)),
    )

    # 4. « J'avais la chienne, mais là j'ai pu peur »
    show_case(
        "4. Changement diachronique (Module B)",
        Changement(
            StatePred("Peur", (je,), Intensity.FORTE, k, t0),
            Not(StatePred("Peur", (je,), Intensity.FORTE, k, t1)),
            t0, t1,
        ),
    )

    # 5. « J'te promets que je vais te protéger »
    show_case(
        "5. Acte performatif : Promesse (Module A)",
        Utterance(
            Force.PERFORM,
            EventPred("Proteger", (je, tu), k, (t1,)),
            je, tu, k, t0, PerfKind.PROMESSE,
        ),
        t_c=t0,
    )

    # 6. « Ça tiraille entre partir et aider »
    show_case(
        "6. Tension interne simultanée",
        Tension(
            EventPred("Partir", (je,), k, (t0,)),
            EventPred("Aider", (je, tu), k, (t0,)),
            t0,
        ),
    )

    # 7. Frontière Normaliseur : démonstration live
    print(f"\n{'─' * 78}")
    print("🛡️  7. Frontière d'Entrée Sécurisée (NormaliseurQuebecois)")
    print(f"{'─' * 78}")
    for sample in ("ces projets-là", "ces pas vrai pis sa tiraille", "j'ai plus peur", "Belle job, champion !"):
        nr = normalize_qc(sample)
        ooc = decode_qc(sample) if nr.status == "OK" and "champion" in sample else None
        print(f"  Entrée : {sample!r}")
        print(f"    -> Normaliseur : status={nr.status} | texte={nr.normalized_text!r} | amb={nr.ambiguity_score} | diffs={len(nr.diffs)}")
        if nr.ambiguous_tokens:
            print(f"    -> Collisions  : {nr.ambiguous_tokens[0].candidates} ({nr.ambiguous_tokens[0].reason})")
        if ooc is not None:
            print(f"    -> Décodeur    : OUT_OF_CORE [{ooc.category.value}] {ooc.reason}")


if __name__ == "__main__":
    main()
