#!/usr/bin/env node
// Entraîne les modèles PCFG et Markov (ordre 3) à partir d'un corpus pondéré.
//
// Entrée : fichier TSV "motdepasse\tcompte" (une ligne par mot de passe distinct).
// Sorties (format lu par core/rank/pcfg.js et core/rank/markov.js) :
//   <out>/pcfg-data<suffix>.json
//   <out>/markov-ngrams<suffix>.json
//
// Usage :
//   node scripts/models/train-models.mjs --corpus corpus.tsv --lang fr \
//     --out data/calibration --source "description du corpus" \
//     [--pcfg-min 3] [--trigram-min 2]
//
// Choix :
//   - Casse conservée : rankMarkov() ne met pas le mot de passe en minuscules.
//   - Les totaux (skeleton_total, *_totals) sont calculés AVANT élagage, pour que
//     les probabilités des entrées conservées restent exactes ; les entrées élaguées
//     retombent sur le lissage (PCFG : hors distribution ; Markov : bigramme).
//   - Segmentation identique à extractSkeleton() de core/rank/pcfg.js :
//     \p{L} → L, [0-9] → D, le reste → S.

import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';

function arg(name, def = null) {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : def;
}

const corpusPath = arg('corpus');
const lang = arg('lang');
const outDir = arg('out', 'data/calibration');
const source = arg('source', corpusPath);
const PCFG_MIN = Number(arg('pcfg-min', 3));
const TRIGRAM_MIN = Number(arg('trigram-min', 2));
const MAX_LEN = 64;

if (!corpusPath || !lang) {
  console.error('Usage: train-models.mjs --corpus <tsv> --lang <xx> [--out dir] [--source txt]');
  process.exit(1);
}

const suffix = lang === 'en' ? '' : `-${lang}`;

function charClass(c) {
  if (/\p{L}/u.test(c)) return 'L';
  if (/[0-9]/.test(c)) return 'D';
  return 'S';
}

// ─── Accumulateurs ────────────────────────────────────────────────────────────
let totalPasswords = 0;
let distinct = 0;
let skipped = 0;

const skeletons = new Map();
const segments = { L: new Map(), D: new Map(), S: new Map() };

const starts = new Map();
const bigrams = new Map();
const trigrams = new Map();
const bigramTotals = new Map();
const trigramTotals = new Map();
const charTotals = new Map();
const lengthCounts = new Map();

const inc = (m, k, w) => m.set(k, (m.get(k) || 0) + w);

// ─── Lecture du corpus ────────────────────────────────────────────────────────
const rl = readline.createInterface({ input: fs.createReadStream(corpusPath, 'utf8'), crlfDelay: Infinity });
for await (const line of rl) {
  const tab = line.lastIndexOf('\t');
  if (tab <= 0) { skipped++; continue; }
  const pw = line.slice(0, tab);
  const w = Number(line.slice(tab + 1));
  // Rejets : poids invalide, octets non UTF-8 (U+FFFD), caractères de contrôle, longueur
  if (!(w > 0) || pw.includes('�') || /[\p{Cc}]/u.test(pw)) { skipped++; continue; }
  const chars = [...pw];
  if (chars.length === 0 || chars.length > MAX_LEN) { skipped++; continue; }

  distinct++;
  totalPasswords += w;
  inc(lengthCounts, chars.length, w);

  // PCFG : squelette + segments
  let skel = '';
  let i = 0;
  while (i < chars.length) {
    const cls = charClass(chars[i]);
    let j = i + 1;
    while (j < chars.length && charClass(chars[j]) === cls) j++;
    const n = j - i;
    skel += cls + n;
    inc(segments[cls], n, w);
    i = j;
  }
  inc(skeletons, skel, w);

  // Markov ordre 3
  inc(starts, chars[0], w);
  for (let k = 0; k < chars.length; k++) {
    inc(charTotals, chars[k], w);
    if (k >= 1) {
      inc(bigrams, chars[k - 1] + chars[k], w);
      inc(bigramTotals, chars[k - 1], w);
    }
    if (k >= 2) {
      const prefix = chars[k - 2] + chars[k - 1];
      inc(trigrams, prefix + chars[k], w);
      inc(trigramTotals, prefix, w);
    }
  }
}

if (!distinct) {
  console.error('Corpus vide.');
  process.exit(1);
}

// ─── Sérialisation ────────────────────────────────────────────────────────────
const toObj = (m, min = 0) => {
  const o = {};
  for (const [k, v] of [...m.entries()].sort((a, b) => b[1] - a[1])) if (v >= min) o[k] = v;
  return o;
};
const date = new Date().toISOString();

const segObj = {};
for (const cls of ['L', 'D', 'S']) {
  segObj[cls] = {};
  for (const [n, count] of [...segments[cls].entries()].sort((a, b) => a[0] - b[0])) {
    if (cls === 'L') segObj[cls][n] = { count };
    else segObj[cls][n] = { count, space: Math.pow(cls === 'D' ? 10 : 32, n) };
  }
}

const skeletonTotal = [...skeletons.values()].reduce((a, b) => a + b, 0);
const pcfg = {
  total_passwords: totalPasswords,
  skeleton_total: skeletonTotal,
  skeletons: toObj(skeletons, PCFG_MIN),
  segments: segObj,
  threshold: PCFG_MIN,
  metadata: {
    passwordCount: totalPasswords,
    distinctPasswords: distinct,
    uniqueSkeletons: skeletons.size,
    keptSkeletons: [...skeletons.values()].filter((v) => v >= PCFG_MIN).length,
    trainingDate: date,
    language: lang,
    source,
    script: 'scripts/models/train-models.mjs',
  },
};

const charGrandTotal = [...charTotals.values()].reduce((a, b) => a + b, 0);
const markov = {
  order: 3,
  total_passwords: totalPasswords,
  starts: toObj(starts),
  starts_total: totalPasswords,
  bigrams: toObj(bigrams),
  bigram_totals: toObj(bigramTotals),
  trigrams: toObj(trigrams, TRIGRAM_MIN),
  trigram_totals: toObj(trigramTotals),
  char_totals: toObj(charTotals),
  char_grand_total: charGrandTotal,
  length_counts: Object.fromEntries([...lengthCounts.entries()].sort((a, b) => a[0] - b[0])),
  metadata: {
    ngramSize: 3,
    passwordCount: totalPasswords,
    distinctPasswords: distinct,
    uniqueBigrams: bigrams.size,
    uniqueTrigrams: trigrams.size,
    keptTrigrams: [...trigrams.values()].filter((v) => v >= TRIGRAM_MIN).length,
    caseSensitive: true,
    trainingDate: date,
    language: lang,
    source,
    script: 'scripts/models/train-models.mjs',
  },
};

const pcfgPath = path.join(outDir, `pcfg-data${suffix}.json`);
const markovPath = path.join(outDir, `markov-ngrams${suffix}.json`);
fs.writeFileSync(pcfgPath, JSON.stringify(pcfg));
fs.writeFileSync(markovPath, JSON.stringify(markov));

console.error(
  `[train ${lang}] ${distinct} mdp distincts, ${totalPasswords} occurrences, ${skipped} rejetés\n` +
  `  PCFG   : ${pcfg.metadata.keptSkeletons}/${skeletons.size} squelettes → ${pcfgPath} (${fs.statSync(pcfgPath).size} o)\n` +
  `  Markov : ${markov.metadata.keptTrigrams}/${trigrams.size} trigrammes → ${markovPath} (${fs.statSync(markovPath).size} o)`
);
