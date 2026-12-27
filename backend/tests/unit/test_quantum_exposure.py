import pytest

from sentinel.quantum.domain import Exposure, Purpose, classify


@pytest.mark.case("Q3-01.1")
@pytest.mark.parametrize(
    "name",
    [
        "RSA",
        "RSA-2048",
        "rsa4096",
        "DH",
        "DHE",
        "ffdhe2048",
        "diffie-hellman-group14-sha256",
        "ECDH",
        "ECDHE",
        "ECDSA",
        "ecdsa-with-SHA384",
        "sha256WithRSAEncryption",
        "X25519",
        "Ed25519",
        "DSA",
        "secp256r1",
        "P-384",
        "RSASSA-PSS",
        "RSAES-OAEP",
        "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384",
        "ecdh-sha2-nistp256",
        "RS256",
        "PS512",
        "ES256K",
        "RSA with something new",
    ],
)
def test_factoring_and_discrete_logarithms_are_vulnerable(name: str) -> None:
    assert classify(name).exposure is Exposure.VULNERABLE


@pytest.mark.case("Q3-01.2")
@pytest.mark.parametrize(
    "name",
    [
        "AES-256",
        "AES-256-GCM",
        "AES128",
        "AES-256-KWP",
        "SHA-384",
        "SHA-256",
        "sha512",
        "SHA3-256",
        "SHA-512/256",
        "SHAKE256",
        "HMAC-SHA256",
        "ChaCha20-Poly1305",
        "HKDF",
        "Argon2id",
        "TLS_AES_128_GCM_SHA256",
    ],
)
def test_symmetric_algorithms_are_not_flagged(name: str) -> None:
    assert classify(name).exposure is Exposure.SYMMETRIC


@pytest.mark.case("Q3-01.3")
@pytest.mark.parametrize(
    "name",
    [
        "",
        "  ",
        "-",
        "FooCipher",
        "AES-Foo",
        "ML-KEM-9000X",
        "DHCP",
        "design",
        "256",
        "GCM",
        "MODES",
        "hybrid KEM",
    ],
)
def test_what_is_not_understood_is_unknown(name: str) -> None:
    assert classify(name).exposure is Exposure.UNKNOWN


@pytest.mark.case("Q3-01.3")
def test_the_part_that_is_not_understood_is_named() -> None:
    assert classify("AES-Foo").not_understood == ("FOO",)
    assert classify("AES-256").not_understood == ()


@pytest.mark.case("Q3-01.4")
@pytest.mark.parametrize(
    ("name", "exposure"),
    [
        ("ML-KEM-768", Exposure.RESISTANT),
        ("ML-DSA-65", Exposure.RESISTANT),
        ("SLH-DSA-SHA2-128s", Exposure.RESISTANT),
        ("SLH-DSA-SHAKE-256f", Exposure.RESISTANT),
        ("X25519MLKEM768", Exposure.HYBRID),
        ("SecP256r1MLKEM768", Exposure.HYBRID),
        ("P256+ML-KEM-768 Hybrid KEM", Exposure.HYBRID),
        ("SPHINCS+-SHA2-128f", Exposure.UNSTANDARDISED),
        ("ML-DSA-65-RSA3072-PSS", Exposure.HYBRID),
        # The key exchange is safe, but the signature is not.
        ("ML-KEM-768 with ECDSA", Exposure.VULNERABLE),
        ("Kyber768", Exposure.UNSTANDARDISED),
        ("X25519Kyber768Draft00", Exposure.UNSTANDARDISED),
        ("sntrup761x25519-sha512", Exposure.UNSTANDARDISED),
        ("Falcon-512", Exposure.UNSTANDARDISED),
        ("SHA-1", Exposure.WEAK_TODAY),
        ("MD5", Exposure.WEAK_TODAY),
        ("3DES", Exposure.WEAK_TODAY),
        ("HMAC-SHA1", Exposure.WEAK_TODAY),
    ],
)
def test_resistant_hybrid_and_weak_ones_are_told_apart(name: str, exposure: Exposure) -> None:
    assert classify(name).exposure is exposure


@pytest.mark.case("Q3-01.4")
def test_the_purpose_shows_what_can_be_decrypted_later() -> None:
    assert classify("ECDHE").purposes == (Purpose.KEY_ESTABLISHMENT,)
    assert classify("ECDSA").purposes == (Purpose.SIGNATURE,)
    assert classify("RSA-2048").purposes == (Purpose.KEY_ESTABLISHMENT, Purpose.SIGNATURE)
    assert classify("AES-256").purposes == ()
