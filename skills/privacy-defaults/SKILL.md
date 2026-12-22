---
name: privacy-defaults
description: >
  Technical privacy checklist for anything that receives or stores data about people:
  forms, accounts, customer or patient records, uploads, chat or mail content, analytics,
  transcripts, LLM calls on user text. Use when adding a field, table, form, log line,
  notification, third-party service or LLM call that touches personal data, and before a
  release. Technical choices only, no legal advice. Access control and hardening are in
  secure-defaults; agents that read personal data: agent-defaults.
---

# Privacy defaults

Personal data rarely leaks from the database. It leaks from the places nobody designed:
logs, URLs, error reports, notifications, test fixtures, prompts. This checklist is about
those. A checklist, not a guarantee, and not legal advice: section 7 lists what to hand to
the owner.

## 1. Data map first
Write a table in the README ("Data" section) before building, and update it with every
change: **field | why it is needed | where it is stored | who else receives it | kept how
long**. A field without a reason is not collected. Every later item is checked against
this table.

## 2. Collect less
- Year of birth or an age band instead of a birth date; city instead of address; no
  national ID numbers unless the owner confirms a legal need.
- Free-text fields attract health, family and money details. Use choices where they do
  the job; otherwise treat the field as sensitive.
- IP addresses and user agents: do not store, or truncate. Rate limiting can use a salted
  hash that rotates daily.
- Record IDs are random, never an email, a name or a sequence number.

## 3. Where it leaks
Go through each and write the result in the data map.
- **URLs**: no names, emails, tokens or search terms about people in paths or query
  strings (they land in proxy logs, browser history, referrers, analytics). Use POST
  bodies and opaque IDs.
- **Logs**: log IDs and event names, never request bodies, form values or whole objects.
  Check the proxy's access log format and the framework's default request logging too.
- **Error trackers**: scrub request bodies, headers, cookies and local variables before
  sending; keep the tracker's "send personal data" option off; no user email as user ID.
- **Notifications** (chat, push, mail subject): a ping and a link to a page behind login.
  The content passes through other companies' servers and shows on lock screens.
- **LLM and other APIs**: send only the fields the task needs; replace names with
  placeholders when the output does not need them and map back afterwards; do not log
  prompts and responses; pick the region and the no-training, no-retention setting on
  purpose, and write down which one.
- **Analytics and embeds**: no user identifiers in events, page titles or URLs. Every
  third-party font, script, map, video or captcha sends the visitor's IP to that party;
  self-host or leave it out on pages behind login.
- **Caches**: authenticated responses get `Cache-Control: private, no-store`.
- **Mail**: a form that mails submissions puts the data in a mailbox with no retention.
  Store it in the app, mail a ping.
- **Exports and temp files**: generated CSV/PDF files are deleted after download and are
  never in a public or guessable path.

## 4. Retention and deletion
- Every table and bucket with personal data has a retention period in the data map and a
  scheduled job that enforces it. No job means it is kept forever.
- Soft delete is not deletion: hard-delete or anonymise after a fixed window.
- Deletion reaches files and object storage, search indexes, caches, derived data
  (summaries, embeddings, thumbnails) and each processor that got a copy.
- Logs and backups have their own retention. State how long deleted data survives in
  backups; a restore must re-apply deletions made since the backup.
- Build two commands from day one: export everything about one person, delete everything
  about one person, both keyed on the internal ID.

## 5. Test and demo data
- Production data never goes to dev, staging, CI, demos, screenshots, issue trackers or
  prompts. Use generated data (fixed seed), `example.com` addresses and obviously fake names.
- If a production copy is unavoidable, pseudonymise before it leaves: consistent
  replacement for names and IDs, free-text fields dropped (names hide in notes), dates
  shifted, rare combinations (postcode + birth date) coarsened. It is still personal data
  as long as it can be mapped back.

## 6. Protect what is sensitive
Health, children, finances, identity documents, location history, credentials, private messages.
- Disk encryption only covers a stolen disk. For these fields add application-level
  encryption with the key outside the database, so a database dump or SQL injection alone
  does not reveal them. Backups encrypted, key stored elsewhere.
- Uploads outside the web root, random names, an access check on every download, EXIF
  (GPS) stripped from images.
- Keep identity (name, contact) in a separate table from content, joined by a random ID,
  so most queries, exports and logs never touch the identity.
- Multi-user systems: record who viewed or exported sensitive records.

## 7. Hand to the owner (do not decide these)
List them in the README and ask: which processors and regions are acceptable (the data
map shows each one; many services default to a US region, set it explicitly), consent and
privacy wording, agreements with processors, how long the law requires or allows keeping
each category, and what must happen after a leak.

## Proof
- The README has the data map, with a retention period and recipient list for every row.
- **Canary person**: one test record with a unique marker (for example the name
  `Zzcanary Q7x`) was submitted through the real flow, and a search for the marker in app
  logs, proxy logs, error tracker payloads and notification text found nothing.
- The delete command ran on the canary; a search of the database dump and file storage
  for the marker found nothing. The export command returned the canary's data before that.
- The reply lists the section 7 questions for the owner.
