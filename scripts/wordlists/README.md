# Wordlists (`data/wordlists/`)

Utilisées par l'attaque par dictionnaire (`core/rank/dictionary.js`) : présence du mot de passe,
découpage en mots composés (2 à 4 morceaux), mots de base de l'attaque hybride.

Le site télécharge `xx.txt.gz` ; `xx.txt` ne sert qu'en secours (navigateur sans
`DecompressionStream`), `xx.txt.br` est la version Brotli. Les trois fichiers ont le même contenu.

## Nettoyage du 2026-12-10

Base : le contenu des `.gz` (la liste réellement utilisée par le site). Avant cette date, les
`.txt` différaient des `.gz` pour fr, de, it, pl et tr (it.txt : 3,25 M formes dont beaucoup
inventées, `esploriamoeoee` ; it.txt.gz : 455 000 mots propres). `de.txt.br` était corrompu.

```sh
FW=../CrackDate-data/raw/frequencywords   # hermitdave/FrequencyWords, content/2018/xx/xx_50k.txt
zcat data/wordlists/xx.txt.gz > xx.orig.txt
node scripts/wordlists/clean-wordlist.mjs --input xx.orig.txt --lang xx --short-ok $FW/xx_50k.txt > xx.txt
#   (pt : --short-ok $FW/pt_50k.txt,$FW/pt_br_50k.txt)
gzip -9 -n -c xx.txt > xx.txt.gz && brotli -q 11 -f -o xx.txt.br xx.txt
```

Règles (détail dans `clean-wordlist.mjs`) :

| Défaut corrigé | Langues | Exemple |
|---|---|---|
| Chaînes de 3 lettres parasites (gardées seulement si attestées dans FrequencyWords) | toutes, surtout pl, en | `gjr`, `jmz` |
| Mots de passe mêlés aux mots (entrées avec chiffres) | tr (269 000), en | `klkyes35`, `503171` |
| Numéros diceware devant le mot | nl | `11121<TAB>aanbod` |
| Étiquettes grammaticales après le mot | pt | `trabalheira<TAB>[cat=nc,…]` |
| Accents en ancien encodage ispell | es | `` a`ngela `` → `ángela`, `a\o` → `año` |
| Expressions, abréviations, mojibake | en, fr, pt | `right away`, `a/c`, `anг©mone` |

Effet mesuré : suites de 10 minuscules aléatoires classées « mot du dictionnaire » (faux mots
composés) : en 2,8 % → 0,1 %, pl 2,6 % → 0 %, autres langues ≤ 0,1 %. Mots courants testés
(`soleil`, `kochanie`, `galatasaray`, `contraseña`…) tous conservés.

⚠️ Après toute modification, incrémenter `DB_VERSION` dans `core/idb-cache.js`, sinon les
visiteurs gardent l'ancienne liste en cache.
