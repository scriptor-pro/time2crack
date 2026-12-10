# État d'entraînement des modèles PCFG / Markov

*Relevé le 2026-12-09 sur `feat/rtx5090`, à partir des fichiers de `data/calibration/` (it, de, pl, pt et Markov tr mis à jour le même jour).*

| Langue | Date d'entraînement | Source | PCFG | Markov | État |
|---|---|---|---|---|---|
| **en** | 2026-12-09 | RockYou avec fréquences (14,3 M mots de passe distincts, 32,6 M occurrences) | ✅ 23 394 structures | ✅ sensible à la casse | **À jour** |
| **fr** | 2026-12-09 | Richelieu top 20 000, pondéré par RockYou | ⚠️ 281 structures | ✅ sensible à la casse | **À jour, corpus petit** : presque aucun symbole, donc `Soleil2024!` est hors distribution |
| **es** | 2026-12-09 | Liste espagnole SecLists + mots de passe RockYou contenant un mot espagnol | ✅ 1 999 structures | ✅ sensible à la casse | **À jour** (la liste SecLists contient aussi des noms d'utilisateur) |
| **nl** | 2026-12-09 | Liste néerlandaise SecLists (4,3 M), pondérée par RockYou | ✅ 16 411 structures | ✅ sensible à la casse | **À jour** |
| **de** | 2026-12-09 | Liste allemande SecLists (1,83 M), pondérée par RockYou | ✅ 9 862 structures | ✅ sensible à la casse | **À jour** (fréquences RockYou : distribution tirée vers les mots de passe internationaux) |
| **it** | 2026-12-09 | DailyQuiz.me (HashMob, 6,1 M, site majoritairement italien), moins les mots de passe espagnols ; fréquences reconstituées depuis l'ordre de popularité | ✅ 19 723 structures | ✅ sensible à la casse | **À jour** (population DailyQuiz : jeunes, surtout italiens, un peu d'anglais) |
| **pl** | 2026-12-09 | Liste polonaise SecLists (CERT Polska, 1 M), pondérée par RockYou | ✅ 2 355 structures | ✅ sensible à la casse | **À jour** (la liste contient aussi des formes de dictionnaire) |
| **tr** | PCFG : inconnue ; Markov : 2026-12-09 | PCFG : inconnue (463 000 mdp) ; Markov : RockYou filtré par les mots turcs de FrequencyWords (8 400 mdp) | ⚠️ 5 072 structures, non documenté (conservé : meilleur que le PCFG réentraîné, corpus 55× plus petit) | ✅ sensible à la casse | **Markov à jour, PCFG ancien** : RockYou compte peu d'utilisateurs turcs, corpus bruité (mots philippins ou anglais comme `kaykay`, `lonestar`) |
| **pt** | 2026-12-09 | RockYou filtré : mdp contenant un mot portugais de FrequencyWords (pt + pt_br), absent de 13 autres langues (23 700 mdp) | ✅ 593 structures | ✅ sensible à la casse | **À jour, corpus petit**, surtout brésilien, un peu de bruit (`evanescence`, `digimon`) |

**Légende**
- « Structure » : squelette PCFG, par exemple `L8D1` = 8 lettres puis 1 chiffre (`password1`).
- « Pondéré par RockYou » : chaque mot de passe reçoit son nombre d'occurrences dans RockYou, ou 1 s'il n'y figure pas.

## Pistes d'amélioration

- **tr, pt** : une vraie fuite turque ou brésilienne donnerait un corpus bien plus grand que RockYou filtré.

Procédure de réentraînement : voir [`README.md`](README.md).
