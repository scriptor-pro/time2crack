#!/usr/bin/env python3
"""Static SEO audit of the Time2Crack site.

Reads the HTML files tracked by git (the published pages only) plus
sitemap.xml and robots.txt, and reports issues by category.

Usage:  python3 scripts/seo/audit.py [--verbose] [--json report.json]
Run from the repository root. Exit code 1 if any error-level issue is found.

Only the static HTML is checked: content injected at runtime by
includes.js / app.js (header, footer, home hero) is not seen here.
"""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

SITE = "https://time2crack.eu"
LANGS = ["en", "fr", "es", "pt", "de", "it", "tr", "pl", "nl"]
EXCLUDED_DIRS = ("v2/", "Time2Crack-11ty/", "live-", "nunjuck/", "prototypes/",
                 "docs/", "tests/", "includes/", "node_modules/")
EXCLUDED_NAME = re.compile(r"(proto|PROTO|BRAINSTORM|zindex|\.dev\.html$)")

TITLE_MAX = 60
DESC_MIN, DESC_MAX = 70, 160
# Real byte-length cut-offs of Google snippets are fuzzy: these are the usual
# conservative guidelines, reported as warnings only.


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.html_lang = None
        self.title = None
        self._in_title = False
        self.metas = []          # list of attr dicts
        self.links = []          # <link> attr dicts
        self.h1 = []             # [{'attrs':..., 'text':...}]
        self._h1_depth = 0
        self._h1_buf = []
        self.anchors = []        # href values
        self.imgs = []           # attr dicts
        self.jsonld = []
        self._in_jsonld = False
        self._jsonld_buf = []
        self.in_head = True

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "html":
            self.html_lang = a.get("lang")
        elif tag == "body":
            self.in_head = False
        elif tag == "title" and self.title is None:
            self._in_title = True
            self.title = ""
        elif tag == "meta":
            self.metas.append(a)
        elif tag == "link":
            self.links.append(a)
        elif tag == "h1":
            self._h1_depth += 1
            self._h1_buf = []
            self._h1_attrs = a
        elif tag == "a" and "href" in a:
            self.anchors.append(a["href"])
        elif tag == "img":
            self.imgs.append(a)
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._in_jsonld = True
            self._jsonld_buf = []

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "h1" and self._h1_depth:
            self._h1_depth -= 1
            self.h1.append({"attrs": self._h1_attrs,
                            "text": re.sub(r"\s+", " ", "".join(self._h1_buf)).strip()})
        elif tag == "script" and self._in_jsonld:
            self._in_jsonld = False
            self.jsonld.append("".join(self._jsonld_buf))

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._h1_depth:
            self._h1_buf.append(data)
        if self._in_jsonld:
            self._jsonld_buf.append(data)


def tracked_pages(root):
    out = subprocess.run(["git", "ls-files", "*.html"], cwd=root,
                         capture_output=True, text=True, check=True).stdout.split()
    return sorted(p for p in out
                  if not p.startswith(EXCLUDED_DIRS) and not EXCLUDED_NAME.search(p))


def url_of(path):
    """Public URL of a file path (index.html at root is served as /)."""
    if path == "index.html":
        return SITE + "/"
    return f"{SITE}/{path}"


def path_of(url, known):
    """File path behind a site URL, or None if it is external / unknown."""
    u = urlparse(url)
    if u.netloc and u.netloc != urlparse(SITE).netloc:
        return None
    p = u.path.lstrip("/")
    if p == "" or p.endswith("/"):
        p += "index.html"
    return p if p in known else ("<missing>" + p)


def expected_lang(path):
    first = path.split("/")[0]
    return first if first in LANGS else "en"   # root pages are English


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true", help="list every affected page")
    ap.add_argument("--json", help="write the full report to this file")
    args = ap.parse_args()
    root = Path.cwd()

    pages = tracked_pages(root)
    known = set(pages)
    issues = defaultdict(list)   # (level, check) -> [detail]

    def add(level, check, detail):
        issues[(level, check)].append(detail)

    data = {}
    for p in pages:
        parser = PageParser()
        parser.feed((root / p).read_text(encoding="utf-8", errors="replace"))
        data[p] = parser

    def meta(pp, name=None, prop=None):
        for m in pp.metas:
            if name and m.get("name", "").lower() == name:
                return m.get("content")
            if prop and m.get("property", "").lower() == prop:
                return m.get("content")
        return None

    all_files = set(subprocess.run(["git", "ls-files"], cwd=root, capture_output=True,
                                   text=True, check=True).stdout.split())

    info = {}
    for p, pp in data.items():
        robots = (meta(pp, name="robots") or "").lower()
        noindex = "noindex" in robots
        canon = [l.get("href") for l in pp.links if l.get("rel", "").lower() == "canonical"]
        canonical = canon[0] if canon else None
        info[p] = {"noindex": noindex, "canonical": canonical}

    # ---------- per-page checks ----------
    titles, descs = defaultdict(list), defaultdict(list)
    for p, pp in data.items():
        noindex = info[p]["noindex"]
        canonical = info[p]["canonical"]
        is_canonical_page = canonical and path_of(canonical, known) == p
        indexable = not noindex and is_canonical_page

        # lang
        if pp.html_lang != expected_lang(p):
            add("error", "html lang ≠ language folder", f"{p}: lang={pp.html_lang!r}")

        # title
        t = (pp.title or "").strip()
        if not t:
            add("error", "missing <title>", p)
        else:
            if len(t) > TITLE_MAX:
                add("warn", f"title > {TITLE_MAX} chars", f"{p} ({len(t)}): {t}")
            if indexable:
                titles[t].append(p)

        # description
        d = meta(pp, name="description")
        n_desc = sum(1 for m in pp.metas if m.get("name", "").lower() == "description")
        if n_desc > 1:
            add("error", "several meta descriptions", p)
        if not d:
            add("error" if not noindex else "info", "missing meta description", p)
        else:
            if len(d) < DESC_MIN:
                add("warn", f"description < {DESC_MIN} chars", f"{p} ({len(d)})")
            if len(d) > DESC_MAX:
                add("warn", f"description > {DESC_MAX} chars", f"{p} ({len(d)})")
            if indexable:
                descs[d].append(p)

        # h1
        if not noindex:
            if len(pp.h1) == 0:
                add("error", "no h1", p)
            elif len(pp.h1) > 1:
                add("error", "several h1", f"{p}: {[h['text'][:40] for h in pp.h1]}")
            for h in pp.h1:
                style = h["attrs"].get("style", "").replace(" ", "").lower()
                if "display:none" in style or "visibility:hidden" in style or "hidden" in h["attrs"]:
                    add("error", "hidden h1", f"{p}: {h['text'][:50]}")
                if not h["text"]:
                    add("error", "empty h1", p)

        # canonical
        canon_tags = [l for l in pp.links if l.get("rel", "").lower() == "canonical"]
        if not canon_tags:
            add("error" if not noindex else "info", "missing canonical", p)
        else:
            if len(canon_tags) > 1:
                add("error", "several canonicals", p)
            if not canonical.startswith(SITE + "/"):
                add("error", "canonical not absolute on the site domain", f"{p}: {canonical}")
            tgt = path_of(canonical, known)
            if tgt is None or tgt.startswith("<missing>"):
                add("error", "canonical points to a missing page", f"{p} → {canonical}")
            elif tgt != p and info[tgt]["canonical"] and path_of(info[tgt]["canonical"], known) != tgt:
                add("error", "canonical chain (target is not self-canonical)", f"{p} → {canonical}")
            elif tgt != p and info[tgt]["noindex"]:
                add("error", "canonical to a noindex page", f"{p} → {canonical}")

        # hreflang
        alts = {l.get("hreflang"): l.get("href") for l in pp.links
                if l.get("rel", "").lower() == "alternate" and l.get("hreflang")}
        if indexable:
            missing = [x for x in LANGS + ["x-default"] if x not in alts]
            if not alts:
                add("error", "indexable page without hreflang", p)
            elif missing:
                add("error", "incomplete hreflang set", f"{p}: missing {missing}")
            own_lang = expected_lang(p)
            if alts and path_of(alts.get(own_lang, ""), known) != p:
                add("error", "hreflang set does not include the page itself",
                    f"{p}: {own_lang} → {alts.get(own_lang)}")
            if alts.get("x-default") and alts.get("en") and alts["x-default"] != alts["en"]:
                add("warn", "x-default ≠ en version", p)
        elif alts and not noindex:
            add("warn", "hreflang on a page canonicalised elsewhere", p)
        for lang, href in alts.items():
            tgt = path_of(href, known)
            if tgt is None or tgt.startswith("<missing>"):
                add("error", "hreflang points to a missing page", f"{p}: {lang} → {href}")
                continue
            if indexable:
                if info[tgt]["noindex"]:
                    add("error", "hreflang to a noindex page", f"{p}: {lang} → {href}")
                tc = info[tgt]["canonical"]
                if tc and path_of(tc, known) != tgt:
                    add("error", "hreflang to a non-canonical URL", f"{p}: {lang} → {href}")
                # reciprocity
                back = {l.get("hreflang"): l.get("href") for l in data[tgt].links
                        if l.get("rel", "").lower() == "alternate" and l.get("hreflang")}
                if lang != "x-default" and path_of(back.get(expected_lang(p), ""), known) != p:
                    add("error", "hreflang not reciprocal", f"{p} → {tgt} (no link back)")

        # open graph / twitter
        if indexable:
            for prop in ("og:title", "og:description", "og:url", "og:image", "og:type"):
                if not meta(pp, prop=prop):
                    add("warn", f"missing {prop}", p)
            ogurl = meta(pp, prop="og:url")
            if ogurl and canonical and ogurl != canonical:
                add("warn", "og:url ≠ canonical", f"{p}: {ogurl} vs {canonical}")
            ogimg = meta(pp, prop="og:image")
            if ogimg:
                iu = urlparse(urljoin(url_of(p), ogimg))
                if iu.netloc == urlparse(SITE).netloc and iu.path.lstrip("/") not in all_files:
                    add("error", "og:image file missing", f"{p}: {ogimg}")
                if re.search(r"\.(ico|svg)$", iu.path) or "favicon" in iu.path:
                    add("error", "og:image is an icon (no usable share preview)", f"{p}: {ogimg}")
            twimg = meta(pp, name="twitter:image")
            if twimg and (re.search(r"\.(ico|svg)$", twimg) or "favicon" in twimg):
                add("error", "twitter:image is an icon", f"{p}: {twimg}")
            own_loc = meta(pp, prop="og:locale")
            alt_locs = [m.get("content") for m in pp.metas
                        if m.get("property", "").lower() == "og:locale:alternate"]
            if own_loc and alt_locs:
                all_locs = {"en_US", "fr_FR", "es_ES", "pt_PT", "de_DE", "it_IT", "tr_TR", "pl_PL", "nl_NL"}
                if len(alt_locs) != len(set(alt_locs)) or set(alt_locs) != all_locs - {own_loc}:
                    add("error", "og:locale:alternate ≠ the 8 other locales",
                        f"{p}: missing {sorted(all_locs - {own_loc} - set(alt_locs))}, "
                        f"extra {sorted(set(alt_locs) - (all_locs - {own_loc}))}")
            if not meta(pp, name="twitter:card"):
                add("warn", "missing twitter:card", p)

        # JSON-LD
        for block in pp.jsonld:
            try:
                json.loads(block)
            except json.JSONDecodeError as e:
                add("error", "invalid JSON-LD", f"{p}: {e}")
        if indexable and not pp.jsonld:
            add("warn", "no JSON-LD", p)

        # images
        for img in pp.imgs:
            if "alt" not in img:
                add("warn", "img without alt attribute", f"{p}: {img.get('src', '?')}")

        # viewport
        if not meta(pp, name="viewport"):
            add("error", "missing viewport", p)

    for t, ps in titles.items():
        if len(ps) > 1:
            add("warn", "duplicate title between indexable pages", f"{t!r}: {ps}")
    for d, ps in descs.items():
        if len(ps) > 1:
            add("warn", "duplicate description between indexable pages", f"{d[:60]!r}…: {ps}")

    # ---------- internal links ----------
    broken = Counter()
    for p, pp in data.items():
        base = url_of(p)
        for href in pp.anchors:
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")) or "${" in href:
                continue
            full = urljoin(base, href)
            u = urlparse(full)
            if u.netloc != urlparse(SITE).netloc:
                continue
            fp = u.path.lstrip("/")
            if fp == "" or fp.endswith("/"):
                fp += "index.html"
            if fp not in all_files:
                broken[(p, href)] += 1
    for (p, href), n in sorted(broken.items()):
        add("error", "broken internal link", f"{p}: {href}" + (f" (×{n})" if n > 1 else ""))

    # ---------- sitemap ----------
    sm = (root / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm)
    if len(locs) != len(set(locs)):
        add("error", "duplicate URLs in sitemap", str([u for u, c in Counter(locs).items() if c > 1]))
    in_sitemap = set()
    for u in locs:
        tgt = path_of(u, known)
        if tgt is None or tgt.startswith("<missing>"):
            add("error", "sitemap URL with no page", u)
            continue
        in_sitemap.add(tgt)
        if info[tgt]["noindex"]:
            add("error", "noindex page in sitemap", u)
        tc = info[tgt]["canonical"]
        if tc and tc != u:
            add("error", "sitemap URL ≠ its canonical", f"{u} (canonical {tc})")
    for p in pages:
        c = info[p]["canonical"]
        if not info[p]["noindex"] and c and path_of(c, known) == p and p not in in_sitemap:
            add("error", "indexable canonical page missing from sitemap", p)
    lastmods = Counter(re.findall(r"<lastmod>([^<]+)</lastmod>", sm))
    if len(lastmods) == 1:
        add("info", "all sitemap lastmod values are identical", f"{next(iter(lastmods))} × {sum(lastmods.values())}")

    # ---------- robots.txt ----------
    robots = (root / "robots.txt").read_text(encoding="utf-8")
    if not re.search(r"^Sitemap:\s*" + re.escape(SITE) + r"/sitemap\.xml", robots, re.M):
        add("error", "robots.txt does not declare the sitemap", "robots.txt")
    for line in robots.splitlines():
        m = re.match(r"\s*Disallow:\s*(\S+)", line)
        if m:
            rule = re.escape(m.group(1)).replace(r"\*", ".*")
            hit = sorted(p for p in in_sitemap if re.match(rule, "/" + p))
            if hit:
                add("error", "sitemap page blocked by robots.txt", f"{m.group(1)}: {hit[:3]}")

    # ---------- report ----------
    order = {"error": 0, "warn": 1, "info": 2}
    totals = Counter()
    print(f"SEO audit — {len(pages)} pages, {sum(1 for p in pages if not info[p]['noindex'])} indexable "
          f"(noindex: {sum(1 for p in pages if info[p]['noindex'])}), sitemap: {len(locs)} URLs\n")
    for (level, check), details in sorted(issues.items(), key=lambda kv: (order[kv[0][0]], kv[0][1])):
        totals[level] += len(details)
        print(f"[{level.upper():5}] {check} — {len(details)}")
        shown = details if args.verbose else details[:5]
        for d in shown:
            print(f"         {d}")
        if len(details) > len(shown):
            print(f"         … {len(details) - len(shown)} more (--verbose)")
    print(f"\nTotal: {totals['error']} errors, {totals['warn']} warnings, {totals['info']} info")

    if args.json:
        Path(args.json).write_text(json.dumps(
            [{"level": l, "check": c, "details": d} for (l, c), d in issues.items()],
            ensure_ascii=False, indent=1), encoding="utf-8")
    sys.exit(1 if totals["error"] else 0)


if __name__ == "__main__":
    main()
