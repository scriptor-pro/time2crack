#!/usr/bin/env node
// Filtre un corpus "motdepasse\tcompte" pour ne garder que les mots de passe
// contenant un mot propre à une langue : une séquence de lettres (≥ --min-len)
// présente dans la wordlist de la langue et absente de toutes les wordlists d'exclusion.
//
// Deux passes sur le fichier d'entrée (économe en mémoire : seules les séquences de
// lettres du corpus sont gardées, les wordlists sont lues en flux).
//
// Usage :
//   node scripts/models/lang-filter.mjs --input corpus.tsv --words data/wordlists/it.txt \
//     --exclude data/wordlists/en.txt,data/wordlists/fr.txt,... [--min-len 5] [--keep-neutral] > out.tsv
//
//   --keep-neutral : garde aussi les mots de passe sans aucune séquence de lettres ≥ min-len
//                    (123456, abc123…), structures communes à toutes les langues.

import fs from 'node:fs';
import readline from 'node:readline';

function arg(name, def = null) {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : def;
}

const input = arg('input');
const wordsPath = arg('words');
const excludePaths = (arg('exclude') || '').split(',').filter(Boolean);
const minLen = Number(arg('min-len', 5));
const keepNeutral = process.argv.includes('--keep-neutral');
if (!input || !wordsPath) {
  console.error('Usage: lang-filter.mjs --input <tsv> --words <wordlist> [--exclude a,b,c] [--min-len 5] [--keep-neutral]');
  process.exit(1);
}

const lines = (path) => readline.createInterface({ input: fs.createReadStream(path, 'utf8'), crlfDelay: Infinity });
const runsOf = (pw) => (pw.toLowerCase().match(/\p{L}+/gu) || []).filter((r) => [...r].length >= minLen);
const pwOf = (line) => { const t = line.lastIndexOf('\t'); return t > 0 ? line.slice(0, t) : null; };

// Passe 1 : séquences de lettres présentes dans le corpus
const runs = new Map(); // séquence → 1 (dans la langue) | 2 (exclue) | 3 (les deux)
for await (const line of lines(input)) {
  const pw = pwOf(line);
  if (pw) for (const r of runsOf(pw)) runs.set(r, 0);
}

// Wordlists, en flux
async function mark(path, bit) {
  for await (const w of lines(path)) {
    const k = w.trim().toLowerCase();
    const v = runs.get(k);
    if (v !== undefined) runs.set(k, v | bit);
  }
}
await mark(wordsPath, 1);
for (const p of excludePaths) await mark(p, 2);
console.error(`[lang-filter] ${runs.size} séquences distinctes, ${[...runs.values()].filter((v) => v === 1).length} propres à la langue`);

// Passe 2 : sortie
let kept = 0, neutral = 0, seen = 0;
const out = [];
for await (const line of lines(input)) {
  const pw = pwOf(line);
  if (!pw) continue;
  seen++;
  const rs = runsOf(pw);
  let keep = false;
  if (rs.some((r) => runs.get(r) === 1)) { keep = true; kept++; }
  else if (keepNeutral && rs.length === 0) { keep = true; neutral++; }
  if (keep) {
    out.push(line);
    if (out.length >= 10000) { process.stdout.write(out.join('\n') + '\n'); out.length = 0; }
  }
}
if (out.length) process.stdout.write(out.join('\n') + '\n');
console.error(`[lang-filter] ${kept} avec un mot propre à la langue${keepNeutral ? `, ${neutral} neutres` : ''}, sur ${seen} lignes`);
