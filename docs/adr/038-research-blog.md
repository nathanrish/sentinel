# ADR-038: Blog articles are typed content that must cite

**Status:** Accepted, 27 December 2026

## Context
The product owner wants a separate blog on current security research, above all post-quantum cryptography and security
in the age of AI, that collates papers and documents and tags the actual sources.

## Decision
- Articles are **part of the web app's code**, in `frontend/src/blog/posts/`. They need no database, no editor and no new
  dependency, load without the API, and change only through a pull request.
- Sources stand once, in `sources.ts`, with authors, date, address, **kind** and **how much of it was read**. A preprint is
  always called not peer reviewed.
- An article is a row of blocks. A test fails if a passage, table row or chart **cites nothing or cites an unknown source**.
- What SENTINEL concludes itself is a block of its own, "Our reading". This keeps observation and judgement apart, as
  everywhere in SENTINEL.
- Each article says that Claude wrote it and that Anthropic makes Claude, because articles also cite Anthropic.
- A new or changed article needs [the review](../research/blog-review.md).

## Consequences
- The test shows that there is a citation, not that it is right. That takes the review.
- An article is a snapshot of its date. Nothing updates it when a source changes.
- Search engines and link previews see only the site's general title, since pages are drawn in the browser.

## Alternatives
- Markdown files. Easier to write, but they need a parser and check nothing by themselves.
- Articles in the database, with an editor. Worth it once several people write.
- Collecting papers automatically. A list of new papers is not an article, and nobody would have read them.
