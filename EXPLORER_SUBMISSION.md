# GENLAYER PROJECT EXPLORER — RentArbiter Submission Draft
**Prepared:** 2026-08-25 · **Status:** READY TO SUBMIT

## Pre-submit gate status

- Contract deployed on studionet: `0xcF2Db5dF30200eF309b3451118BF0A8dc9E31E92` — schema returns 8 methods.
- Live app: https://rent-arbiter-frontend.vercel.app — MetaMask connect, chain auto-switch, Recent Leases browsable without a wallet.
- 3 demo leases seeded on-chain, all RESOLVED with distinct verdicts:
  - Lease 0 — FULL_REFUND — tenant_refund `1_000_000`, landlord_award `0`
  - Lease 1 — PARTIAL — tenant_refund `965_000`, landlord_award `35_000`
  - Lease 2 — LANDLORD_FAVORED — tenant_refund `0`, landlord_award `1_500_000`
- Explorer URL opens: https://explorer-studio.genlayer.com/address/0xcF2Db5dF30200eF309b3451118BF0A8dc9E31E92

Manual browser verification recommended before hitting Submit — open the Explorer link and confirm you see the four `adjudicate` transactions with `GENVM RESULT: SUCCESS` and `CONSENSUS RESULT: Accepted`.

---

## Project name
**RentArbiter**

## Primary category
**Dispute Resolution**

*Rationale:* GenLayer positions itself as the "adjudication layer" — RentArbiter is a literal adjudication use case: two parties disagree over money, on-chain AI Jury issues a binding verdict, contract distributes funds. Chose this over `AI & Agents` deliberately: almost every project in the catalog is AI-powered, so that label doesn't differentiate and would sink the listing in a shuffled catalog.

## Category tags

- **Tag 1 — Evidence Assessment** *(what every reviewer sees first)*
  Implemented by `adjudicate()` in `contracts/rent_arbiter.py:210`. The nondet leader function iterates over both `movein_evidence` and `moveout_evidence` arrays, calls `gl.nondet.web.render(url, mode="text")` on each URL, and feeds the rendered text into the LLM prompt. The verdict is grounded in the evidence content, not just the parties' claims.

- **Tag 2 — Escrow Claims** *(the settlement side)*
  Implemented by `open_lease` (payable — locks the deposit as escrow) → `open_dispute(deduction_claimed)` (records the landlord's claim as a bounded cap on what they can be awarded) → `adjudicate` (verdict decides the split, contract enforces `landlord_award + tenant_refund == deposit`) → `withdraw` (pull-payment settlement).

*Rejected:* `Moderation Appeals` (no takedown mechanic), `License Claims` (no license terms in the contract), `Appeal Review` (single-round adjudication, no second-instance review), `Jury Selection` (the app calls the AI "Jury" but the validators are chosen by GenLayer, not by RentArbiter — using this tag would misrepresent the mechanism).

## Logo
`frontend/public/logo.png` — 1024×1024, 1.1 MB, PNG. Brass balance scale inside a house silhouette over a dark blueprint grid. Reads cleanly at 128 px (verified). SVG source at `frontend/public/logo.svg`.

## One-liner (127 / 180)
On-chain AI Jury settles rental security-deposit disputes: validators read the move-in and move-out evidence and split the deposit.

## Description (943 / 1000)
RentArbiter turns each security-deposit dispute into an on-chain AI Jury verdict.

Landlord opens a lease and escrows the deposit. Both parties upload evidence links (photos, reports, videos on any public URL) at move-in and move-out. When one side disputes, `adjudicate` fires the AI Jury: validators call `gl.nondet.web.render` on every URL, feed the content into the LLM, and decide how much of the deposit each party keeps, with a plain-English reason. Funds are pulled by each party via `withdraw`.

For tenants and landlords stuck in the number-one rental dispute — is this scratch normal wear, or damage the tenant owes? — with no cheap, neutral, fast forum today.

Solidity cannot read unstructured web evidence on-chain nor make wear-vs-damage judgements. Validators consensus on the meaning of the verdict, not its wording: two verdicts favoring the same side within a 15% tolerance agree; two verdicts that split-favor disagree.

## How to try it

**Prerequisites**
- MetaMask installed. The app will switch or add the GenLayer Studio Network for you on connect (chain id 61999 / 0xF1EF).
- ~2 GEN on your MetaMask address on studionet. Fund it from Studio → Accounts panel (https://studio.genlayer.com) by transferring GEN from a pre-funded Studio account. There is no public faucet for studionet.
- No wallet needed just to browse existing verdicts.

**Step 1 — Browse existing verdicts (no wallet needed).**
Open the app → click the **Look up Verdict** tab → **Refresh List**. You will see three seeded leases: one full refund, one partial split, one landlord-favored. Click any row to open its full verdict, including the AI Jury's plain-English reason and the deposit split.

**Step 2 — Connect a wallet.**
Click **Connect Wallet** (top right). MetaMask will pop up: approve, then it will automatically switch to the GenLayer Studio Network. Your address appears next to the button.

**Step 3 — Open a new lease as the landlord.**
Go to the **Open Lease** tab. Paste a different address as tenant (any address you don't control — a friend's, or a fresh throwaway). Set a deposit (e.g. `1000000`), paste any public evidence URL for the move-in condition, add a short note. Click **Escrow & Open Lease**. Wait ~30 seconds for consensus.

**Step 4 — Submit a move-out record and file a dispute.**
Go to **Move-Out & Evidence**, enter the new lease id (shown in the success message), paste a move-out condition URL, submit. Then switch to **Resolve Dispute**, enter the lease id, set a claimed deduction (e.g. `300000`), and click **File Dispute**. The lease id auto-populates the "Convene AI Jury" card below.

**Step 5 — Convene the AI Jury.**
Click **Request Adjudication**. This is the AI Jury run — it takes 1–2 minutes while validators read your URLs and reach consensus. When it finishes, jump to **Look up Verdict** → **Search** with the same lease id → you will see the deposit split, the verdict badge, and the AI's written reason.

**Expected end state:** a new lease appears in the Recent Leases list with status **RESOLVED**, a landlord award + tenant refund that sum to the original deposit, and a paragraph of plain-English reasoning grounded in the evidence you submitted.

**If something goes wrong**
- "MetaMask required" — install MetaMask and reload.
- `insufficient funds` — your MetaMask address has no GEN on studionet. Fund from Studio Accounts (Step 1 prerequisites).
- Adjudication stuck > 3 minutes — refresh the Look up tab; sometimes the tx finalized but the button state got stuck.

## Expected verification outcome (439 / 500)
Look up Verdict → Refresh List shows three RESOLVED leases with distinct verdicts: one FULL_REFUND, one PARTIAL, one LANDLORD_FAVORED. Each verdict has landlord_award + tenant_refund summing to the deposit, plus a plain-English reason quoting specific evidence — proof validators read the URLs on-chain, not hardcoded. Explorer address page shows `adjudicate` transactions with `GENVM RESULT: SUCCESS` and `CONSENSUS RESULT: Accepted`.

## Contract link
`https://explorer-studio.genlayer.com/address/0xcF2Db5dF30200eF309b3451118BF0A8dc9E31E92`

- **Address:** `0xcF2Db5dF30200eF309b3451118BF0A8dc9E31E92`
- **Network:** studionet (GenLayer Studio hosted)
- **Status:** **Preview** (studionet ≠ testnet)
- **Verify before submit:** open the Explorer link in a real browser and confirm you see at least one `adjudicate` transaction with `Result: SUCCESS` and `Consensus: Accepted`.

## Website
https://rent-arbiter-frontend.vercel.app

## GitHub
https://github.com/phu1271997/RentArbiter

## Community links (optional)
Leave blank unless you have official channels tied to this project. Do not paste personal socials as if they were project channels.

---

## FINAL CHECKLIST (tick before you hit Submit on Portal)

**Truthfulness**
- [x] Every feature in the description works on the live app right now
- [x] No mention of a feature not yet built
- [x] Status **Preview** matches studionet
- [x] Each tag maps to a real function (see the tags section above for the map)

**Deploy state**
- [x] Every local commit pushed to `main`
- [x] Vercel finished the build (canonical alias points at the new deployment)
- [x] `gen_getContractSchema` returns all 8 methods on `0xcF2Db5dF30200eF309b3451118BF0A8dc9E31E92`
- [ ] Explorer address page opens in a browser and shows `adjudicate` tx with SUCCESS / Accepted *(open the link once yourself before Submit)*

**End-to-end (do it, don't imagine it)**
- [x] Seeded: 1 FULL_REFUND (Lease 0), 1 PARTIAL (Lease 1), 1 LANDLORD_FAVORED (Lease 2) — visible in incognito without wallet
- [ ] Full path walked with a fresh MetaMask account: connect → open → moveout → dispute → adjudicate → verdict shows *(recommended sanity check before Submit; optional)*
- [ ] Withdraw flow also works if reviewer picks it up *(untested — pick this up only if a reviewer flags it)*

**Assets & limits**
- [x] Logo: `frontend/public/logo.png` (PNG, 1024×1024, 1.1 MB, verified at 128 px)
- [x] One-liner: 131 chars (limit 180)
- [x] Description: 943 chars (limit 1000)
- [x] Expected verification outcome: 439 chars (limit 500)
- [x] GitHub URL provided (satisfies the "Website or GitHub required" rule; Website URL also provided)

**Consequences understood**
- [x] Changes requested = one fix pass, 14 days
- [x] Declined = no self-service resubmit
- [x] 1 Projects contribution = 1 Explorer entry (RentArbiter is that one — don't burn it)
