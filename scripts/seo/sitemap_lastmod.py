#!/usr/bin/env python3
"""Set each sitemap.xml <lastmod> to the date the page's content last changed.

"Content" = what a search engine cares about: <title>, meta description,
visible body text, the link targets in the body and which elements are
hidden with an inline display:none. Changes limited to
<head> plumbing (CSS/JS, Open Graph, hreflang, JSON-LD), to inline
scripts/styles or to the commit-info banner rewritten by the post-commit
hook do not move the date.

The date is the committer date (YYYY-MM-DD) of the newest commit, walking
back the file's history, whose version differs from the previous one in
content. Uncommitted content changes count as today.

Usage (from the repository root):
    python3 -I scripts/seo/sitemap_lastmod.py           # rewrite sitemap.xml
    python3 -I scripts/seo/sitemap_lastmod.py --check   # exit 1 if stale
    python3 -I scripts/seo/sitemap_lastmod.py --ref <sha> --paths a.html b.html
        # check a commit, limited to some pages (pre-push hook)
"""
import argparse
import datetime
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

SITE_HOST = "time2crack.eu"


BANNER = re.compile(r'<small class="commit-info">.*?</small>', re.S)


class ContentExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.title = [], []
        self.desc = ""
        self._skip = 0
        self._in_title = self._in_body = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "body":
            self._in_body = True
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and (a.get("name") or "").lower() == "description":
            self.desc = a.get("content") or ""
        elif tag in self.SKIP:
            self._skip += 1
        elif self._in_body and not self._skip:
            if tag == "a" and a.get("href"):
                self.parts.append(f"[href:{a['href']}]")
            # Hidden -> visible (or the reverse) is a content change.
            if re.search(r"display\s*:\s*none", a.get("style") or "", re.I):
                self.parts.append(f"[hidden:{tag}]")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag in self.SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if self._in_title:
            self.title.append(data)
        elif self._in_body and not self._skip:
            self.parts.append(data)


def fingerprint(html):
    p = ContentExtractor()
    p.feed(BANNER.sub("", html))
    norm = lambda s: re.sub(r"\s+", " ", s).strip()
    return (norm("".join(p.title)), norm(p.desc), norm(" ".join(p.parts)))


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def content_date(path, ref=None):
    """Content date of `path` in the working tree, or in commit `ref` if given."""
    today = datetime.date.today().isoformat()
    base = ref or "HEAD"
    try:
        committed = git("show", f"{base}:{path}")
    except subprocess.CalledProcessError:
        return today          # page not committed yet
    if ref is None and fingerprint(Path(path).read_text(encoding="utf-8")) != fingerprint(committed):
        return today          # uncommitted content change
    # --follow is not used: the site pages have never been renamed.
    log = [l.split(" ", 1) for l in git("log", "--format=%H %cs", base, "--", path).splitlines()]
    current = fingerprint(committed)
    for i, (sha, date) in enumerate(log):
        if i + 1 == len(log):
            return date          # first version of the file
        prev_sha = log[i + 1][0]
        try:
            prev = fingerprint(git("show", f"{prev_sha}:{path}"))
        except subprocess.CalledProcessError:
            return date
        if prev != current:
            return date
        current = prev
    return today


def loc_to_path(loc):
    u = urlparse(loc)
    if u.netloc != SITE_HOST:
        raise SystemExit(f"unexpected host in sitemap: {loc}")
    p = u.path.lstrip("/")
    return p + "index.html" if p == "" or p.endswith("/") else p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="report stale lastmod values, write nothing")
    ap.add_argument("--ref", help="check the pages and sitemap.xml of this commit instead of the "
                                  "working tree (implies --check); used by the pre-push hook")
    ap.add_argument("--paths", nargs="*", help="only consider these page paths")
    args = ap.parse_args()
    if args.ref:
        args.check = True

    sm_path = Path("sitemap.xml")
    sm = git("show", f"{args.ref}:sitemap.xml") if args.ref else sm_path.read_text(encoding="utf-8")
    only = set(args.paths) if args.paths is not None else None
    entry = re.compile(r"(<url>\s*<loc>\s*([^<\s]+)\s*</loc>\s*)(?:<lastmod>[^<]*</lastmod>)?(\s*</url>)")
    changes = []

    def repl(m):
        loc = m.group(2)
        path = loc_to_path(loc)
        if only is not None and path not in only:
            return m.group(0)
        date = content_date(path, args.ref)
        old = re.search(r"<lastmod>([^<]*)</lastmod>", m.group(0))
        if not old or old.group(1) != date:
            changes.append((loc, old.group(1) if old else None, date))
        return f"{m.group(1)}<lastmod>{date}</lastmod>{m.group(3)}"

    new = entry.sub(repl, sm)
    for loc, old, date in changes:
        print(f"{old or '—'} → {date}  {loc}")
    print(f"{len(changes)} lastmod value(s) {'stale' if args.check else 'updated'}")
    if args.check:
        sys.exit(1 if changes else 0)
    if new != sm:
        sm_path.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    main()
