#!/usr/bin/env python3
"""Check a static site build for findability basics (SEO, AEO, GEO).

Usage:
  check-findability.py BUILD_DIR [--base-url https://example.com]
                       [--allow-host cdn.example.net ...] [--strict]

Reads only. Prints one finding per line:
  FAIL <file>: <message>     counts towards exit code 1
  WARN <file>: <message>     informational (exit 1 only with --strict)
Exit 0 = no failures, 1 = findings, 2 = usage error.

Pages with <meta name="robots" content="noindex"> and 404.html are skipped
for the per-page SEO checks and the sitemap check; the external-script check
still applies to them. Python 3.8+, standard library only.
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from html.parser import HTMLParser
from urllib.parse import urlparse

TITLE_MAX = 65
DESC_MIN, DESC_MAX = 50, 160
OG_REQUIRED = ("og:title", "og:description", "og:image", "og:url")


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.has_html = False
        self.titles = []
        self.meta = defaultdict(list)      # name/property (lower) -> [content]
        self.canonicals = []
        self.hreflang = {}                 # lang -> href
        self.h1 = 0
        self.img_total = 0
        self.img_no_alt = []
        self.scripts = []                  # src values
        self.jsonld = []                   # raw text blocks
        self._buf = None
        self._in = None
        self._svg = 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        raw = {k.lower() for k, _ in attrs}
        if tag == "svg":
            self._svg += 1
        elif tag == "html":
            self.has_html = True
            self.lang = a.get("lang", "").strip() or None
        elif tag == "title" and not self._svg:
            self._in, self._buf = "title", []
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or "").strip().lower()
            if key:
                self.meta[key].append(a.get("content", "").strip())
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonicals.append(a.get("href", "").strip())
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang[a["hreflang"].strip().lower()] = a.get("href", "").strip()
        elif tag == "h1":
            self.h1 += 1
        elif tag == "img":
            self.img_total += 1
            if "alt" not in raw:
                self.img_no_alt.append(a.get("src", "?"))
        elif tag == "script":
            if a.get("src"):
                self.scripts.append(a["src"].strip())
            if a.get("type", "").strip().lower() == "application/ld+json":
                self._in, self._buf = "jsonld", []

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag == "svg":
            self._svg -= 1

    def handle_endtag(self, tag):
        if tag == "svg" and self._svg:
            self._svg -= 1
        elif tag == "title" and self._in == "title":
            self.titles.append(" ".join("".join(self._buf).split()))
            self._in = self._buf = None
        elif tag == "script" and self._in == "jsonld":
            self.jsonld.append("".join(self._buf))
            self._in = self._buf = None

    def handle_data(self, data):
        if self._buf is not None:
            self._buf.append(data)


def url_paths(rel):
    """URL paths under which a build file may be served."""
    rel = "/" + rel.replace(os.sep, "/")
    if rel.endswith("/index.html"):
        base = rel[: -len("index.html")]
        return {base, base.rstrip("/") or "/", rel}
    return {rel, rel[: -len(".html")], rel[: -len(".html")] + "/"}


def check_jsonld(text, out):
    try:
        data = json.loads(text)
    except ValueError as e:
        out("FAIL", "JSON-LD does not parse: %s" % e)
        return
    for block in data if isinstance(data, list) else [data]:
        if not isinstance(block, dict):
            out("FAIL", "JSON-LD block is not an object")
            continue
        if "@context" not in block:
            out("FAIL", "JSON-LD block has no @context")
        items = block.get("@graph", [block])
        if not isinstance(items, list):
            items = [items]
        for item in items:
            if not isinstance(item, dict) or "@type" not in item:
                label = item.get("@id", "?") if isinstance(item, dict) else "?"
                out("FAIL", "JSON-LD item without @type (@id: %s)" % label)


def sitemap_locs(build, name, seen, out):
    """Collect <loc> values from a sitemap or a sitemap index (local files only)."""
    path = os.path.join(build, name)
    if not os.path.realpath(path).startswith(os.path.realpath(build) + os.sep):
        out("FAIL", name, "sitemap index points outside the build directory")
        return []
    if name in seen or not os.path.isfile(path):
        if name not in seen:
            out("FAIL", name, "sitemap file listed in the index is missing from the build")
        return []
    seen.add(name)
    try:
        # Reads the user's own build, not untrusted input; stdlib expat does not fetch external entities.
        root = ET.parse(path).getroot()  # nosemgrep: python.lang.security.use-defused-xml-parse.use-defused-xml-parse
    except ET.ParseError as e:
        out("FAIL", name, "sitemap does not parse: %s" % e)
        return []
    locs = [(el.text or "").strip() for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "loc"]
    if root.tag.rsplit("}", 1)[-1] == "sitemapindex":
        found = []
        for loc in locs:
            found += sitemap_locs(build, urlparse(loc).path.lstrip("/"), seen, out)
        return found
    return locs


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("build_dir")
    ap.add_argument("--base-url", help="production origin, e.g. https://example.com")
    ap.add_argument("--allow-host", action="append", default=[], metavar="HOST",
                    help="extra host allowed in <script src> (repeatable)")
    ap.add_argument("--strict", action="store_true", help="warnings also give exit 1")
    args = ap.parse_args()

    build = os.path.abspath(args.build_dir)
    if not os.path.isdir(build):
        print("error: not a directory: %s" % build, file=sys.stderr)
        return 2
    base = urlparse(args.base_url) if args.base_url else None
    if base and not (base.scheme and base.netloc):
        print("error: --base-url must be absolute, e.g. https://example.com", file=sys.stderr)
        return 2

    counts = {"FAIL": 0, "WARN": 0}

    def emit(level, where, msg):
        counts[level] += 1
        print("%s %s: %s" % (level, where, msg))

    # --- pages ---------------------------------------------------------------
    files = []
    for dirpath, dirnames, filenames in os.walk(build):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d != "node_modules")
        for f in sorted(filenames):
            if f.lower().endswith((".html", ".htm")):
                files.append(os.path.relpath(os.path.join(dirpath, f), build))
    if not files:
        emit("FAIL", ".", "no HTML files found in build directory")

    pages = {}
    for rel in files:
        p = Page()
        try:
            with open(os.path.join(build, rel), encoding="utf-8", errors="replace") as fh:
                p.feed(fh.read())
            p.close()
        except Exception as e:  # malformed input must not crash the run
            emit("FAIL", rel, "could not parse HTML: %s" % e)
            continue
        pages[rel] = p

    own_hosts = {h.lower() for h in args.allow_host}
    if base:
        own_hosts.add(base.netloc.lower())

    titles, descs, indexable = defaultdict(list), defaultdict(list), []
    for rel, p in pages.items():
        out = lambda level, msg, rel=rel: emit(level, rel, msg)

        for src in p.scripts:
            u = urlparse(src)
            host = u.netloc.lower()
            if host and host not in own_hosts:
                out("FAIL", "external script from %s (self-host it or pass --allow-host %s)" % (host, host))

        if not p.has_html:
            continue  # fragment or include, not a page
        robots = " ".join(p.meta.get("robots", [])).lower()
        if "noindex" in robots or os.path.basename(rel).lower() in ("404.html", "404.htm"):
            continue
        indexable.append(rel)

        title = p.titles[0] if p.titles else ""
        if not title:
            out("FAIL", "missing or empty <title>")
        else:
            titles[title].append(rel)
            if len(title) > TITLE_MAX:
                out("WARN", "title is %d chars (aim for at most %d)" % (len(title), TITLE_MAX))
        if len(p.titles) > 1:
            out("FAIL", "%d <title> elements" % len(p.titles))

        desc = (p.meta.get("description") or [""])[0]
        if not desc:
            out("FAIL", "missing or empty meta description")
        else:
            descs[desc].append(rel)
            if not DESC_MIN <= len(desc) <= DESC_MAX:
                out("WARN", "meta description is %d chars (aim for %d-%d)" % (len(desc), DESC_MIN, DESC_MAX))

        if not p.lang:
            out("FAIL", "<html> has no lang attribute")

        if not p.canonicals:
            out("FAIL", "missing <link rel=\"canonical\">")
        elif len(p.canonicals) > 1:
            out("FAIL", "%d canonical links" % len(p.canonicals))
        else:
            c = urlparse(p.canonicals[0])
            if not (c.scheme and c.netloc):
                out("FAIL", "canonical is not an absolute URL: %s" % p.canonicals[0])
            elif base and (c.scheme, c.netloc.lower()) != (base.scheme, base.netloc.lower()):
                out("FAIL", "canonical points to %s://%s, expected %s://%s"
                    % (c.scheme, c.netloc, base.scheme, base.netloc))

        for key in OG_REQUIRED:
            if not (p.meta.get(key) or [""])[0]:
                out("FAIL", "missing %s" % key)
        img = (p.meta.get("og:image") or [""])[0]
        if img and not urlparse(img).scheme:
            out("FAIL", "og:image must be an absolute URL: %s" % img)
        if not (p.meta.get("twitter:card") or [""])[0]:
            out("WARN", "missing twitter:card")

        if p.h1 == 0:
            out("FAIL", "no <h1>")
        elif p.h1 > 1:
            out("WARN", "%d <h1> elements (one main heading reads clearer)" % p.h1)

        if p.img_no_alt:
            shown = ", ".join(p.img_no_alt[:3]) + (" ..." if len(p.img_no_alt) > 3 else "")
            out("FAIL", "%d of %d <img> without alt attribute: %s" % (len(p.img_no_alt), p.img_total, shown))

        for block in p.jsonld:
            check_jsonld(block, out)

        if p.hreflang:
            mine = url_paths(rel)
            if not any(urlparse(h).path in mine for h in p.hreflang.values()):
                out("FAIL", "hreflang set has no self-reference")
            if "x-default" not in p.hreflang:
                out("WARN", "hreflang set has no x-default")
            for lang, href in p.hreflang.items():
                target = urlparse(href).path
                for other, q in pages.items():
                    if other != rel and target in url_paths(other):
                        if not any(urlparse(h).path in mine for h in q.hreflang.values()):
                            out("FAIL", "hreflang %s points to %s, which does not link back" % (lang, other))

    for label, seen in (("title", titles), ("meta description", descs)):
        for value, rels in seen.items():
            if len(rels) > 1:
                for rel in rels:
                    others = ", ".join(r for r in rels if r != rel)
                    emit("FAIL", rel, "duplicate %s, also on %s" % (label, others))

    if indexable and not any(pages[r].jsonld for r in indexable):
        emit("WARN", ".", "no JSON-LD structured data on any page")

    # --- site-level ----------------------------------------------------------
    site = lambda level, where, msg: emit(level, where, msg)
    if not os.path.isfile(os.path.join(build, "sitemap.xml")):
        emit("FAIL", "sitemap.xml", "missing")
    else:
        locs = sitemap_locs(build, "sitemap.xml", set(), site)
        listed = set()
        for loc in locs:
            u = urlparse(loc)
            if not (u.scheme and u.netloc):
                emit("FAIL", "sitemap.xml", "<loc> is not an absolute URL: %s" % loc)
            elif base and (u.scheme, u.netloc.lower()) != (base.scheme, base.netloc.lower()):
                emit("FAIL", "sitemap.xml", "<loc> not on %s: %s" % (args.base_url, loc))
            listed.add(u.path or "/")
        for rel in indexable:
            if not url_paths(rel) & listed:
                emit("FAIL", rel, "page is not listed in sitemap.xml")
        known = set()
        for rel in pages:
            known |= url_paths(rel)
        for path in sorted(listed - known):
            if not os.path.exists(os.path.join(build, path.lstrip("/"))):
                emit("FAIL", "sitemap.xml", "lists %s, which is not in the build" % path)
        for rel in pages:
            if rel not in indexable and pages[rel].has_html and url_paths(rel) & listed:
                emit("FAIL", rel, "noindex or 404 page is listed in sitemap.xml")

    robots_path = os.path.join(build, "robots.txt")
    if not os.path.isfile(robots_path):
        emit("FAIL", "robots.txt", "missing")
    else:
        with open(robots_path, encoding="utf-8", errors="replace") as fh:
            lines = [l.split("#", 1)[0].strip() for l in fh]
        sitemaps = [l.split(":", 1)[1].strip() for l in lines if l.lower().startswith("sitemap:")]
        if not sitemaps:
            emit("FAIL", "robots.txt", "no Sitemap: line")
        for s in sitemaps:
            u = urlparse(s)
            if not (u.scheme and u.netloc):
                emit("FAIL", "robots.txt", "Sitemap: must be an absolute URL: %s" % s)
            elif base and u.netloc.lower() != base.netloc.lower():
                emit("FAIL", "robots.txt", "Sitemap: not on %s: %s" % (args.base_url, s))
        agent = []
        fresh = True
        for l in lines:
            m = re.match(r"(?i)(user-agent|disallow|allow|crawl-delay)\s*:\s*(.*)", l)
            if not m:
                continue
            field, value = m.group(1).lower(), m.group(2).strip()
            if field == "user-agent":
                agent = [value] if fresh else agent + [value]
                fresh = False
            else:
                fresh = True  # a rule line closes the group of user-agents
                if field == "disallow" and value == "/" and "*" in agent:
                    emit("FAIL", "robots.txt", "blocks all crawlers (User-agent: * / Disallow: /)")

    if not os.path.isfile(os.path.join(build, "llms.txt")):
        emit("WARN", "llms.txt", "missing (optional, cheap, unproven)")

    print("%d pages checked (%d indexable): %d fail, %d warn"
          % (len(pages), len(indexable), counts["FAIL"], counts["WARN"]))
    return 1 if counts["FAIL"] or (args.strict and counts["WARN"]) else 0


if __name__ == "__main__":
    sys.exit(main())
