# Entraînement des modèles PCFG / Markov

Produit `data/calibration/pcfg-data<-xx>.json` et `markov-ngrams<-xx>.json`
(lus par `core/rank/pcfg.js` et `core/rank/markov.js`).

Les corpus ne sont pas versionnés : ils vivent dans `../CrackDate-data/`.

## Sources par langue (entraînement du 2026-12-09)

| Langue | Corpus | Pondération |
|---|---|---|
| en | RockYou withcount (SecLists `Leaked-Databases`) — 14,3 M distincts | comptes réels |
| fr | Richelieu top 20 000 (SecLists `Language-Specific`, CC-BY-4.0, tarraschk/richelieu) | compte RockYou, 1 si absent |
| es | SecLists `Spanish_common-usernames-and-passwords` + RockYou filtré (mot ≥ 5 lettres de `es.txt` absent de en/fr/nl/de) | compte RockYou, 1 si absent |
| nl | SecLists `Dutch_common-pasword-list` (4,3 M) | compte RockYou, 1 si absent |
| de | SecLists `German_common-password-list` (1,83 M ; seule la tête est classée, la suite est mélangée) | compte RockYou, 1 si absent |
| pl | SecLists `Polish-common-password-list` (CERT Polska, 1 M ; concaténation de blocs triés, contient des formes de dictionnaire) | compte RockYou, 1 si absent |
| it | DailyQuiz.me (HashMob `resources/wordlists`, 6,1 M, site majoritairement italien), moins les mdp contenant un mot propre à `es.txt` | comptes reconstitués depuis l'ordre de popularité (`rank-to-counts.mjs`) |

| pt | RockYou filtré : mdp contenant un mot ≥ 5 lettres de FrequencyWords `pt` + `pt_br` (2018, 50k) absent des listes FrequencyWords en/fr/es/it/de/nl/pl/tr/id/ms/ro/sv/hu | comptes RockYou |
| tr | Markov seul, même méthode avec FrequencyWords `tr` (le PCFG d'origine, plus riche, est conservé) | comptes RockYou |

## Reproduire

```sh
D=../CrackDate-data; export LC_ALL=C
# 1. RockYou → "mdp\tcompte" trié
awk '{ if (match($0, /^ *[0-9]+ /)) { c = substr($0, 1, RLENGTH-1) + 0; pw = substr($0, RLENGTH+1);
       if (pw != "" && index(pw, "\t") == 0) print pw "\t" c } }' $D/raw/rockyou/rockyou-withcount.txt \
  | sort -t$'\t' -k1,1 > $D/work/rockyou.sorted.tsv
# 2. Liste de langue → jointure avec les comptes RockYou
tr -d '\r' < LISTE.txt | awk 'length($0) > 0 && $0 !~ /^[ \t]+$/ && index($0, "\t") == 0' | sort -u > list.tmp
join -t$'\t' -a1 -e 1 -o 0,2.2 list.tmp $D/work/rockyou.sorted.tsv > corpus.tsv
# 3. (es) mots de passe RockYou contenant un mot espagnol (absent des autres wordlists)
node scripts/models/lang-filter.mjs --input rockyou.sorted.tsv --words data/wordlists/es.txt \
  --exclude data/wordlists/en.txt,data/wordlists/fr.txt,data/wordlists/nl.txt,data/wordlists/de.txt
#    (tr, pt) même filtre avec les listes FrequencyWords (hermitdave/FrequencyWords, content/2018/xx/xx_50k.txt,
#    colonne 1) : --words fw/pt.txt --exclude fw/en.txt,fw/fr.txt,…  (wordlists du dépôt trop contaminées)
#    (it) DailyQuiz : comptes depuis l'ordre de popularité, puis retrait des mdp espagnols
node scripts/models/rank-to-counts.mjs --input DailyQuiz.txt > dailyquiz.tsv
# 4. Entraînement
node --max-old-space-size=1800 scripts/models/train-models.mjs --corpus corpus.tsv --lang xx \
  --out data/calibration --source "…" --pcfg-min 3 --trigram-min 20
```

Paramètres utilisés : en/nl `--pcfg-min 3 --trigram-min 20` ; it `3 / 10` ; de/pl `3 / 5` ; es, pt, tr `2 / 2` ; fr `1 / 1` (petit corpus).

⚠️ Les wordlists `data/wordlists/*.txt` sont contaminées (mots de passe de toutes origines) : comme filtre de langue, seuls es et it donnent un résultat propre.

Le modèle Markov est sensible à la casse (comme `rankMarkov()`), contrairement à
l'ancien modèle anglais, entraîné en minuscules.
