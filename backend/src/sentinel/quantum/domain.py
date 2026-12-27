"""Whether an algorithm would fall to a quantum computer, judged from its name alone."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class Exposure(StrEnum):
    # Rests on factoring or discrete logarithms, which Shor's algorithm solves.
    VULNERABLE = "vulnerable"
    # A vulnerable and a resistant algorithm for the same purpose. It holds while one of them does.
    HYBRID = "hybrid"
    # A finished standard that is made to withstand quantum computers.
    RESISTANT = "resistant"
    # Made to withstand them, but not a finished NIST standard, or an earlier form of one.
    UNSTANDARDISED = "unstandardised"
    # Symmetric encryption and hashes. No replacement is needed because of quantum computers.
    SYMMETRIC = "symmetric"
    # Too weak already today, whatever quantum computers do.
    WEAK_TODAY = "weak_today"
    # Never to be read as safe.
    UNKNOWN = "unknown"


class Purpose(StrEnum):
    # Recorded traffic can be decrypted later, so this part is urgent already.
    KEY_ESTABLISHMENT = "key_establishment"
    SIGNATURE = "signature"


@dataclass(frozen=True, slots=True)
class Classification:
    exposure: Exposure
    # What the public-key algorithms can be used for. Both if the name leaves it open.
    purposes: tuple[Purpose, ...]
    # The parts of the name that were not understood.
    not_understood: tuple[str, ...]


_KEY = frozenset({Purpose.KEY_ESTABLISHMENT})
_SIGN = frozenset({Purpose.SIGNATURE})
_BOTH = _KEY | _SIGN
_NONE: frozenset[Purpose] = frozenset()

type _Meaning = tuple[Exposure | None, frozenset[Purpose]]

# A space stands for an optional separator. The first match wins, so longer names come first.
_WORDS: tuple[tuple[Exposure | None, frozenset[Purpose], str], ...] = (
    (Exposure.RESISTANT, _KEY, r"ML KEM( ?(512|768|1024))?"),
    (Exposure.RESISTANT, _SIGN, r"ML DSA( ?(44|65|87))?"),
    (Exposure.RESISTANT, _SIGN, r"SLH DSA( (SHA2|SHAKE))?( (128|192|256) ?[SF]?)?|LMS|HSS|XMSS( ?MT)?"),
    (Exposure.UNSTANDARDISED, _KEY, r"KYBER( ?\d+)?( ?DRAFT\d*)?|HQC|FRODO ?KEM|CLASSIC MC ?ELIECE|BIKE"),
    (Exposure.UNSTANDARDISED, _KEY, r"SNTRUP\d+|NTRU"),
    (Exposure.UNSTANDARDISED, _SIGN, r"DILITHIUM( ?\d+)?|FALCON|FN DSA"),
    (Exposure.UNSTANDARDISED, _SIGN, r"SPHINCS ?(PLUS|\+)?( (SHA2|SHAKE))?( (128|192|256) ?[SF]?)?"),
    (Exposure.VULNERABLE, _KEY, r"(EC|FF)?DHE?( ?ANON)?( GROUP ?\d+)?|DIFFIE HELLMAN( GROUP ?\d+)?"),
    (Exposure.VULNERABLE, _KEY, r"FFDHE\d+|[XR]25519|X448|(EC)?MQV|ECIES|X3DH|EL ?GAMAL|RSAES|RSA OAEP"),
    (Exposure.VULNERABLE, _KEY, r"SRP|J PAKE|SPAKE2"),
    (Exposure.VULNERABLE, _SIGN, r"ED25519|ED448|EDDSA|ECDSA|DSA|DSS|RSASSA|RSA PSS"),
    # Names of JSON Web Algorithms, such as RS256.
    (Exposure.VULNERABLE, _SIGN, r"(RS|PS)(256|384|512)|ES(256K?|384|512)"),
    (Exposure.VULNERABLE, _BOTH, r"RSA|ECC|SM2|SECP ?\d+[RK]1|PRIME256V1|(NIST ?)?P (256|384|521)"),
    (Exposure.VULNERABLE, _BOTH, r"BRAINPOOL ?P?\d+[RT]1|CURVE ?25519"),
    (
        Exposure.WEAK_TODAY,
        _NONE,
        r"MD ?[245]|SHA 1(?!\d)|SHA(?!KE|.?\d)|SHA 224|(3|TRIPLE )DES( EDE)?|DES( EDE3?)?",
    ),
    (Exposure.WEAK_TODAY, _NONE, r"TDEA|RC ?[24]|BLOWFISH|IDEA|SKIPJACK"),
    (Exposure.SYMMETRIC, _NONE, r"AES( ?(128|192|256))?|CHACHA ?20|XCHACHA ?20|CAMELLIA|ARIA|SM[34]"),
    (Exposure.SYMMETRIC, _NONE, r"SHA 3( (256|384|512))?|SHA 2( (256|384|512))?|SHA (256|384|512)( 256)?"),
    (Exposure.SYMMETRIC, _NONE, r"SHAKE ?(128|256)|POLY ?1305|[HCGK]MAC|BLAKE ?[23][BS]?|HKDF"),
    (Exposure.SYMMETRIC, _NONE, r"ARGON2(ID|I|D)?|PBKDF2|SCRYPT|BCRYPT"),
    # Words that say nothing on their own: modes, paddings and sizes.
    (None, _NONE, r"TLS|WITH|AND|ENCRYPTION|GCM|CCM|CBC|CTR|CFB|OFB|ECB|SIV|XTS|KWP?|MGF ?1|PSS|OAEP"),
    (None, _NONE, r"KEM|HYBRID|COMBINER"),
    (None, _NONE, r"PKCS ?1( ?V ?1 5)?|\d+( BITS?)?"),
)
_SEPARATORS = r"[-_ /.,:()+]"
_PATTERNS = tuple(
    ((exposure, purposes), re.compile("(?:" + pattern.replace(" ", _SEPARATORS + "?") + ")"))
    for exposure, purposes, pattern in _WORDS
)
_GAP = re.compile(_SEPARATORS + "+")
_RUN = re.compile("(?:(?!" + _SEPARATORS + ").)+", re.DOTALL)


def classify(name: str) -> Classification:
    """Judge a name such as `X25519MLKEM768` or `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256`."""
    meanings, not_understood = _read(name.upper())
    return Classification(
        exposure=_judge(meanings, complete=not not_understood),
        purposes=tuple(sorted(frozenset().union(*(purposes for _, purposes in meanings)))),
        not_understood=tuple(not_understood),
    )


def _read(text: str) -> tuple[list[_Meaning], list[str]]:
    meanings: list[_Meaning] = []
    not_understood: list[str] = []
    position = 0
    while position < len(text):
        if gap := _GAP.match(text, position):
            position = gap.end()
            continue
        found, end = _read_run(text, position)
        if found is None:
            run = _RUN.match(text, position)
            end = run.end() if run else len(text)
            not_understood.append(text[position:end])
        else:
            meanings += found
        position = end
    return meanings, not_understood


def _read_run(text: str, position: int) -> tuple[list[_Meaning] | None, int]:
    """Words up to the next separator. None if any part is no word, so that DHCP is not read as DH."""
    found: list[_Meaning] = []
    while position < len(text) and not _GAP.match(text, position):
        match = next(
            ((meaning, hit) for meaning, pattern in _PATTERNS if (hit := pattern.match(text, position))), None
        )
        if match is None:
            return None, position
        found.append(match[0])
        position = match[1].end()
    return found, position


def _judge(meanings: Iterable[_Meaning], *, complete: bool) -> Exposure:
    purposes: dict[Exposure, frozenset[Purpose]] = {}
    for exposure, purpose in meanings:
        if exposure is not None:
            purposes[exposure] = purposes.get(exposure, _NONE) | purpose
    exposed = purposes.get(Exposure.VULNERABLE)
    if exposed is not None:
        for resistant, together in (
            (Exposure.RESISTANT, Exposure.HYBRID),
            (Exposure.UNSTANDARDISED, Exposure.UNSTANDARDISED),
        ):
            # A resistant key exchange does not protect a vulnerable signature.
            if complete and exposed & purposes.get(resistant, _NONE):
                return together
        return Exposure.VULNERABLE
    if not complete or not purposes:
        return Exposure.UNKNOWN
    order = (Exposure.WEAK_TODAY, Exposure.UNSTANDARDISED, Exposure.RESISTANT, Exposure.SYMMETRIC)
    return next(exposure for exposure in order if exposure in purposes)
