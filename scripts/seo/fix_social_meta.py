#!/usr/bin/env python3
"""One-off fix of the social-sharing metadata (2026-11-29 audit).

1. og:image / twitter:image pointing to the favicon -> og-time2crack.jpg,
   with og:image:width / og:image:height (1200x630).
2. og:locale:alternate lists that do not hold exactly the other 8 locales
   (duplicates, missing fr_FR) are rebuilt. Lists that are only in a
   different order are left alone.
3. Root index.html: add og:url, og:site_name, og:locale(+alternates) and the
   twitter:* tags that en/index.html already has.
4. Root index.html: "How does it work?" link -> en/how-time2crack-works.html
   (/how-time2crack-works.html does not exist).

Idempotent. Run from the repository root:  python3 -I scripts/seo/fix_social_meta.py
"""
import pathlib
import re
import subprocess

IMG = "https://time2crack.eu/og-time2crack.jpg"
LOC = ["en_US", "fr_FR", "es_ES", "pt_PT", "de_DE", "it_IT", "tr_TR", "pl_PL", "nl_NL"]
EXCLUDED = re.compile(r"^(v2|Time2Crack-11ty|nunjuck|prototypes|docs|tests|includes|live-)")


def pages():
    out = subprocess.run(["git", "ls-files", "*.html"], capture_output=True, text=True, check=True)
    return [f for f in out.stdout.split()
            if not EXCLUDED.match(f) and not re.search("proto|PROTO|zindex|BRAINSTORM", f)]


def fix_image(s):
    s, n = re.subn(r'(<meta (?:property="og:image"|name="twitter:image") content=")'
                   r'https://time2crack\.eu/favicon\.(?:ico|svg)(")', rf"\g<1>{IMG}\2", s)
    if "og:image:width" not in s:
        m = re.search(r'<meta property="og:image" content="' + re.escape(IMG) + r'"(\s*/?)>', s)
        if m:
            end = m.group(1)
            # Same layout as the og:image tag: own indented line, or inline.
            line_start = s.rfind("\n", 0, m.start()) + 1
            prefix = s[line_start:m.start()]
            sep = "\n" + prefix if prefix.strip() == "" else ""
            add = (f'{sep}<meta property="og:image:width" content="1200"{end}>'
                   f'{sep}<meta property="og:image:height" content="630"{end}>')
            s = s[:m.end()] + add + s[m.end():]
    return s, n > 0


def fix_locales(s):
    own = re.search(r'<meta property="og:locale" content="([^"]+)"(\s*/?)>', s)
    alts = list(re.finditer(r'<meta property="og:locale:alternate" content="([^"]+)"\s*/?>', s))
    if not own or not alts:
        return s, False
    want = [l for l in LOC if l != own.group(1)]
    have = [a.group(1) for a in alts]
    if sorted(have) == sorted(want):
        return s, False
    between = s[alts[0].end():alts[1].start()] if len(alts) > 1 else ""
    joined = between.join(f'<meta property="og:locale:alternate" content="{l}"{own.group(2)}>'
                          for l in want)
    return s[:alts[0].start()] + joined + s[alts[-1].end():], True


def fix_root_index():
    p = pathlib.Path("index.html")
    s = p.read_text(encoding="utf-8")
    s = s.replace('<a href="how-time2crack-works.html" id="how-it-works-link">',
                  '<a href="en/how-time2crack-works.html" id="how-it-works-link">', 1)
    if "og:url" not in s:
        title = re.search(r'<meta property="og:title" content="([^"]*)"', s).group(1)
        desc = re.search(r'<meta property="og:description" content="([^"]*)"', s).group(1)
        anchor = '  <meta property="og:type" content="website" />\n'
        assert anchor in s, "og:type anchor not found in index.html"
        extra = (anchor
                 + '  <meta property="og:url" content="https://time2crack.eu/" />\n'
                 + '  <meta property="og:site_name" content="Time2Crack" />\n'
                 + '  <meta property="og:locale" content="en_US" />\n'
                 + "".join(f'  <meta property="og:locale:alternate" content="{l}" />\n'
                           for l in LOC[1:])
                 + '  <meta name="twitter:card" content="summary_large_image" />\n'
                 + f'  <meta name="twitter:title" content="{title}" />\n'
                 + f'  <meta name="twitter:description" content="{desc}" />\n'
                 + f'  <meta name="twitter:image" content="{IMG}" />\n')
        s = s.replace(anchor, extra, 1)
    p.write_text(s, encoding="utf-8")


def main():
    n_img = n_loc = 0
    for f in pages():
        p = pathlib.Path(f)
        s = orig = p.read_text(encoding="utf-8")
        s, a = fix_image(s)
        s, b = fix_locales(s)
        n_img += a
        n_loc += b
        if s != orig:
            p.write_text(s, encoding="utf-8")
    fix_root_index()
    print(f"share image fixed: {n_img} pages, locale lists fixed: {n_loc} pages, root index.html done")


if __name__ == "__main__":
    main()
