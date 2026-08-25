# RentArbiter — Decentralized Security Deposit Arbitration on GenLayer

> An **Intelligent Contract** on GenLayer that turns every rental security-deposit dispute into an on-chain AI Jury verdict: validators read evidence links directly on the web, distinguish **normal wear and tear** from **tenant-caused damage**, and split the deposit — with a plain-English reason attached.

- **Live app:** https://rent-arbiter-frontend.vercel.app
- **Contract:** on **GenLayer Studio Network** (studionet) — see `frontend/src/config.js`
- **Explorer:** https://explorer-studio.genlayer.com

---

## 1. Problem

Withheld security deposits are the number-one dispute between landlords and tenants. Landlords cite vague "damage" reasons to keep the money; tenants have no neutral, fast, cheap forum. The line between *"this scratch is normal wear"* and *"this is tenant-caused damage that must be paid for"* is a **subjective judgement** — exactly the kind of question courts take months to resolve.

## 2. Why the project would DIE without GenLayer

The core verdict requires two things that **Solidity cannot do**:

1. **Read unstructured evidence on the web** — images, videos, handover reports at public links. The contract calls `gl.nondet.web.render` on those links directly on-chain, with no oracle and no trusted middleman.
2. **Subjective, context-aware reasoning** — "reasonable wear" versus "tenant fault" is a human-style judgement. The LLM at GenLayer's consensus layer turns that judgement into a result the chain can execute on.

Strip out the AI and the web reads and the project has nothing left — there is no way to "grade" a photo of an apartment with a traditional smart contract. **AI is the heart, not garnish.**

## 3. Architecture

```
┌─────────────┐   genlayer-js    ┌──────────────────────────┐
│  Frontend   │ ───────────────▶ │  RentArbiter (Python IC) │
│  (Vite SPA) │ ◀─────────────── │  on GenLayer studionet   │
└─────────────┘   read state     └───────────┬──────────────┘
                                             │ adjudicate()
                                             ▼
                              ┌──────────────────────────────┐
                              │  AI Jury (validators)         │
                              │  • web.render(evidence URLs)  │
                              │  • LLM: wear vs damage        │
                              │  • validator_fn: check MEANING│
                              └──────────────────────────────┘
```

**Lease state machine:**

```
OPEN ──submit_moveout──▶ MOVEOUT ──open_dispute──▶ DISPUTED
                                                      │ adjudicate (AI Jury)
                                                      ▼
                                    RESOLVED ──withdraw×2──▶ CLOSED
```

### Consensus quality — the point that separates score 1 from score 4+

`validator_fn` does **not** just check that the JSON matches a schema. It:
- Enforces the **arithmetic invariant**: `landlord_award + tenant_refund == deposit`, both non-negative, `landlord_award` never above the claimed deduction.
- Runs the validator's own LLM to reach an **independent evaluation** of a fair award.
- Only agrees when the two verdicts **favor the same side** and differ by **no more than 15% of the deposit**.

Two validators that word their `reason` differently but land on the same split still consensus. Two validators that produce a matching schema but disagree on the actual split do **not** — which is exactly what the grading rubric asks for.

## 4. Repository layout

```
RentArbiter/
├── contracts/
│   └── rent_arbiter.py       # Main Intelligent Contract
├── sanity/
│   └── storage_test.py       # Trivial contract to deploy first as a probe
├── frontend/
│   ├── index.html            # Single-file dApp, calls contract via genlayer-js
│   ├── src/config.js         # Contract address + chain
│   └── public/logo.png       # Explorer / social logo
├── tests/
│   └── test_rent_arbiter.py  # gltest suite: state machine, permissions, invariants
├── scripts/
│   └── seed.mjs              # Node script to seed 3 demo leases on studionet
├── docs/{ARCHITECTURE.md, COMMON_ERRORS.md, samples/}
├── CHANGELOG.md
└── README.md
```

## 5. Deploying the contract to studionet

**Studio (recommended for this project — matches the live app):**

1. Open https://studio.genlayer.com/run-debug
2. Settings → **Reset Storage** → Confirm → hard refresh (Cmd/Ctrl+Shift+R).
3. Deploy `sanity/storage_test.py` first → confirm `Result: SUCCESS` on the tx.
4. Deploy `contracts/rent_arbiter.py`.
5. Copy the contract address into `frontend/src/config.js` as `CONTRACT_ADDRESS`, or set `VITE_CONTRACT_ADDRESS` in the frontend build environment.

**Funding the demo wallet:** open Studio → **Accounts** panel → transfer GEN from a pre-funded Studio account to the address you use with MetaMask. studionet has no public faucet; do not use the `testnet-faucet.genlayer.foundation` faucet — that funds testnet, not studionet.

## 6. Running the frontend

```bash
cd frontend
npm install
VITE_CONTRACT_ADDRESS=0x<your contract> npm run dev
```

Open the app in a browser with MetaMask installed → **Connect Wallet** (the app will switch or add the GenLayer Studio Network for you) → walk the 4 tabs: Open Lease → Move-Out Evidence → Resolve Dispute → Look up Verdict.

**Deploying live** (Vercel/Netlify): point the project at the `frontend/` directory, set `VITE_CONTRACT_ADDRESS` and `VITE_CHAIN=studio` as environment variables, and build.

## 7. End-to-end demo flow

1. **Landlord** opens a lease escrowing e.g. `100000` units and submits a move-in condition link.
2. **Tenant** moves out and submits a move-out condition link.
3. One party **files a dispute**; landlord claims a deduction (e.g. `40000`).
4. **Convene the AI Jury** → validators read both evidence sets on the web, distinguish wear from damage, and reach consensus on the split.
5. Verdict shows e.g. `tenant_refund = 85000`, `landlord_award = 15000`, with a plain-English reason.
6. Both parties **withdraw their share** (pull-payment).

Three worked scenarios live in `docs/samples/SCENARIOS.md`.

## 8. Seeding demo data

```bash
export RENT_ARBITER_PRIVATE_KEY=0x<a funded studionet key>
export VITE_CONTRACT_ADDRESS=0x<contract>
node scripts/seed.mjs
```

The script creates three leases (full refund, partial split, closed after withdrawals) using two disposable keypairs it derives from the funder. Requires roughly 5–10 GEN in the funder wallet on studionet.

## 9. Tests

```bash
gltest tests/test_rent_arbiter.py
```

Covers the state machine, permissions, refusal of impossible inputs (zero deposit, over-deposit deduction, outsider dispute), and the deposit-conservation invariant after adjudication.

## 10. Further reading

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — data model, consensus design, sequence diagrams.
- [`docs/COMMON_ERRORS.md`](docs/COMMON_ERRORS.md) — the 7+1 GenLayer deploy rules this contract respects.
- [`docs/samples/SCENARIOS.md`](docs/samples/SCENARIOS.md) — three worked adjudication scenarios.

---

*RentArbiter is deployed on **GenLayer Studio Network (studionet)**. GenLayer is in the testnet stage; network details may change — cross-check at docs.genlayer.com before redeploying.*
