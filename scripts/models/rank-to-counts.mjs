#!/usr/bin/env node
// Reconstitue des comptes approximatifs pour une liste triée par popularité
// sans compteurs, du type HashMob / DailyQuiz :
//   - tête : quelques milliers de mots de passe classés un par un ;
//   - puis des paliers de même compte, chacun trié par ordre alphabétique décroissant,
//     du compte le plus élevé au compte 1 (dernier palier).
//
// Méthode :
//   1. On découpe depuis la fin en séquences alphabétiquement décroissantes :
//      la k-ième en partant de la fin reçoit le compte k.
//   2. On s'arrête quand les paliers deviennent trop petits pour être détectés
//      de façon fiable (< --min-tier lignes) : le reste est la tête.
//   3. Tête : loi de Zipf, compte(r) = c0 × ((H + 1) / (r + 1))^s, raccordée au
//      premier palier fiable (c0 = son compte + 1). L'exposant s est estimé sur la
//      distribution des comptes : n_k ∝ k^-(1 + 1/s) (paliers k = 2 à 10).
//
// Sortie : "motdepasse\tcompte" (stdout), une ligne par mot de passe distinct.
//
// Usage : node scripts/models/rank-to-counts.mjs --input liste.txt [--min-tier 20] > corpus.tsv

import fs from 'node:fs';

function arg(name, def = null) {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : def;
}

const input = arg('input');
const MIN_TIER = Number(arg('min-tier', 20));
if (!input) {
  console.error('Usage: rank-to-counts.mjs --input <liste> [--min-tier 20]');
  process.exit(1);
}

const L = fs.readFileSync(input, 'utf8').split('\n').map((l) => l.replace(/\r$/, ''));
while (L.length && L[L.length - 1] === '') L.pop();
const N = L.length;

// 1-2. Paliers depuis la fin
const tiers = []; // [début, fin) depuis la fin
let end = N;
for (let i = N - 1; i > 0; i--) {
  if (L[i - 1] < L[i]) { // rupture de l'ordre décroissant → début d'un palier
    if (end - i < MIN_TIER) break; // palier trop petit : tout ce qui précède `end` est la tête
    tiers.push([i, end]);
    end = i;
  }
}
const head = end; // lignes [0, head) = tête
const counts = new Float64Array(N);
tiers.forEach(([a, b], k) => { for (let i = a; i < b; i++) counts[i] = k + 1; });

// 3. Exposant de Zipf depuis la distribution des comptes
const n = (k) => tiers[k - 1][1] - tiers[k - 1][0];
const kMax = Math.min(10, tiers.length);
let sx = 0, sy = 0, sxx = 0, sxy = 0, m = 0;
for (let k = 2; k <= kMax; k++) {
  const x = Math.log(k), y = Math.log(n(k));
  sx += x; sy += y; sxx += x * x; sxy += x * y; m++;
}
const slope = (m * sxy - sx * sy) / (m * sxx - sx * sx); // ≈ -(1 + 1/s)
const s = 1 / (-slope - 1);
const c0 = tiers.length + 1;
for (let r = 0; r < head; r++) counts[r] = Math.max(c0, Math.round(c0 * Math.pow(head / (r + 1), s)));

// Sortie (dédoublonnage : on garde le compte le plus élevé)
const seen = new Set();
const out = [];
let total = 0;
for (let i = 0; i < N; i++) {
  const pw = L[i];
  if (!pw || pw.includes('\t') || seen.has(pw)) continue;
  seen.add(pw);
  out.push(`${pw}\t${counts[i]}`);
  total += counts[i];
  if (out.length >= 10000) { process.stdout.write(out.join('\n') + '\n'); out.length = 0; }
}
if (out.length) process.stdout.write(out.join('\n') + '\n');

console.error(
  `[rank-to-counts] ${N} lignes, tête ${head}, ${tiers.length} paliers (compte 1 = ${n(1)} mdp, ` +
  `compte 2 = ${n(2)}), Zipf s = ${s.toFixed(2)}, compte max estimé ${counts[0]}, total ≈ ${Math.round(total)}`
);
