#!/usr/bin/env node
// Filtre un corpus "motdepasse\tcompte" (stdin) pour ne garder que les mots de passe
// contenant un mot propre à une langue : une séquence de lettres (≥ --min-len)
// présente dans la wordlist de la langue et absente de la wordlist d'exclusion (anglais).
//
// Usage :
//   node scripts/models/lang-filter.mjs --words data/wordlists/fr.txt \
//     --exclude data/wordlists/en.txt [--min-len 5] < rockyou.tsv > rockyou-fr.tsv

import fs from 'node:fs';
import readline from 'node:readline';

function arg(name, def = null) {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : def;
}

async function loadWords(path) {
  const set = new Set();
  const rl = readline.createInterface({ input: fs.createReadStream(path, 'utf8'), crlfDelay: Infinity });
  for await (const line of rl) {
    const w = line.trim().toLowerCase();
    if (w) set.add(w);
  }
  return set;
}

const wordsPath = arg('words');
const excludePath = arg('exclude');
const minLen = Number(arg('min-len', 5));
if (!wordsPath) {
  console.error('Usage: lang-filter.mjs --words <wordlist> [--exclude <wordlist>] [--min-len 5]');
  process.exit(1);
}

const words = await loadWords(wordsPath);
const exclude = excludePath ? await loadWords(excludePath) : new Set();
console.error(`[lang-filter] ${words.size} mots langue, ${exclude.size} mots exclus, min-len ${minLen}`);

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
let kept = 0, seen = 0;
const out = [];
for await (const line of rl) {
  seen++;
  const tab = line.lastIndexOf('\t');
  if (tab <= 0) continue;
  const pw = line.slice(0, tab);
  const runs = pw.toLowerCase().match(/\p{L}+/gu);
  if (!runs) continue;
  if (runs.some((r) => [...r].length >= minLen && words.has(r) && !exclude.has(r))) {
    out.push(line);
    kept++;
    if (out.length >= 10000) { process.stdout.write(out.join('\n') + '\n'); out.length = 0; }
  }
}
if (out.length) process.stdout.write(out.join('\n') + '\n');
console.error(`[lang-filter] ${kept} / ${seen} lignes retenues`);
