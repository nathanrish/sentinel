# ADR-045: Analysts see the order of new CVEs, not their probabilities

**Status:** Accepted, 28 December 2026. Replaces the part of [ADR-033](033-forecasts-for-new-cves.md) that shows nothing.

## Context
ADR-033 keeps the forecasts for new CVEs hidden until enough outcomes say whether the probabilities hold, which takes at least half
a year. [Warnings](../research/kev-warnings-result.md) from them would almost always be wrong. But their order has been better than that of
EPSS, and [daily lists](../research/kev-reading-list-result.md) of the first 5% held 46% of the later listings, against 31%.

## Decision
- **Analysts get a daily reading list**: the 5% of each day's new CVEs with the highest forecasts, the highest first.
- **No probability is shown**, only the order. The probabilities wait for their proof as before.
- **The past record stands beside the list**: what such lists found in the test months, and what EPSS found with as many CVEs. As soon
  as the first days are 30 days old, the record of SENTINEL's own lists is shown too.
- A day without a forecast is named with its reason. It is not filled in later.
- Viewers do not see the list, because any Google account can become a viewer and the record needs some knowledge to be read well.
- The list is made when it is asked for, from the stored forecasts. The same rule makes the lists of the test.

## Consequences
- The list has about 27 CVEs a day at today's volume. The first ones are the likelier ones, so an analyst can stop early.
- A model that is promoted without such a test has no past record, and the list says so.
- An analyst may take the list for complete. It misses more than half, which has to stand beside it.

## Alternatives
- A fixed number of CVEs a day. It would hold a shrinking share as the volume grows.
- Waiting for the outcomes. The order is useful today, and the live record will show if it stops being so.
