# ADR-025: One vendor and product from many names, by rules and reviewed decisions

**Status:** Accepted, 25 December 2026

## Context
Sources write names in their own way: "Microsoft", "Microsoft Corporation" and "microsoft". Without matching them,
the graph has three vendors. A wrong match is worse than a missing one, because it shows a CVE under a vendor that
does not have it.

Of 1,285 KEV entries whose CVE record names a vendor, 922 match exactly. Another 104 match when case and
punctuation are ignored, and 126 when legal forms are too. The other 133 need knowledge: a new company name, a
buyer, or a record that names a library and not the product.

## Decision
- **Every spelling is an entity of its own,** and a link goes to the spelling that the source used. A merge is a
  separate row that says to show one entity as another. Ending it restores everything, and it stays as history.
- **A rule merges only names that differ in writing:** case, spaces, punctuation, legal form, and the vendor's name
  before a product. "+" and "#" count, and digits that stand apart are not joined, so Notepad++ is not Notepad and
  1.2 is not 12. Words such as "Foundation" or "Networks" are not legal forms.
- **Everything else is a decision by a person,** in `intelligence/name_decisions.py`, with a reason and a source. A
  decision can also take back a merge by the rule. Such a change is a reviewed pull request, so it needs no
  accounts and works where nobody has a shell.
- Names of one company are one vendor, also after a new name. A company that was bought is not its buyer, and
  divisions that publish separately stay apart.
- **The name CISA uses is shown,** and then the most used one. Once others are merged into a name, it stays the one
  that is shown, so addresses keep working.
- Only **exploited CVEs** are linked. The links are read again after each collection, in about a second. One
  that its source no longer states ends and stays in the history. A record that is missing ends nothing.

## Consequences
- Versions that a source puts into the product's name, such as "Windows 10 Version 1607", stay separate products.
- A vendor also shows CVEs in libraries that it ships, because its own statement in the CVE record says so. The API
  counts those that CISA lists under the vendor separately.
- The entities and merges take about 2 MB. All 453,515 CVEs would take much more of the free 500 MB, and need the
  affected products of older records, which SENTINEL does not keep in full.

## Alternatives
- Comparing by similarity of letters or by a language model. Both need a threshold and make mistakes that look
  plausible.
- NVD's product names (CPE). They exist only for CVEs that NVD analysed, and NVD no longer analyses all of them.
- Replacing names when they are stored. A wrong merge could then not be undone.
