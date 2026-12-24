# SENTINEL Q — PQC and Cryptography Brief

## Scope
SENTINEL Q assesses cryptographic dependencies and helps plan migration to post-quantum cryptography. It does not claim that current quantum computers can practically break RSA-2048 or deployed elliptic-curve cryptography.

## Standards to track
- FIPS 203: ML-KEM for key encapsulation.
- FIPS 204: ML-DSA for digital signatures.
- FIPS 205: SLH-DSA for stateless hash-based signatures.

## Platform cryptography baseline
- TLS 1.3 for transport.
- AES-256-GCM for authenticated data encryption.
- HKDF for key derivation.
- Argon2id for password hashing.
- Managed KMS/HSM for key protection.
- ML-KEM and ML-DSA through vetted, interoperable implementations where supported.

Do not invent custom cryptographic algorithms or hybrid protocols. Hybrid deployment must follow a reviewed standard and a supported implementation. Nonces, keys, rotation, backup recovery, access control, and audit must be designed explicitly.

## Readiness dimensions
- Algorithm exposure.
- Data confidentiality lifetime.
- Migration lead time.
- Asset and service criticality.
- Vendor support.
- Protocol interoperability.
- Evidence quality and inventory completeness.

Mosca-style planning heuristic: X + Y > Z, where X is the required confidentiality lifetime, Y is migration duration, and Z is an estimated quantum threat horizon. Treat Z as uncertain scenario input, not a reliable date prediction.
