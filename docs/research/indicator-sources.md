# Indicator feeds: terms, limits and retention

Case G6-01.1. Read on 27 December 2026 from copies of the providers' pages, not from the feeds themselves. Read the
terms again before an adapter goes live.

| Provider | Terms | Limits and retention | Content | Verdict |
| --- | --- | --- | --- | --- |
| [SSL Blacklist](https://sslbl.abuse.ch/blacklist/) | CC0, also for commercial use ([terms](https://abuse.ch/terms-of-use/), 3.4) | No key. At most one download every 5 minutes | 10,957 certificate fingerprints of malware servers, 255 malware families | **First** |
| [Feodo Tracker](https://feodotracker.abuse.ch/blocklist/) | CC0, as above | No key. New every 5 minutes, addresses of the last 30 days | Its page says that the datasets are empty. The recommended list held one address, last updated in March 2026 | Not now |
| [ThreatFox](https://threatfox.abuse.ch/faq/) | Free for not-for-profit use. Companies may need to pay. No training of AI models without consent (7.3) | Free key. Volume limits without a number. Indicators expire after 6 months | Addresses, domains and hashes, by malware family | Ask abuse.ch first |
| [URLhaus](https://urlhaus.abuse.ch/api/) | As ThreatFox | Free key. At most one download every 5 minutes. Active addresses, or those of the last 90 days | Addresses that spread malware | Ask abuse.ch first |
| [AlienVault OTX](https://levelblue.com/terms/otx-eula) | Non-commercial use. No republishing, display or access for third parties (2.3) | Not stated in the terms | Reports by its members | No |

## What follows
- A fingerprint names a certificate, not a place. Nobody can visit it, which suits a first indicator feed. It links to
  ATT&CK only where a malware family has the same name there.
- The terms of ThreatFox and URLhaus say nothing about showing their data to others, and SENTINEL is a public
  repository with a hosted site. Their ban on AI training also has to be kept away from the forecasts.
