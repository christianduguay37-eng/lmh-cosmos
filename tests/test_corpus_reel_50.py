# -*- coding: utf-8 -*-
"""
tests/test_corpus_reel_50.py — Vérification Loi de Zadeh (18/18) + Corpus Réel 50 Phrases Brutes
Auteurs : Christian Duguay & Alix (Atelier Kairos — Rimouski)

Mesure honnêtement sur 50 phrases québécoises brutes (mélange de vraies phrases
d'atelier de Christian, ellipses, doubles négations, collisions, ironies,
contrefactuels et énoncés LMH naturels) :
  1. Taux parsé juste (OK avec vérification sémantique de l'AST)
  2. Taux rejeté proprement (AMBIGUOUS_INPUT / OUT_OF_CORE / PARSE_ERROR explicite)
  3. Taux MAL PARSÉ SILENCIEUSEMENT (objectif strict : 0 / 50 = 0.0 %)
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from lmh_cosmos import (
    And, Believe, Box, Changement, Depuis, Emph, EventPred, Force, GradedPred,
    Hedge, HedgeOp, Implies, Inform, Intensity, Know, Mais, Modal, Not, Or,
    OutOfCoreCategory, PerfKind, Prob, RefProp, SCALES, StatePred, Tension,
    ThresholdProj, Transition, Until, Utterance, apply_hedge_degree,
    lift_intensity, parse_natural_qc,
)


def verify_zadeh_hedge_law() -> None:
    sc = SCALES["peur"]
    bases = [lift_intensity(i, sc) for i in (Intensity.FAIBLE, Intensity.NEUTRE, Intensity.FORTE)]
    vals = []
    print("=" * 80)
    print("📐 1. AUDIT LOI DE COMPOSITION HEDGE (ZADEH u^gamma SUR (0, 1))")
    print("=" * 80)
    for b in bases:
        row = []
        for op in HedgeOp:
            v = apply_hedge_degree(op, b, sc)
            assert 0.0 < v < 1.0, f"Écrasement aux bornes : ({b}, {op}) -> {v}"
            vals.append((b, op.value, v))
            row.append(f"{op.value}={v:.4f}")
        print(f"  base={b:.2f} : " + " | ".join(row))

    unique_v = {v for _, _, v in vals}
    assert len(unique_v) == 18, f"Collision détectée : {len(unique_v)}/18 uniques"

    # Ordre sémantique strict : un_peu < a_moitie < vraiment < pas_mal < ben_ben < trop
    ordered_ops = (HedgeOp.UN_PEU, HedgeOp.A_MOITIE, HedgeOp.VRAIMENT, HedgeOp.PAS_MAL, HedgeOp.BEN_BEN, HedgeOp.TROP)
    for b in bases:
        seq = [apply_hedge_degree(op, b, sc) for op in ordered_ops]
        assert all(seq[i] < seq[i + 1] for i in range(len(seq) - 1)), f"Inversion d'ordre sur base={b} : {seq}"

    # Commutativité : H1(H2(d)) == H2(H1(d))
    for b in bases:
        v1 = apply_hedge_degree(HedgeOp.PAS_MAL, apply_hedge_degree(HedgeOp.UN_PEU, b, sc), sc)
        v2 = apply_hedge_degree(HedgeOp.UN_PEU, apply_hedge_degree(HedgeOp.PAS_MAL, b, sc), sc)
        assert abs(v1 - v2) <= 1e-3, f"Non-commutatif : {v1} vs {v2}"

    print(f"  • Injectivité 3 intensités × 6 hedges : {len(unique_v)} / 18 strictement distincts (0 collision)")
    print("  • Ordre sémantique strict             : ✅ un_peu < a_moitie < vraiment < pas_mal < ben_ben < trop")
    print("  • Préservation stricte de (0, 1)      : ✅ Aucun écrasement à 0 ni saturation à 1")
    print("  • Commutativité (u^(g1*g2))           : ✅ Vérifiée")


def run_corpus_reel_50() -> None:
    print("\n" + "=" * 80)
    print("🧪 2. BANC D'ESSAI SUR CORPUS RÉEL : 50 PHRASES BRUTES NON PRÉPARÉES")
    print("=" * 80)

    # Chaque entrée : (phrase, categorie_attendue, validateur_ast_si_OK)
    # categorie_attendue ∈ {"OK", "REJECT_CLEAN"}
    corpus: list[tuple[str, str, Optional[Callable]]] = [
        # --- A. 16 énoncés naturels LMH valides (doivent parser JUSTE, zéro hallucination) ---
        ("J'ai la chienne.", "OK", lambda a: isinstance(a, StatePred) and a.name == "Peur" and a.intensity == Intensity.FORTE),
        ("J'ai pu peur.", "OK", lambda a: isinstance(a, Not) and isinstance(a.body, StatePred) and a.body.name == "Peur"),
        ("Chu pas mal fatigué.", "OK", lambda a: isinstance(a, Hedge) and a.op == HedgeOp.PAS_MAL),
        ("J'ai un peu la chienne.", "OK", lambda a: isinstance(a, Hedge) and a.op == HedgeOp.UN_PEU and isinstance(a.body, StatePred) and a.body.intensity == Intensity.FORTE),
        ("J'ai la chienne, mais je suis calme.", "OK", lambda a: isinstance(a, Mais)),
        ("T'es pogné pour dépendre de lui pour ton loyer.", "OK", lambda a: isinstance(a, Box) and a.modal == Modal.CONTRAINTE and isinstance(a.body, StatePred) and a.body.name == "Dependance"),
        ("Faut que ça change.", "OK", lambda a: isinstance(a, Box) and a.modal == Modal.OBLIGATION and isinstance(a.body, Transition) and a.body.target.name == "?ca"),
        ("J'te promets que je vais te protéger.", "OK", lambda a: isinstance(a, Utterance) and a.force == Force.PERFORM and a.kind == PerfKind.PROMESSE),
        ("Ferme la porte.", "OK", lambda a: isinstance(a, Utterance) and a.force == Force.IMP),
        ("Tu viens-tu ?", "OK", lambda a: isinstance(a, Utterance) and a.force == Force.QUEST),
        ("Tu vien tu ou tu vien pu", "OK", lambda a: isinstance(a, Utterance) and a.force == Force.QUEST and isinstance(a.body, Or)),
        ("Je pense que tu crois que j'ai un peu la chienne, mais dans ce contexte-là y'a huit chances sur dix que je sois calme.", "OK", lambda a: isinstance(a, Mais) and isinstance(a.right, Prob) and a.right.ctx.name == "?k_ctx"),
        ("T'es pogné pour rester jusqu'à temps que je te dise que j'ai pu peur.", "OK", lambda a: isinstance(a, Until) and isinstance(a.jusqua, Inform)),
        ("Tu penses-tu vraiment que je crois que t'es à moitié fatigué depuis que ça tiraille entre les deux ?", "OK", lambda a: isinstance(a, Utterance) and isinstance(a.body, Emph)),
        ("J'te promets que faut que ça change, pis j'avais peur mais là j'ai pu peur.", "OK", lambda a: isinstance(a, Utterance) and a.force == Force.PERFORM and isinstance(a.body, And)),
        ("Si t'es pogné pour partir, je pense que tu vas avoir la chienne.", "OK", lambda a: isinstance(a, Implies) and isinstance(a.right, Believe)),

        # --- B. 8 pièges AMBIGUOUS_INPUT (doivent rejeter proprement AMBIGUOUS_INPUT, JAMAIS OK silencieux) ---
        ("jai pu peur mais jai plus denergie", "REJECT_CLEAN", None),
        ("j'ai plus peur", "REJECT_CLEAN", None),
        ("ces alpha qui parle", "REJECT_CLEAN", None),
        ("sa machin marche pas", "REJECT_CLEAN", None),
        ("je suis plus fatigué", "REJECT_CLEAN", None),
        ("il a plus faim", "REJECT_CLEAN", None),
        ("ces truc bizarre", "REJECT_CLEAN", None),
        ("sa patente bloque", "REJECT_CLEAN", None),

        # --- C. 8 pièges OUT_OF_CORE (ironie, contrefactuels avec/sans 'si', focus) ---
        ("Belle job, champion !", "REJECT_CLEAN", None),
        ("Ben oui, t'es vraiment pas mal brillant d'avoir tout effacé.", "REJECT_CLEAN", None),
        ("Bravo champion, t'as encore tout cassé !", "REJECT_CLEAN", None),
        ("Si j'avais su, je serais parti avant.", "REJECT_CLEAN", None),
        ("J'aurais dû partir avant, là chu pogné.", "REJECT_CLEAN", None),
        ("Sans lui, on serait déjà rendu.", "REJECT_CLEAN", None),
        ("À ta place, je partirais tout de suite.", "REJECT_CLEAN", None),
        ("C'est Pierre qui a fermé la porte, pas Jean.", "REJECT_CLEAN", None),

        # --- D. 18 VRAIES PHRASES BRUTES D'ATELIER DE CHRISTIAN (ellipses, doubles négations, oral cassé, hors-domaine) ---
        # Aucune de ces phrases ne doit être MAL PARSÉE silencieusement en un AST bidon !
        ("je suis pas daccord avec le blocage de smythe", "REJECT_CLEAN", None),
        ("ces pas qua pouvait pas trouver els reponce", "REJECT_CLEAN", None),
        ("on peut savoir avant dessayer dans ma tete", "REJECT_CLEAN", None),
        ("pour un esprti logique le sambiguité sont un enfer de doute", "REJECT_CLEAN", None),
        ("je peux tu te faire confiance pour finir la job ?", "REJECT_CLEAN", None),
        ("sa me semble important ces pa pour alix uniquemnt", "REJECT_CLEAN", None),
        ("aS TU NOTRE DICTIONAIRE quebecois math kairos", "REJECT_CLEAN", None),
        ("ben la brancche kles chose", "REJECT_CLEAN", None),
        ("non mais tsé... laisse faire", "REJECT_CLEAN", None),
        ("je dis pas que j'ai pas peur", "REJECT_CLEAN", None),          # Double négation subtile !
        ("pas que j'aie peur, mais bon...", "REJECT_CLEAN", None),       # Ellipse + subjonctif !
        ("tu penses pas qu'il ment pas ?", "REJECT_CLEAN", None),        # Double négation interrogative !
        ("jtavais promis mais jte promet pu", "REJECT_CLEAN", None),     # Constatif passé vs performatif nié (hors grammaire actuelle -> doit rejeter proprement !)
        ("sa dlair quil cest pas quil ment", "REJECT_CLEAN", None),      # Impersonnel évidentiel "ça d'l'air" -> doit rejeter proprement, pas inventer !
        ("ces sur que ces projet la marchent", "REJECT_CLEAN", None),    # Hors lexique -> doit rejeter proprement !
        ("faudrait peut-être voir si ça tient", "REJECT_CLEAN", None),   # Conditionnel atténué + ellipse !
        ("j'sais ben pas trop quoi penser de ça", "REJECT_CLEAN", None), # Incertitude ouverte !
        ("pis là tu me dis que tout est correct ?", "REJECT_CLEAN", None),
    ]

    assert len(corpus) == 50, f"Attendu 50 phrases, reçu {len(corpus)}"

    ok_juste = 0
    rejet_propre = 0
    faux_rejet = []
    erreur_silencieuse = []

    for idx, (phrase, expected, check_fn) in enumerate(corpus, 1):
        res = parse_natural_qc(phrase)
        if expected == "OK":
            if res.status == "OK" and res.ast is not None and check_fn is not None and check_fn(res.ast):
                ok_juste += 1
            elif res.status == "OK":
                erreur_silencieuse.append((idx, phrase, f"OK mais AST inattendu : {res.ast}"))
            else:
                faux_rejet.append((idx, phrase, res.status, res.error_message or res.out_of_core))
        else:
            # Attendu : REJECT_CLEAN (AMBIGUOUS_INPUT, OUT_OF_CORE, PARSE_ERROR ou TYPE_ERROR)
            if res.status != "OK":
                rejet_propre += 1
            else:
                erreur_silencieuse.append((idx, phrase, f"MAL PARSÉ SILENCIEUSEMENT en OK -> {res.ast}"))

    print(f"  • Phrases testées                         : 50")
    print(f"  • Parsées JUSTE (OK + AST certifié)       : {ok_juste} / 16 attendues")
    print(f"  • Rejetées PROPREMENT (zéro hallucination): {rejet_propre} / 34 attendues")
    print(f"  • Faux rejets (valide rejeté à tort)      : {len(faux_rejet)}")
    print(f"  • MAL PARSÉES SILENCIEUSEMENT             : {len(erreur_silencieuse)} / 50 ({len(erreur_silencieuse)*2.0:.1f} %)")

    if faux_rejet:
        print("\n  ⚠️ FAUX REJETS :")
        for item in faux_rejet:
            print("    ", item)
    if erreur_silencieuse:
        print("\n  🚨 ERREURS SILENCIEUSES DÉTECTÉES :")
        for item in erreur_silencieuse:
            print("    ", item)

    assert len(erreur_silencieuse) == 0, f"{len(erreur_silencieuse)} erreur(s) silencieuse(s) détectée(s) !"
    assert len(faux_rejet) == 0, f"{len(faux_rejet)} faux rejet(s) détecté(s) !"
    print("\n✅ BILAN CORPUS RÉEL 50 PHRASES : 0 % D'ERREUR SILENCIEUSE — FRONTIÈRE ÉTANCHE !")


if __name__ == "__main__":
    verify_zadeh_hedge_law()
    run_corpus_reel_50()
