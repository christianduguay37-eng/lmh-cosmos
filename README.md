# 🌌⚜️ LMH-Cosmos v4.2 — Dictionnaire Cosmique Universel (Québécois ⟷ Mathématiques Universelles ⟷ Anglais)

> **Auteurs :** Christian Duguay & Alix (Atelier Kairos — Rimouski)  
> **Contrainte matérielle :** 100 % Python stdlib · Zéro LLM · Zéro dépendance externe · latence médiane `< 0,3 ms` par tour complet.

---

## 🎯 Objectif du Projet

**LMH-Cosmos** est un compilateur/décodeur bidirectionnel et un *Interlingua* formel conçu pour traduire le langage humain naturel (en commençant par le **québécois d'atelier**) vers un **langage mathématique universel compréhensible partout dans le cosmos**, même par une intelligence logomate extérieure ne connaissant **rien de la Terre, de la biologie humaine ni du français**.

Contrairement aux traducteurs neuronaux classiques qui devinent des mots statistiquement et écrasent les nuances modales, temporelles ou épistémiques, LMH-Cosmos repose sur une **architecture en 4 strates étanches** :

```text
  Parole Humaine (Québécois brut)
         │
         ▼
  [Strate 3a] Normaliseur Sécurisé (normaliseur_qc.py)
              Sortie typée + diffs + rejet AMBIGUOUS_INPUT (ces/c'est, sa/ça, cest/sait, plus/pu)
         │
         ▼
  [Strate 3b] Parseur Québécois Naturel Libre (parser_qc_naturel.py)
              + Compilateur / Décodeur Multi-Registres (lang_qc.py) + Pack Anglais (lang_en.py)
              • Québécois naturel brut -> AST certifié Ring-0 (sans balises <k@t>)
              • R1_JOUAL & R2_BANC_BOIS & EN : bijectifs sur LMH-discret (QC ⟷ Pivot ⟷ EN)
              • R3_CHIRURGICAL               : bijectif exact même en continu
              • R4_IMAGE                     : vulgarisation imagée (hors-bijection explicite)
              • Détecteur OUT_OF_CORE        : ironie, contrefactuels (avec/sans « si »), focus
         │
         ▼
  [Pivot]     AST Unifié LMH-Cosmos + Vérificateur Ring-0 T1–T25 (core.py, typecheck.py)
              • T1–T7   : Noyau logique, modalités, Mais synchrone, Prob, Tension
              • T8–T10  : Actes de langage (Assert, Quest, Imp, Performe)
              • T11–T13 : Treillis temporel (Changement, Until, Depuis)
              • T14–T17 : Kripke multi-agent (Know S5, Believe KD45)
              • T18–T21 : Gradation continue & Hedges (pas mal, un peu, ben ben, trop...)
              • T22–T25 : Matrice de couplage inter-modules (Know/Prob sur gradué via ThresholdProj)
         │
    ┌────┴────────────────────────────┐
    ▼                                 ▼
  [Transport] LMH-Wire (wire.py)    [Strates 0–2] Couche Cosmique (cosmos.py)
  Sérialisation JSON canonique      Expansion récursive en primitives universelles
  100 % bijective + SHA-256         (V viabilité, E énergie, C capacité, R ressource,
  (échange machine-à-machine)        U utilité, A_set, K_S5, B_KD45, P(·|·), do(·))
                                    Auditée à 0 mot terrestre opaque !
```

---

## 🌌 Exemples de Décomposition Cosmique (Strate 2)

Aucun concept humain ne reste une boîte noire : les **29 concepts fondamentaux** (`Peur`, `Fatigue`, `Faim`, `Colere`, `Douleur`, `Joie`, `Tristesse`, `Calme`, `Solitude`, `Espoir`, `Danger`, `Mensonge`, `Verite`, `Confiance`, `Respect`, `Amour`, `Conflit`, `Besoin`, `Dependance`, `Venir`, `Partir`, `Fermer`, `Ouvrir`, `Aider`, `Proteger`, `Donner`, `Apprendre`, `Creer`, `Cooperation`) se déplient en équations pures, et le registre est **ouvert** (`register_predicate`, `register_scale`, `register_cosmic_concept`).

| Concept Humain | AST LMH-Cosmos | Équation Cosmique (0 mot terrestre) |
| :--- | :--- | :--- |
| **« J'ai la chienne »** | `StatePred("Peur", (je,), FORTE)` | `B(je, P(ΔV(je, t0+Δt) < -0.85 \| k) ≥ 0.85) ∧ U(je, ΔDist(je, threat(k)) > 0) > 0` |
| **« Chus pas mal fatigué »** | `Hedge(PAS_MAL, GradedPred("Fatigue", ..., 0.72))` | `(E(je, t0) ≤ 0.18 ∧ dC(je, t0)/dt < 0)@k` |
| **« Pogné pour dépendre de lui »** | `Box(CONTRAINTE, Dependance(tu, je, loyer))` | `□_hard((∀π ∈ A_set(tu, t0) : ¬R(loyer, je→tu, t0) → V(tu, t0+Δt) < V_crit)@k ∧ ...)` |
| **« J'te promets de te protéger »** | `Utterance(PERFORM, Proteger(je, tu), PROMESSE)` | `Signal(je→tu, t0) ∧ (A_set(je, t'>t0) ⊆ {π : do(je, ΔP(ΔV(tu)<0\|k)<0)}) ∧ (¬(...) → ΔCred(tu,je) ≤ -1.0)` |
| **« φ, mais ψ »** vs **« φ, pis ψ »** | `Mais(φ, ψ)` vs `And(φ, ψ)` | `((φ:=...; ψ:=...) ⊢ φ ∧ ψ ∧ B_loc(P(ψ \| φ) < P(ψ)))` *(surprise bayésienne)* |

---

## 🧪 Preuve Empirique (Fuzzer Déterministe 10 000 AST)

Exécution vérifiée sur Python 3.12 (`tests/test_fuzzer_10k.py`, graine `20261213`, profondeur `1` à `5`) :

- **Validation Ring-0 (`T1–T25`) :** `10 000 / 10 000` (`100,0 %`)
- **Bijection `LMH-Wire` (`from_wire(to_wire(ast)) == ast`) :** `10 000 / 10 000` (`100,0 %`)
- **Bijection `R1_JOUAL` (LMH-discret) :** `10 000 / 10 000` (`100,0 %`)
- **Bijection `R2_BANC_BOIS` (LMH-discret) :** `10 000 / 10 000` (`100,0 %`)
- **Bijection `R3_CHIRURGICAL` (continu exact) :** `10 000 / 10 000` (`100,0 %`)
- **Pureté Cosmique (`0` label humain opaque) :** `10 000 / 10 000` (`100,0 %`)
- **Latence 1 tour complet (`Ring-0 + R1 + Wire + Cosmos`) :** `p50 = 0,173 ms` · `p99 = 1,226 ms` (`< 2,0 ms` certifié)
- **Suites négatives (`T1–T25`, `AMBIGUOUS_INPUT`, `OUT_OF_CORE`) :** `100 %` passées.

---

## 🚀 Lancer en Local

```powershell
# Démonstration interactive (6 cas cosmiques + frontière normaliseur)
python demo_cli.py

# Fuzzer de certification 10 000 AST (Ring-0 + Wire + R1/R2/R3 + Pureté Cosmique)
python tests\test_fuzzer_10k.py

# Preuve V4.2 : Québécois naturel libre + Traduction croisée 10 000 AST (QC ⟷ Pivot ⟷ EN)
python tests\test_v42_universal.py

# Batterie adversariale 5 séries (Normaliseur, T22-T25, Injectivité 29x29, OUT_OF_CORE)
python tests\test_adversarial_v4.py
```

---

## 🔒 Frontière d'Honnêteté (Acte de Rimouski)

L'ironie pragmatique (*« Belle job, champion »*), les contrefactuels irréels (*« Si j'avais su… »*), le focus informationnel contrastif et les qualia subjectifs purs sont volontairement marqués `OUT_OF_CORE` plutôt que déformés dans une règle logique voisine.
