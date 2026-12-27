from typing import Any

import pytest
from pydantic import ValidationError
from tests.crypto_data import algorithm, application, bill

from sentinel.quantum.domain import Exposure, Purpose
from sentinel.quantum.inventory import AssetKind, CryptoAsset, CycloneDx, Inventory, System, read


def load(**changes: Any) -> Inventory:
    return read(CycloneDx.model_validate(bill(**changes)))


def assets(inventory: Inventory) -> dict[str, CryptoAsset]:
    return {item.ref: item for item in inventory.assets}


def systems(inventory: Inventory) -> dict[str, System]:
    return {item.ref: item for item in inventory.systems}


def with_protocol(**suite: Any) -> dict[str, Any]:
    protocol = {
        "type": "cryptographic-asset",
        "bom-ref": "tls",
        "name": "TLS",
        "cryptoProperties": {
            "assetType": "protocol",
            "protocolProperties": {"type": "tls", "version": "1.3", "cipherSuites": [suite] if suite else []},
        },
    }
    return {"components": [protocol], "dependencies": []}


@pytest.mark.case("Q1-01.1")
@pytest.mark.parametrize("version", ["1.6", "1.7"])
def test_algorithms_protocols_and_certificates_are_mapped(version: str) -> None:
    found = assets(load(specVersion=version))
    assert found["rsa"].kind is AssetKind.ALGORITHM
    assert found["rsa"].exposure is Exposure.VULNERABLE
    assert found["rsa"].purposes == (Purpose.SIGNATURE,)
    assert found["rsa"].facts == {"primitive": "signature", "parameters": "2048"}

    assert found["certificate"].kind is AssetKind.CERTIFICATE
    assert found["certificate"].exposure is Exposure.VULNERABLE
    assert found["certificate"].facts == {
        "subject": "CN=shop.test",
        "issuer": "CN=Test CA",
        "valid_until": "2027-06-01T00:00:00+00:00",
        "signature_algorithm": "RSA-2048",
        "public_key": "key of shop.test",
    }

    assert found["tls"].kind is AssetKind.PROTOCOL
    # The suite alone is symmetric. The key exchange that it refers to is not.
    assert (found["tls"].exposure, found["tls"].purposes) == (
        Exposure.VULNERABLE,
        (Purpose.KEY_ESTABLISHMENT,),
    )
    assert found["tls"].facts["version"] == "1.3"
    assert found["aes"].exposure is Exposure.SYMMETRIC


@pytest.mark.case("Q1-01.1")
def test_related_assets_of_version_1_7_are_followed() -> None:
    related = [{"type": "algorithm", "ref": "rsa"}, {"type": "publicKey", "ref": "x25519"}]
    certificate = {
        "type": "cryptographic-asset",
        "bom-ref": "certificate",
        "name": "new",
        "cryptoProperties": {
            "assetType": "certificate",
            "certificateProperties": {"relatedCryptographicAssets": related},
        },
    }
    components = [algorithm("rsa", "RSA"), algorithm("x25519", "X25519"), certificate]
    found = assets(load(specVersion="1.7", components=components, dependencies=[]))["certificate"]
    assert (found.facts["signature_algorithm"], found.facts["public_key"]) == ("RSA", "X25519")


@pytest.mark.case("Q1-01.1")
def test_systems_are_linked_to_what_they_use_and_need() -> None:
    found = systems(load())
    assert found["shop"].needs == ("database", "tls-library")
    assert (found["shop"].uses, found["shop"].exposure) == (("certificate",), Exposure.VULNERABLE)
    assert found["shop"].version == "4.2"
    assert (found["tls-library"].uses, found["tls-library"].exposure) == (("tls",), Exposure.VULNERABLE)
    assert found["database"].exposure is Exposure.WEAK_TODAY
    # The bill does not say what the printer uses.
    assert found["printer"].exposure is Exposure.UNKNOWN


@pytest.mark.case("Q1-01.1")
def test_what_an_asset_is_made_of_counts_for_its_system() -> None:
    found = load()
    assert set(assets(found)["certificate"].refers_to) == {"rsa", "key"}
    assert found.part_of(["certificate"]) == {"certificate", "rsa", "key"}
    # The link can also stand among the dependencies, and may go in a circle.
    linked = [
        {"ref": "database", "dependsOn": ["aes"]},
        {"ref": "aes", "dependsOn": ["rsa"]},
        {"ref": "rsa", "dependsOn": ["aes"]},
    ]
    assert systems(load(dependencies=linked))["database"].exposure is Exposure.VULNERABLE


@pytest.mark.case("Q1-01.1")
@pytest.mark.parametrize(
    "named",
    [
        {"cryptoRefArray": ["x25519"]},
        {"relatedCryptographicAssets": [{"type": "algorithm", "ref": "x25519"}]},
    ],
)
def test_a_protocol_can_name_its_algorithms_beside_the_suites(named: dict[str, Any]) -> None:
    protocol = with_protocol()["components"][0]
    protocol["cryptoProperties"]["protocolProperties"] |= named
    found = assets(load(components=[protocol, algorithm("x25519", "X25519")], dependencies=[]))["tls"]
    assert (found.exposure, found.refers_to) == (Exposure.VULNERABLE, ("x25519",))


@pytest.mark.case("Q1-01.1")
def test_nested_components_and_services_are_read() -> None:
    parent = application("parent", components=[application("child")])
    service = {"bom-ref": "service", "name": "payment"}
    found = systems(load(components=[parent], services=[service], dependencies=[]))
    assert set(found) == {"shop", "parent", "child", "service"}


@pytest.mark.case("Q1-01.1")
def test_the_same_component_listed_twice_is_read_once() -> None:
    again = [*bill()["components"], application("shop", version="4.2")]
    assert load(components=again) == load()


@pytest.mark.case("Q1-01.2")
def test_what_the_bill_leaves_out_is_unknown_and_lowers_completeness() -> None:
    full = load()
    # The parameters of SHA-1 and X25519 and the groups of TLS are missing.
    assert full.completeness == pytest.approx(17 / 20)
    components = [item for item in bill()["components"] if item["bom-ref"] not in {"rsa", "key"}]
    partial = load(components=components)
    certificate = assets(partial)["certificate"]
    assert certificate.exposure is Exposure.UNKNOWN
    assert (certificate.facts["signature_algorithm"], certificate.facts["public_key"]) == (None, None)
    assert partial.completeness is not None
    assert partial.completeness < 17 / 20
    assert load(components=[], dependencies=[]).completeness is None


@pytest.mark.case("Q1-01.2")
@pytest.mark.parametrize(
    ("suite", "exposure"),
    [
        ({}, Exposure.UNKNOWN),
        ({"name": "TLS_AES_128_GCM_SHA256"}, Exposure.UNKNOWN),
        ({"name": "TLS_AES_128_GCM_SHA256", "tlsGroups": ["X25519MLKEM768"]}, Exposure.HYBRID),
        ({"name": "TLS_AES_128_GCM_SHA256", "tlsGroups": ["X25519MLKEM768", "x25519"]}, Exposure.VULNERABLE),
        ({"name": "TLS_AES_128_GCM_SHA256", "algorithms": ["missing"]}, Exposure.UNKNOWN),
    ],
)
def test_a_protocol_is_as_good_as_its_worst_known_part(suite: dict[str, Any], exposure: Exposure) -> None:
    assert assets(load(**with_protocol(**suite)))["tls"].exposure is exposure


@pytest.mark.case("Q1-01.1")
@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"bomFormat": "SPDX"}, "CycloneDX"),
        ({"specVersion": "1.4"}, "reads CycloneDX 1.6 and 1.7"),
        ({"components": [application("a"), application("a", version="2")]}, "a is there twice"),
    ],
)
def test_another_format_is_refused(changes: dict[str, Any], problem: str) -> None:
    with pytest.raises((ValidationError, ValueError), match=problem):
        load(**changes)
