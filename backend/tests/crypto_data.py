"""A small web shop as a CycloneDX bill of materials. Valid against the schemas of 1.6 and 1.7."""

from typing import Any


def _asset(ref: str, name: str, kind: str, key: str, properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "cryptographic-asset",
        "bom-ref": ref,
        "name": name,
        "cryptoProperties": {"assetType": kind, key: properties},
    }


def algorithm(ref: str, name: str, **properties: Any) -> dict[str, Any]:
    return _asset(ref, name, "algorithm", "algorithmProperties", properties)


def application(ref: str, **details: Any) -> dict[str, Any]:
    return {"type": "application", "bom-ref": ref, "name": ref, **details}


def bill(**changes: Any) -> dict[str, Any]:
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {"component": application("shop", version="4.2")},
        "components": [
            application("database"),
            application("tls-library"),
            application("printer"),
            algorithm("rsa", "RSA-2048", primitive="signature", parameterSetIdentifier="2048"),
            algorithm("x25519", "X25519", primitive="key-agree"),
            algorithm("aes", "AES-256-GCM", primitive="ae", parameterSetIdentifier="256"),
            algorithm("sha1", "SHA-1", primitive="hash"),
            _asset(
                "certificate",
                "shop.test",
                "certificate",
                "certificateProperties",
                {
                    "subjectName": "CN=shop.test",
                    "issuerName": "CN=Test CA",
                    "notValidAfter": "2027-06-01T00:00:00Z",
                    "signatureAlgorithmRef": "rsa",
                    "subjectPublicKeyRef": "key",
                },
            ),
            _asset(
                "key",
                "key of shop.test",
                "related-crypto-material",
                "relatedCryptoMaterialProperties",
                {"type": "public-key", "size": 2048, "algorithmRef": "rsa"},
            ),
            _asset(
                "tls",
                "TLS of the shop",
                "protocol",
                "protocolProperties",
                {
                    "type": "tls",
                    "version": "1.3",
                    "cipherSuites": [{"name": "TLS_AES_256_GCM_SHA384", "algorithms": ["aes", "x25519"]}],
                },
            ),
        ],
        "dependencies": [
            {"ref": "shop", "dependsOn": ["database", "tls-library", "certificate"]},
            {"ref": "database", "dependsOn": ["aes", "sha1"]},
            {"ref": "tls-library", "provides": ["tls"]},
        ],
    } | changes
