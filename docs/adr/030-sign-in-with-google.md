# ADR-030: Sign in with Google

**Status:** Accepted, 27 December 2026. Chosen by the product owner

## Context
Roles and verdicts ([ADR-028](028-accounts-and-writes.md), [ADR-029](029-link-reviews.md)) need to know who a person
is. SENTINEL's own passwords would have to be stored, protected and reset.

## Decision
- **OpenID Connect with Google**, by the authorization code flow with PKCE, state and nonce. SENTINEL asks for
  `openid email profile` only and keeps none of Google's tokens.
- The ID token is checked in full: signature by Google's current keys, issuer, audience, expiry and nonce.
- A person is known by Google's ID for them. The name and address are only shown.
- **Anybody who reaches the site can sign in, as a viewer.** A viewer sees no more than a visitor does.
- `SENTINEL_FIRST_ADMINISTRATOR` names the person who becomes administrator while there is none. The address counts
  only if Google vouches for it: Gmail, or an organization that Google hosts.
- Without Google's settings the server offers no sign-in, and all writes are refused.

## Consequences
- **SENTINEL cannot require a second factor.** Google tells only published and verified apps how a person signed in,
  and verification needs a domain of our own. Administrators must turn on Google's 2-Step Verification themselves.
- For these basic scopes, Google needs no review of the app, and people need not be listed as test users.
- If the only administrator loses their Google account, another address in `SENTINEL_FIRST_ADMINISTRATOR` does not help
  while the lost account is active. It must be disabled in the database first: see the runbook.
- Another service that speaks OpenID Connect needs its own addresses and rules, but the same flow.
- New package: PyJWT, with cryptography.

## Alternatives
- SENTINEL's own accounts with a second factor. They store passwords and need email.
- One owner without accounts. A second analyst could not be told apart.
- Supabase's sign-in service. It would tie the app to one host, which the containers do not need.
