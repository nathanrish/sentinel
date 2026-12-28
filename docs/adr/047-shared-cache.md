# ADR-047: Public answers may be kept by the CDN for minutes

**Status:** Accepted, 28 December 2026

## Context
Collections change the data four times a day, but every page view asked the database again, because the API forbade
all caching. The overview alone is about 0.7 MB for each view, and Neon's free plan stops the database after 5 GB in a
month ([ADR-046](046-move-to-neon.md)). The ATT&CK matrix took about a second each time.

## Decision
- **No answer may be cached unless its route says so** with `shared_cache()`. A new route is private until then.
- Public data is fresh for 5 minutes, and may be served for 5 more while the cache asks for a new answer. So it is at
  most about 10 minutes late.
- What comes from one ATT&CK release is fresh for an hour and may be served for a day after that. MITRE publishes
  a few releases a year.
- **Whatever looks at who is asking is never cached.** `current_member` marks the request, and that wins over the route.
  Errors, health, alerts and answers with a cookie are not cached either.
- The graph is not cached, because an analyst has to see their own verdict at once.
- The rule is a standard `Cache-Control` header, so any CDN or proxy can follow it. Browsers are told to ask again.
- The web app itself counts data as current for 5 minutes, and the session for one.

## Consequences
- After a collection, a page can show the state before it for about 10 minutes. The page names the time of its data.
- Vercel keeps a cache for each region and each deployment, so the first view in each still asks the database.
- An answer that depends on the visitor without calling `current_member` would be shared. A test asks every route that
  needs a role, and a review has to look at the others.

## Alternatives
- Redis: another service and password, for what the CDN does without a request to the API.
- Clearing the cache after each collection. It needs a Vercel token in the worker, to save a few minutes.
- A cache in the API's memory: cold for most requests, because the host starts and stops its copies.
