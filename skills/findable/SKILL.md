---
name: findable
description: >
  Make a website findable in search engines and citable by AI assistants (SEO, AEO, GEO)
  in one pass, with a script that checks the build. Use when building, redesigning or
  launching any public website or landing page, and for requests about SEO, structured
  data / JSON-LD, sitemap, robots.txt, AI crawlers, llms.txt, hreflang or "why can't
  Google / ChatGPT find us". Not for keyword research, link building or paid ads.
---

# Findable

Search engines, answer boxes and AI assistants read the same thing: crawlable HTML with
facts that agree everywhere. Nothing here guarantees a ranking or a citation; it removes
the reasons to be skipped.

## 1. One facts sheet first

Before any markup, write the entity facts in one place (a data file the templates read):
exact name, address, phone, email, opening hours, people, services, prices if public,
logo URL, profile URLs (`sameAs`). Footer, contact page, JSON-LD, `llms.txt` and external
profiles (maps listing, social, directories) all copy from it, character for character.
A fact you do not have is left out. Never invent ratings, reviews, prices or coordinates.

## 2. Every page

- `<title>` unique, about 60 characters: the specific thing plus the brand.
- Meta description unique, 50-160 characters, written as the answer or the offer.
- `<html lang>` matches the page language. One `<h1>`. Subheadings phrased the way people ask.
- Canonical: absolute, https, self-referencing, same host form and trailing-slash style
  the server really serves. No staging host in it.
- `og:title`, `og:description`, `og:url`, `og:type`, `og:image` (absolute URL, 1200x630)
  and `twitter:card` = `summary_large_image`.
- Images: `alt` that says what is shown (`alt=""` only for decoration), `width`/`height` set.
- Main text, prices and contact details are text in the HTML the server sends, not
  injected by script or baked into images. Check: `curl -s URL | grep "<key phrase>"`.
- Multilingual: every variant lists all variants in `hreflang` including itself, plus
  `x-default`; links go both ways; each variant is canonical to itself.

## 3. Structured data (JSON-LD)

- One `@graph` per page. The main entity gets a stable `@id` (`https://example.com/#business`)
  on the home page; other pages refer to that `@id` instead of repeating it.
- The most specific type that is true: `LocalBusiness` subtype or `Organization`, `Person`,
  `Service`, `Event`, `FAQPage`, `Article`, `BreadcrumbList`, `WebSite`.
- Every value is visible on that same page, same wording and numbers. `FAQPage` only for
  questions shown on the page. No rating markup for reviews that are not shown and real.
- `Event`: `startDate` with timezone offset and a location; drop past events at build time.
- Markup describes; it does not earn rich results by itself, and engines show them for
  fewer types each year. After deploy, run the live URL through a rich-results or
  schema.org validator.

## 4. Answer-first content

- Each key page opens with two or three sentences that stand alone: what this is, for
  whom, where, what it costs or how to start. An assistant quoting only that block should
  quote something correct and complete.
- Under each question-style heading the first sentence is the answer; detail follows.
- Checkable specifics: numbers, dates, prices, place names, a named author, an honest
  "updated" date, a link to the source of any statistic.
- Comparisons in a table, steps in a numbered list. Same content for people and bots.

## 5. Site files

- `sitemap.xml`: only canonical, indexable URLs, absolute; `lastmod` only if it is real.
- `robots.txt`: `User-agent: *` / `Allow: /` plus an absolute `Sitemap:` line. Decide AI
  crawlers on purpose: search and on-demand fetchers (e.g. `OAI-SearchBot`, `ChatGPT-User`,
  `PerplexityBot`, `Claude-SearchBot`) are separate from training crawlers (e.g. `GPTBot`,
  `ClaudeBot`, `Google-Extended`, `CCBot`). A named group replaces the `*` rules for that
  bot. Names change: check the vendor's current docs. A CDN or WAF "block AI bots" switch
  overrides the file, so check it too.
- `llms.txt`: low cost, unproven; no major engine has confirmed using it. If you add it,
  generate it from the facts sheet (name, short summary, links to key pages).
- IndexNow: key file at the root, ping changed URLs on deploy. It reaches Bing and a few
  others, not Google. Submit the sitemap in Google Search Console and Bing Webmaster
  Tools; several assistants lean on Bing's index.
- No third-party scripts: self-host fonts and analytics (faster, private, fewer outages).
- A missing page returns a real 404 status; http and www redirect in one hop.
- Speed (75th percentile, mobile): LCP 2.5 s, INP 200 ms, CLS 0.1. Sized, compressed hero
  image with `fetchpriority="high"` and never lazy-loaded, `font-display: swap`, reserved
  space for images and embeds. Measure with mobile Lighthouse on the deployed URL.

## 6. Check

`python3 scripts/check-findability.py <build-dir> --base-url https://example.com`

Per page: title, description, lang, canonical, OG tags, h1, img alt, JSON-LD syntax,
hreflang return links, third-party scripts (`--allow-host` for exceptions). Per site:
sitemap coverage, robots.txt, llms.txt (warning). Exit 0 = pass, 1 = findings. It cannot
judge whether content is true or good: sections 1, 3 and 4 stay your job.

## Credits

Ideas adapted from sanity-io/agent-toolkit (seo-aeo-best-practices; MIT, © 2025 Sanity),
coreyhaines31/marketingskills (ai-seo; MIT, © 2025 Corey Haines) and
oegeyilmaz9/seo-aeo-geo-ultimate (seo-schema, seo-technical, seo-geo, seo-aeo; Apache-2.0).
No text or code was copied.

## Proof

- `check-findability.py` ran on the final build and exited 0 (or each remaining finding
  is reported with the reason it is accepted).
- One page's JSON-LD was read next to its visible text and matches the facts sheet.
- After deploy: the live `robots.txt`, `sitemap.xml` and one page were fetched and read.
- The report to the user contains no ranking or citation promise.
