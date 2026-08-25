# Changelog

Follows [Semantic Versioning](https://semver.org/).

## [1.1.0] — 2026-08-25

### Changed
- Contract: switched `gl.vm.run_nondet_unsafe` → `gl.vm.run_nondet` for sandboxed validator execution, per the current SDK recommendation.
- Contract: removed diagnostic `print()` statements and internal `_known_descs` probing left over from development.
- Contract: withdraw path now uses `gl.get_contract_at(recipient).emit_transfer(value=...)` instead of a stub `@gl.evm.contract_interface` (the EVM interface pattern is not supported on Studio).
- Frontend: added `wallet_switchEthereumChain` / `wallet_addEthereumChain` on connect so MetaMask lands on studionet before the first write.
- Frontend: removed the in-browser burner-account fallback; MetaMask is now required, matching how real users will interact with the app on studionet.
- Frontend: added a public "Recent Leases" list on the Look-up tab; anyone can browse existing verdicts without connecting a wallet.
- Frontend: after filing a dispute, the Lease ID auto-fills into the Convene AI Jury card to reduce friction.
- README: rewritten in English; explicitly names the network as **GenLayer Studio Network (studionet)** and the app status as **Preview** — no more references to Bradbury testnet.

### Added
- `scripts/seed.mjs`: node script that seeds three demo leases on studionet (full refund, partial split, closed after withdrawals) so the Explorer catalog has visible on-chain state from the moment the listing goes live.
- `frontend/public/logo.png` + SVG source: brass-on-blueprint mark used on the Explorer card.

## [1.0.0] — First release

### Added
- Intelligent Contract `rent_arbiter.py`: full deposit-dispute life cycle (OPEN → MOVEOUT → DISPUTED → RESOLVED → CLOSED).
- AI Jury via `gl.vm.run_nondet_unsafe`: reads web evidence on-chain, distinguishes natural wear from tenant damage.
- `validator_fn` verifies the **meaning** of the verdict (agrees on side + 15% tolerance), not just its schema.
- Pull-payment (`withdraw`) to guard against re-entrancy and failed sends.
- Single-file frontend calling the contract for real via `genlayer-js`: 4-step user flow, consensus loading state, AI reason display.
- `tests/test_rent_arbiter.py`: happy path + edge cases + deposit-conservation invariant.
- `sanity/storage_test.py`: sanity contract to deploy first.
- Docs: README, ARCHITECTURE.md, COMMON_ERRORS.md, three demo scenarios.

### Security
- Enforces `landlord_award + tenant_refund == deposit` inside the validator and again after consensus.
- Permission checks on every write method.
- TreeMap safe read (checks existence before access).
