# État d'entraînement des modèles PCFG / Markov

*Relevé le 2026-12-09 sur `feat/rtx5090`, à partir des fichiers de `data/calibration/` (it mis à jour le même jour).*

| Langue | Date d'entraînement | Source | PCFG | Markov | État |
|---|---|---|---|---|---|
| **en** | 2026-12-09 | RockYou avec fréquences (14,3 M mots de passe distincts, 32,6 M occurrences) | ✅ 23 394 structures | ✅ sensible à la casse | **À jour** |
| **fr** | 2026-12-09 | Richelieu top 20 000, pondéré par RockYou | ⚠️ 281 structures | ✅ sensible à la casse | **À jour, corpus petit** : presque aucun symbole, donc `Soleil2024!` est hors distribution |
| **es** | 2026-12-09 | Liste espagnole SecLists + mots de passe RockYou contenant un mot espagnol | ✅ 1 999 structures | ✅ sensible à la casse | **À jour** (la liste SecLists contient aussi des noms d'utilisateur) |
| **nl** | 2026-12-09 | Liste néerlandaise SecLists (4,3 M), pondérée par RockYou | ✅ 16 411 structures | ✅ sensible à la casse | **À jour** |
| **de** | 2026-05-03 | Wordlist allemande (des mots, pas des mots de passe) | ❌ 428 structures, `L8D1` absente | ⚠️ minuscules | **À refaire** : les structures les plus fréquentes (L13, L12) sont celles de mots composés, pas de mots de passe |
| **it** | 2026-12-09 | DailyQuiz.me (HashMob, 6,1 M, site majoritairement italien), moins les mots de passe espagnols ; fréquences reconstituées depuis l'ordre de popularité | ✅ 19 723 structures | ✅ sensible à la casse | **À jour** (population DailyQuiz : jeunes, surtout italiens, un peu d'anglais) |
| **pl** | inconnue | inconnue | ❌ `L8D1` absente, la plus fréquente est L11 | ⚠️ minuscules | **À refaire** : même problème que de |
| **tr** | inconnue | inconnue | ⚠️ 5 072 structures, la plus fréquente est D7 (chiffres) | ⚠️ minuscules | **Plausible mais petit** (463 000 mots de passe) et non documenté |
| **pt** | inconnue | inconnue | ❌ format non reconnu, PCFG désactivé | ❌ format non reconnu | **Inutilisable** |

**Légende**
- « Structure » : squelette PCFG, par exemple `L8D1` = 8 lettres puis 1 chiffre (`password1`).
- « Minuscules » : le modèle a été entraîné sans majuscules, alors que le moteur (`rankMarkov()`) tient compte de la casse. Les mots de passe qui contiennent des majuscules sont donc mal évalués dans ces langues.
- « Pondéré par RockYou » : chaque mot de passe reçoit son nombre d'occurrences dans RockYou, ou 1 s'il n'y figure pas.

## Sources possibles pour les langues restantes

- **de** : la liste allemande de SecLists (`German_common-password-list`, 1 M), déjà présente en local dans `CrackDate/v2/data/corpus-de/`.
- **pl** : `Polish-common-password-list.txt` de SecLists (CERT Polska).
- **pt, tr** : SecLists n'a que des listes de 150 mots de passe. La méthode qui marche le mieux est celle utilisée pour es : les mots de passe RockYou qui contiennent un mot de la langue, avec le filtre strict (mot absent des wordlists en/fr/nl/de).

Procédure de réentraînement : voir [`README.md`](README.md).
