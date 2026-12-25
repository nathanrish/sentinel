"""Decisions about names that a rule cannot make. Each one is reviewed in a pull request (ADR-025).

Names of one company are the same vendor, also after it changed its name. A company that was bought is not the
same vendor as its buyer, so VMware and Broadcom are two. Neither are two divisions that publish separately.
"""

from sentinel.intelligence.naming import SameVendor, Separate


def _full_name(shown: str, full: str, partner: str) -> SameVendor:
    return SameVendor(
        (shown, full),
        f"The CVE Program lists the vendor's full name as {full}.",
        f"https://www.cve.org/PartnerInformation/ListofPartners/partner/{partner}",
    )


SAME_VENDORS: tuple[SameVendor, ...] = (
    _full_name("Apache", "Apache Software Foundation", "apache"),
    _full_name("Arista", "Arista Networks", "Arista"),
    _full_name("Grafana", "Grafana Labs", "GRAFANA"),
    _full_name("Jenkins", "Jenkins Project", "jenkins"),
    _full_name("Juniper", "Juniper Networks", "juniper"),
    _full_name("Progress", "Progress Software Corporation", "ProgressSoftware"),
    _full_name("QNAP", "QNAP Systems", "qnap"),
    _full_name("TIBCO", "TIBCO Software", "tibco"),
    SameVendor(
        ("Meta Platforms", "Facebook"),
        "Facebook, Inc. changed its name to Meta in October 2021.",
        "https://about.fb.com/news/2021/10/facebook-company-is-now-meta/",
    ),
)

SEPARATE: tuple[Separate, ...] = ()
