# Threat model

Reviewed on 27 December 2026 for accounts and verdicts, by the development agent. No independent person has reviewed it yet.

## What is protected

1. **The truth of what is shown.** A wrong or altered fact could steer a defender's decision.
2. **The record of forecasts and evidence**, which must not change after the fact.
3. **The secrets:** the database password, the token of the backup store and the secret of the app at Google.
4. **Availability**, within what free hosting allows.

5. **Accounts:** names and addresses of the people who sign in, and that a verdict is by the person it names.

The collected data is public. The accounts are the only personal data.

## Where trust changes

| Boundary | Crosses it |
| --- | --- |
| Public sources to collectors | Files and API answers from CISA, the CVE Program, FIRST, MITRE and NVD |
| Browser to API | Reading by visitors, changes by people with a role. Behind Vercel Authentication or on one machine |
| API to Google | The code of a sign-in and the app's secret, over TLS. Google answers with who the person is |
| API and worker to database | SQL over TLS on the hosted site |
| Repository to production | A push to `main` deploys at once |

## Risks

| Risk | Level | Control | State |
| --- | --- | --- | --- |
| A source sends malformed or hostile data | High | Strict parsing, rejected records are counted and logged, size limits, text is escaped by React and never used as HTML | Controlled |
| A source sends false data | High | Each fact names its source, and the payload is kept with its SHA-256. SENTINEL cannot know that a source is wrong | Accepted: sources are shown, not judged |
| SQL injection | High | Bound parameters only, read-only transactions, and a role that may only read | Controlled. The role is not yet on for the hosted site, where read-only transactions apply |
| Someone alters history in the database | High | Triggers refuse changes to payloads, events and forecasts. The database's owner can remove them | Controlled against mistakes. Accepted for an owner who acts on purpose |
| A stolen password of the database | High | Kept in Vercel only, never logged, and scanned for in every commit | Controlled |
| A vulnerable or malicious package | High | Lockfiles with hashes, a check of known vulnerabilities on every push and each week, few packages | Controlled for known ones |
| A bad change reaches production | High | CI on every push. But a push to `main` deploys without waiting for it, and `main` is not protected | Accepted for M0: changes go through pull requests with passing CI |
| Loss of the hosted database | High | A daily backup outside Supabase, read back after each upload, with an alert if it is missing, and a tested restore | Controlled. The first hosted backup was stored on 27 December 2026 |
| Loss or takeover of the Vercel account, which holds the site and the backups | Medium | Supabase still has the live data. The API and the worker hold a token that can delete backups | Accepted: chosen by the product owner over a second place with the database password |
| Someone reads the hosted site without permission | Medium | Vercel Authentication. The data is public | Controlled |
| Too many or expensive requests | Medium | Limits on pages and query lengths, a statement timeout of 30 seconds, and no public access. There is no rate limit | Accepted while access is private |
| Somebody signs in as another person | High | OpenID Connect with PKCE, state and nonce, and a full check of Google's token. People are known by Google's ID, not by address | Controlled |
| A stolen Google account of an administrator | High | Google's own protection, a session of 12 hours, and an audit log. SENTINEL cannot see whether a second factor was used | Accepted: administrators turn on 2-Step Verification |
| A stolen session | Medium | A cookie that scripts cannot read and only HTTPS carries. The database and its backups hold no usable token | Controlled |
| A shared cache hands one person's answer to another | Medium | Nothing is cached unless its route says so, and whatever looks at who is asking never is ([ADR-047](../adr/047-shared-cache.md)). A test asks the guarded routes | Controlled |
| Another site makes a signed-in person's browser change something | Medium | Changes need `Sec-Fetch-Site: same-origin`, and the cookie is `SameSite=Lax` | Controlled |
| Somebody uses a role they should not have | High | Every change checks the role in the database. A test tries each one as a stranger. Refusals are recorded | Controlled |
| Script injected into the web app | Medium | A content security policy that allows only the app's own files, and links to sources open only as `https` or `http` | Controlled |
| Errors reveal internals | Low | Errors give a request ID and no detail | Controlled |

## Review it again

- before the site opens to the public, which needs a rate limit and a second look at each accepted risk
- when accounts, notes or any other private data are added
- when a model reads text from sources, because that text could try to steer it
