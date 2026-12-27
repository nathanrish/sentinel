"""An inventory of the cryptography that a system uses, read from a CycloneDX bill of materials."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from sentinel.quantum.domain import Classification, Exposure, Purpose, classify

MAX_COMPONENTS = 5000
_VERSIONS = ("1.6", "1.7")

# The first that applies to any part applies to the whole. Unknown comes before everything that sounds better.
_WORST_FIRST = (
    Exposure.VULNERABLE,
    Exposure.WEAK_TODAY,
    Exposure.UNKNOWN,
    Exposure.UNSTANDARDISED,
    Exposure.HYBRID,
    Exposure.RESISTANT,
    Exposure.SYMMETRIC,
)

type Text = Annotated[str, Field(max_length=1000)]
type Names = Annotated[list[Text], Field(max_length=1000)]


class _Read(BaseModel):
    """What SENTINEL reads of the format. It ignores the rest."""

    model_config = ConfigDict(extra="ignore")


class _Related(_Read):
    type: Text = ""
    ref: Text = ""


class _AlgorithmProperties(_Read):
    primitive: Text | None = None
    algorithmFamily: Text | None = None
    parameterSetIdentifier: Text | None = None
    ellipticCurve: Text | None = None
    curve: Text | None = None


class _CertificateProperties(_Read):
    subjectName: Text | None = None
    issuerName: Text | None = None
    notValidAfter: datetime | None = None
    signatureAlgorithmRef: Text | None = None
    subjectPublicKeyRef: Text | None = None
    relatedCryptographicAssets: Annotated[list[_Related], Field(max_length=100)] = []


class _CipherSuite(_Read):
    name: Text | None = None
    algorithms: Names = []
    tlsGroups: Names = []
    tlsSignatureSchemes: Names = []


class _ProtocolProperties(_Read):
    type: Text | None = None
    version: Text | None = None
    cipherSuites: Annotated[list[_CipherSuite], Field(max_length=500)] = []
    cryptoRefArray: Names = []
    relatedCryptographicAssets: Annotated[list[_Related], Field(max_length=100)] = []


class _MaterialProperties(_Read):
    type: Text | None = None
    size: int | None = None
    algorithmRef: Text | None = None
    relatedCryptographicAssets: Annotated[list[_Related], Field(max_length=100)] = []


class _CryptoProperties(_Read):
    assetType: Literal["algorithm", "certificate", "protocol", "related-crypto-material"]
    algorithmProperties: _AlgorithmProperties = _AlgorithmProperties()
    certificateProperties: _CertificateProperties = _CertificateProperties()
    protocolProperties: _ProtocolProperties = _ProtocolProperties()
    relatedCryptoMaterialProperties: _MaterialProperties = _MaterialProperties()


class _Component(_Read):
    name: Text
    ref: Text | None = Field(default=None, alias="bom-ref")
    version: Text | None = None
    cryptoProperties: _CryptoProperties | None = None
    components: Annotated[list["_Component"], Field(max_length=MAX_COMPONENTS)] = []


class _Metadata(_Read):
    # What the whole bill is about.
    component: _Component | None = None


class _Dependency(_Read):
    ref: Text
    dependsOn: Names = []
    provides: Names = []


class CycloneDx(_Read):
    """A CycloneDX bill of materials in JSON."""

    bomFormat: Literal["CycloneDX"]
    specVersion: str
    metadata: _Metadata = _Metadata()
    components: Annotated[list[_Component], Field(max_length=MAX_COMPONENTS)] = []
    services: Annotated[list[_Component], Field(max_length=MAX_COMPONENTS)] = []
    dependencies: Annotated[list[_Dependency], Field(max_length=MAX_COMPONENTS)] = []

    @field_validator("specVersion")
    @classmethod
    def _supported(cls, version: str) -> str:
        if version not in _VERSIONS:
            raise ValueError(f"SENTINEL reads CycloneDX {' and '.join(_VERSIONS)}, not {version}")
        return version


class AssetKind(StrEnum):
    ALGORITHM = "algorithm"
    CERTIFICATE = "certificate"
    PROTOCOL = "protocol"
    KEY_MATERIAL = "key_material"


class CryptoAsset(BaseModel):
    model_config = ConfigDict(frozen=True)

    ref: str
    name: str
    kind: AssetKind
    exposure: Exposure
    purposes: tuple[Purpose, ...]
    # What the bill says about it. None where it says nothing.
    facts: dict[str, str | None]
    # Other assets that it is made of, such as the algorithms of a certificate.
    refers_to: tuple[str, ...]


class System(BaseModel):
    """Software, a device or a service that uses cryptography."""

    model_config = ConfigDict(frozen=True)

    ref: str
    name: str
    version: str | None
    # The cryptographic assets that it uses directly.
    uses: tuple[str, ...]
    # Other systems that it needs.
    needs: tuple[str, ...]
    # The worst of what it uses, also through other assets. Unknown if the bill names nothing.
    exposure: Exposure
    purposes: tuple[Purpose, ...]


class Inventory(BaseModel):
    model_config = ConfigDict(frozen=True)

    spec_version: str
    assets: tuple[CryptoAsset, ...]
    systems: tuple[System, ...]
    # The share of the expected facts that the bill states. None without any asset.
    completeness: float | None

    def part_of(self, names: Iterable[str]) -> set[str]:
        """These assets and everything that they are made of."""
        return _part_of({asset.ref: asset for asset in self.assets}, names)


@dataclass(frozen=True, slots=True)
class _Judged:
    exposure: Exposure
    purposes: frozenset[Purpose] = frozenset()


_UNKNOWN = _Judged(Exposure.UNKNOWN)


def _worst(judged: Iterable[_Judged]) -> _Judged:
    """The worst exposure, with the purposes of the parts that have it. Unknown if there is nothing."""
    found = list(judged)
    if not found:
        return _UNKNOWN
    exposure = next(item for item in _WORST_FIRST if any(part.exposure is item for part in found))
    return _Judged(
        exposure, frozenset().union(*(part.purposes for part in found if part.exposure is exposure))
    )


def read(bill: CycloneDx) -> Inventory:
    """Turn a bill of materials into an inventory. What it leaves out stays unknown."""
    root = [bill.metadata.component] if bill.metadata.component else []
    components = _by_reference(_flat([*root, *bill.components, *bill.services]))
    links = _links(bill.dependencies)
    reader = _Reader(components, links)
    assets = [
        reader.asset(ref, item.name, item.cryptoProperties)
        for ref, item in components.items()
        if item.cryptoProperties is not None
    ]
    facts = [value for asset in assets for value in asset.facts.values()]
    return Inventory(
        spec_version=bill.specVersion,
        assets=tuple(assets),
        systems=tuple(_systems(components, links, {asset.ref: asset for asset in assets})),
        completeness=sum(value is not None for value in facts) / len(facts) if facts else None,
    )


def _flat(components: Iterable[_Component]) -> Iterable[_Component]:
    for item in components:
        yield item
        yield from _flat(item.components)


def _by_reference(components: Iterable[_Component]) -> dict[str, _Component]:
    found: dict[str, _Component] = {}
    for number, item in enumerate(components, start=1):
        ref = item.ref or f"component-{number}"
        # Tools often list the main component a second time. The same reference for another is an error.
        if found.get(ref, item) != item:
            raise ValueError(f"the reference {ref} is there twice")
        found[ref] = item
    if len(found) > MAX_COMPONENTS:
        raise ValueError(f"SENTINEL reads up to {MAX_COMPONENTS} components")
    return found


def _links(dependencies: Sequence[_Dependency]) -> dict[str, dict[str, None]]:
    """What each component names as a dependency, once and in the order of the bill."""
    links: dict[str, dict[str, None]] = {}
    for item in dependencies:
        links.setdefault(item.ref, {}).update(dict.fromkeys((*item.dependsOn, *item.provides)))
    return links


def _part_of(assets: Mapping[str, CryptoAsset], names: Iterable[str]) -> set[str]:
    found: set[str] = set()
    waiting = list(names)
    while waiting:
        ref = waiting.pop()
        if ref not in found:
            found.add(ref)
            waiting += assets[ref].refers_to
    return found


def _systems(
    components: Mapping[str, _Component],
    linked: Mapping[str, Mapping[str, None]],
    assets: Mapping[str, CryptoAsset],
) -> Iterable[System]:
    for ref, component in components.items():
        if component.cryptoProperties is None:
            links = linked.get(ref, {})
            uses = tuple(name for name in links if name in assets)
            judged = _worst(
                _Judged(assets[name].exposure, frozenset(assets[name].purposes))
                for name in _part_of(assets, uses)
            )
            yield System(
                ref=ref,
                name=component.name,
                version=component.version,
                uses=uses,
                needs=tuple(
                    name for name in links if name in components and name not in assets and name != ref
                ),
                exposure=judged.exposure,
                purposes=tuple(sorted(judged.purposes)),
            )


class _Reader:
    """Judges assets, following references from a certificate or protocol to its algorithms."""

    def __init__(self, components: Mapping[str, _Component], links: Mapping[str, Mapping[str, None]]) -> None:
        self._components = components
        self._links = links
        self._algorithms = {
            ref
            for ref, item in components.items()
            if item.cryptoProperties is not None and item.cryptoProperties.assetType == "algorithm"
        }

    def asset(self, ref: str, name: str, properties: _CryptoProperties) -> CryptoAsset:
        match properties.assetType:
            case "algorithm":
                kind, judged = AssetKind.ALGORITHM, self._algorithm(ref)
                facts = _algorithm_facts(properties.algorithmProperties)
            case "certificate":
                kind = AssetKind.CERTIFICATE
                judged, facts = self._certificate(properties.certificateProperties)
            case "protocol":
                kind = AssetKind.PROTOCOL
                judged, facts = self._protocol(properties.protocolProperties)
            case "related-crypto-material":
                kind = AssetKind.KEY_MATERIAL
                judged, facts = self._material(properties.relatedCryptoMaterialProperties)
        return CryptoAsset(
            ref=ref,
            name=name,
            kind=kind,
            exposure=judged.exposure,
            purposes=tuple(sorted(judged.purposes)),
            facts=facts,
            refers_to=self._refers_to(ref, properties),
        )

    def _refers_to(self, ref: str, properties: _CryptoProperties) -> tuple[str, ...]:
        named = [*self._links.get(ref, {}), *_references(properties)]
        return tuple(
            dict.fromkeys(
                name
                for name in named
                if name != ref and name in self._components and self._components[name].cryptoProperties
            )
        )

    def _algorithm(self, ref: str | None) -> _Judged:
        """The judgement of a referenced algorithm. A key counts as the algorithm that it is for."""
        component = self._components.get(ref or "")
        if component is None or component.cryptoProperties is None:
            return _UNKNOWN
        properties = component.cryptoProperties
        if properties.assetType == "related-crypto-material":
            target = _key_algorithm(properties.relatedCryptoMaterialProperties)
            # Only one step, so that references in a circle end.
            return self._algorithm(target) if target in self._algorithms else _UNKNOWN
        if properties.assetType != "algorithm":
            return _UNKNOWN
        details = properties.algorithmProperties
        return _narrow(_first_understood((component.name, details.algorithmFamily)), details.primitive)

    def _name(self, ref: str | None) -> str | None:
        component = self._components.get(ref or "")
        return component.name if component else None

    def _certificate(self, given: _CertificateProperties) -> tuple[_Judged, dict[str, str | None]]:
        related = {item.type: item.ref for item in given.relatedCryptographicAssets}
        signature = given.signatureAlgorithmRef or related.get("algorithm")
        key = given.subjectPublicKeyRef or related.get("publicKey") or related.get("public-key")
        return _worst((self._algorithm(signature), self._algorithm(key))), {
            "subject": given.subjectName,
            "issuer": given.issuerName,
            "valid_until": given.notValidAfter.isoformat() if given.notValidAfter else None,
            "signature_algorithm": self._name(signature),
            "public_key": self._name(key),
        }

    def _protocol(self, given: _ProtocolProperties) -> tuple[_Judged, dict[str, str | None]]:
        suites = [suite.name for suite in given.cipherSuites if suite.name]
        groups = [group for suite in given.cipherSuites for group in suite.tlsGroups]
        schemes = [scheme for suite in given.cipherSuites for scheme in suite.tlsSignatureSchemes]
        parts = [_judged(classify(name)) for name in (*suites, *groups, *schemes)]
        parts += [self._algorithm(ref) for ref in _protocol_references(given)]
        # A suite of TLS 1.3 names no key exchange, so it proves nothing about it.
        if not any(Purpose.KEY_ESTABLISHMENT in part.purposes for part in parts):
            parts.append(_UNKNOWN)
        return _worst(parts), {
            "protocol": given.type,
            "version": given.version,
            "cipher_suites": ", ".join(suites) or None,
            "groups": ", ".join(groups) or None,
        }

    def _material(self, given: _MaterialProperties) -> tuple[_Judged, dict[str, str | None]]:
        algorithm = _key_algorithm(given)
        return self._algorithm(algorithm) if algorithm in self._algorithms else _UNKNOWN, {
            "type": given.type,
            "size": str(given.size) if given.size is not None else None,
            "algorithm": self._name(algorithm),
        }


def _references(properties: _CryptoProperties) -> Iterable[str]:
    """Everything that a certificate, protocol or key names by its reference."""
    certificate = properties.certificateProperties
    material = properties.relatedCryptoMaterialProperties
    yield from (
        ref
        for ref in (certificate.signatureAlgorithmRef, certificate.subjectPublicKeyRef, material.algorithmRef)
        if ref
    )
    yield from (
        item.ref
        for item in (*certificate.relatedCryptographicAssets, *material.relatedCryptographicAssets)
        if item.ref
    )
    yield from _protocol_references(properties.protocolProperties)


def _protocol_references(given: _ProtocolProperties) -> Iterable[str]:
    yield from (ref for suite in given.cipherSuites for ref in suite.algorithms)
    yield from given.cryptoRefArray
    yield from (item.ref for item in given.relatedCryptographicAssets if item.ref)


def _key_algorithm(given: _MaterialProperties) -> str | None:
    related = {item.type: item.ref for item in given.relatedCryptographicAssets}
    return given.algorithmRef or related.get("algorithm")


def _algorithm_facts(given: _AlgorithmProperties) -> dict[str, str | None]:
    return {
        "primitive": given.primitive if given.primitive != "unknown" else None,
        "parameters": given.parameterSetIdentifier or given.ellipticCurve or given.curve,
    }


def _judged(found: Classification) -> _Judged:
    return _Judged(found.exposure, frozenset(found.purposes))


def _first_understood(names: Iterable[str | None]) -> _Judged:
    found = (_judged(classify(name)) for name in names if name)
    return next((item for item in found if item.exposure is not Exposure.UNKNOWN), _UNKNOWN)


def _narrow(judged: _Judged, primitive: str | None) -> _Judged:
    """RSA can do both. The primitive says which of them is meant."""
    stated = {
        "signature": Purpose.SIGNATURE,
        "kem": Purpose.KEY_ESTABLISHMENT,
        "key-agree": Purpose.KEY_ESTABLISHMENT,
        "pke": Purpose.KEY_ESTABLISHMENT,
    }.get(primitive or "")
    if stated in judged.purposes:
        return _Judged(judged.exposure, frozenset({stated}))
    return judged
