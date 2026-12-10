#!/usr/bin/env node
// Nettoie une wordlist de data/wordlists/ (attaque par dictionnaire, découpage des mots composés).
//
// Règles :
//   1. Lignes à tabulation : on garde le premier champ qui contient une lettre
//      (nl : "11121<TAB>aanbod" issu d'une liste diceware ; pt : "mot<TAB>[cat=nc,…]").
//   2. Minuscules, Unicode NFC.
//   3. es : décodage de l'ancien encodage ispell (a` → á, u{ → ü, \ → ñ).
//   4. Rejet de toute entrée contenant autre chose que des lettres, « - » ou « ' »
//      (chiffres, espaces, « / », mojibake « г© »…), ou commençant/finissant par « - » ou « ' ».
//   5. Moins de 3 caractères : rejet (le site les ignore de toute façon).
//   6. Exactement 3 caractères : gardé seulement s'il figure dans --short-ok
//      (liste FrequencyWords de la langue). Les chaînes de 3 lettres parasites
//      (« gjr », « jmz ») faisaient passer des suites aléatoires pour des mots composés.
//   7. Dédoublonnage, tri.
//
// Usage :
//   node scripts/wordlists/clean-wordlist.mjs --input xx.txt --lang xx --short-ok fw1.txt[,fw2.txt] > propre.txt
// Statistiques de rejet sur stderr.

import fs from 'node:fs';
import readline from 'node:readline';

function arg(name, def = null) {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : def;
}

const input = arg('input');
const lang = arg('lang');
const shortOkPaths = (arg('short-ok') || '').split(',').filter(Boolean);
if (!input || !lang) {
  console.error('Usage: clean-wordlist.mjs --input <liste> --lang <xx> [--short-ok fw1,fw2]');
  process.exit(1);
}

const lines = (p) => readline.createInterface({ input: fs.createReadStream(p, 'utf8'), crlfDelay: Infinity });

// Mots de 3 lettres attestés (FrequencyWords : "mot compte")
const shortOk = new Set();
for (const p of shortOkPaths) {
  for await (const l of lines(p)) {
    const w = l.split(' ')[0].trim().toLowerCase().normalize('NFC');
    if ([...w].length === 3) shortOk.add(w);
  }
}

const ACUTE = { a: 'á', e: 'é', i: 'í', o: 'ó', u: 'ú' };
const decodeEs = (w) => w.replace(/([aeiou])`/g, (_, v) => ACUTE[v]).replace(/u\{/g, 'ü').replace(/\\/g, 'ñ');

const VALID = /^\p{L}(?:[\p{L}\p{M}'-]*[\p{L}\p{M}])?$/u;

const stats = { lignes: 0, tabulation: 0, es_decode: 0, caracteres: 0, trop_court: 0, court_inconnu: 0, doublons: 0 };
const out = new Set();

for await (const raw of lines(input)) {
  stats.lignes++;
  let w = raw;
  if (w.includes('\t')) {
    stats.tabulation++;
    w = w.split('\t').find((f) => /\p{L}/u.test(f)) ?? '';
  }
  w = w.trim().toLowerCase().normalize('NFC');
  if (lang === 'es' && /[`{\\]/.test(w)) { w = decodeEs(w); stats.es_decode++; }
  if (!VALID.test(w)) { stats.caracteres++; continue; }
  const n = [...w].length;
  if (n < 3) { stats.trop_court++; continue; }
  if (n === 3 && !shortOk.has(w)) { stats.court_inconnu++; continue; }
  if (out.has(w)) { stats.doublons++; continue; }
  out.add(w);
}

const sorted = [...out].sort();
process.stdout.write(sorted.join('\n') + '\n');
console.error(`[clean ${lang}] ${stats.lignes} lignes → ${sorted.length} mots | ` +
  Object.entries(stats).filter(([k]) => k !== 'lignes').map(([k, v]) => `${k} ${v}`).join(', '));
