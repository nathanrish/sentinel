"""Lists in the form of abuse.ch's SSL Blacklist, and an excerpt of its edition of 2 December 2026."""

from pathlib import Path

EXCERPT = Path(__file__).parent / "contract/fixtures/sslbl-2026-12-02-excerpt.csv"


def sha1(number: int) -> str:
    return f"{number:040x}"


def entry(number: int, reason: str, listed_at: str = "2026-12-01 10:00:00") -> str:
    return f"{listed_at},{sha1(number)},{reason}"


def certificate_list(*entries: str, updated: str = "2026-12-02 10:33:06", count: int | None = None) -> bytes:
    lines = [
        "################################################################",
        f"# Last updated: {updated} UTC                        #",
        "################################################################",
        "#",
        "# Listingdate,SHA1,Listingreason",
        *entries,
        f"# END ({len(entries) if count is None else count}) entries",
    ]
    return "\r\n".join(lines).encode()
