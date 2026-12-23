# RPKI — a declared authorization state, rechecked offline

**Status: LIVE vertical scenario (2026-12-22) · DOMAIN 6 · ROUTING ORIGIN.** This README is the current self-description of the repository. The early Aicent Stack design narrative (2026-04/05) is frozen verbatim in [`archive/frozen-genesis.md`](archive/frozen-genesis.md) and the original source, manifests and notes remain under [`archive/`](archive/); nothing in the archive is claimed today and nothing in it will be rewritten.

RPKI is a LIVE demonstration sample on the horizontal two-pillar base: a root-authorized `rpki/*` scoped key seals a declared route-origin authorization state — valid, invalid or not found — together with the ROA object it depends on. Any reader recomputes the record from public bytes, offline, without calling the issuer.

## The horizontal base

The active line of this organization is the **RTTP & IQA two-pillar protocol**: **RTTP — Resonant Time Transfer Protocol (`rttp://`)** derives an address and states an intent (IANA "URI Schemes" registry, Provisional, **CRI 27**); **IQA — Identity Quality Assurance (`iqa://`)** carries offline-verifiable standing (IANA "URI Schemes" registry, Provisional, **CRI 28**). `rttp` resolves where & when; `iqa` states whether — and where the two agree, action begins. The combined specification is [`draft-li-rttp-iqa-addressing-04`](https://datatracker.ietf.org/doc/html/draft-li-rttp-iqa-addressing-04) (54 pp., 2026-12-20, TXT sha256 `c2df169d67bf7a0688c5fbd1a2fac852511639f33d2e52b3863536792d678992`), an Independent Submission under ISE review, not an IETF standard. Revision -03 (44 pp., 2026-11-21) remains a submitted historical snapshot; IANA status is submitted · Provisional · under review.

A vertical scenario is one `xxx/*` scoped Ed25519 key delegated by an Organ Authorization credential signed under one root epoch (`2026-12`) and one root fingerprint (`f8374788dde0036a`) from the root public key `80d93f1f86f0c5ce2d96cb6b8de758db749fcc3eaea5e6fab74b09a10507fd08`. The mechanism is generic across scenarios: canonical bytes are signed by the scoped key, and any reader recomputes the four steps from public bytes without an account, a callback, or a key directory.

## What this scenario declares

The declaration page binds five public fields into canonical bytes: `prefix (documentation range)`, `declared origin AS`, `authorization state`, `ROA object reference (sample digest)` and `declared at (UTC)`. A reader can verify that the declared state was signed inside the `rpki/*` scope and that the bytes were not altered; the seal does not adjudicate real routing.

## Public credential (scoped key)

The Organ Authorization credential for this scenario is public material under the root public key `80d93f1f86f0c5ce2d96cb6b8de758db749fcc3eaea5e6fab74b09a10507fd08` (root fingerprint `f8374788dde0036a`, root epoch `2026-12`):

| field | value |
| :-- | :-- |
| credential serial | `rpki-2026-12-24-v3-01` |
| scope | `rpki/*` |
| scoped public key | `d52806b11e3676efd638944b1ef038a0302be9de0cccafaf7931430734c64bc5` |
| scoped fingerprint | `d0c27d59ec7afe1d` |
| validity | 2026-12-24T00:00:00Z to 2027-06-24T00:00:00Z |
| seq_alloc (root-signed) | `[1, 10000]` |
| intent_template (root-signed, v:3) | `rttp://*.rpki.iqa` |
| credential JSON | [azuli.com/materials/rpki-2026-12-24-v3-01.json](https://azuli.com/materials/rpki-2026-12-24-v3-01.json) |
| public directory | [azuli.com/materials/index.json](https://azuli.com/materials/index.json) |

Each sealed record carries a monotonically increasing `seal_seq` inside the canonical signed bytes; any record outside the root-signed `seq_alloc` is refused offline, and the verifier result carries `IQA Organ Stamp (delegated)`. The private half of the scoped key stays on the signing host; this repository, the material directory and the verifier hold public bytes only. A credential authorizes a scope, never a product or a company.

## Declaration and offline verification

Declare a sample record at [https://roa.rpki.com/](https://roa.rpki.com/) and follow "Go to offline verifier" to auto-fill the offline verifier at [https://roa.rpki.com/verify](https://roa.rpki.com/verify). The verifier recomputes five steps locally for the current v:3 paired credential (credential structure v:1/v:2 receipts remain verifiable on their own four-step legacy path, never mixed):

1. The root public key verifies the Organ Authorization credential's Ed25519 signature, including root-signed `v: 3`, `seq_alloc [1, 10000]` and `intent_template rttp://*.rpki.iqa`.
2. The `rttp://` intent URI and subject gate the record: `intent_uri = rttp://<sha256(prefix|asn)[:8]>.rpki.iqa`; `ROUTE_SHARD = SHA-256(ASCII(intent.pillar.root))[0:16]` (§4.4).
3. §7 strict pairing: the `iqa://` subject is that same 16-octet `ROUTE_SHARD`, i.e. `iqa://<ROUTE_SHARD>.forge.iqa`, and a full 64-hex `canonical_digest` commits the signed bytes.
4. The scoped public key verifies the canonical record's Ed25519 signature; `seal_seq` is checked inside the root-signed `seq_alloc`.
5. Scope, scoped fingerprint, credential serial and root epoch are checked; any mismatch is a fail-closed refusal.

Any failed step is a refusal (fail closed). The five paired steps and the legacy four steps follow [draft-li-rttp-iqa-addressing-04](https://datatracker.ietf.org/doc/html/draft-li-rttp-iqa-addressing-04) §4.4, §7, §8.2.1, §8.2.2 and §6.5. Any scoped receipt can also be rechecked at the [AZULI open root verification station](https://azuli.com/verify), which is a convenience layer rather than the authority; each scene's own verifier remains canonical.

## Boundary

This is a demonstration on a sample prefix in a documentation range: not a relying party, no real ROAs are issued, and no live routing is touched. The site and repository carry no trademark mark. No entry here asserts standardization, adoption, or joint ownership.

## Repository layout

| Path | Contents |
| :-- | :-- |
| `README.md` | current LIVE scenario narrative, public credential and offline verification |
| `scenario/README.md` | scenario detail and public entry points |
| `archive/frozen-genesis.md` | the early Aicent Stack narrative, preserved verbatim and unclaimed |
| `archive/` | original source, manifests and notes from the frozen design archive |
| `runtime/` | public-side seal and offline verification program for the `rpki/*` scope (no private keys) |
| `LICENSE` | Apache-2.0 |

## Links

[roa.rpki.com](https://roa.rpki.com/) · [offline verifier](https://roa.rpki.com/verify) · [rpki.com](https://rpki.com/) · [landings](https://iqa.org/landings/)
