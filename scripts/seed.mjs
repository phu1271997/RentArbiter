// Seed three demo leases on studionet so the Explorer catalog has visible
// on-chain state from the moment the listing goes live.
//
// Usage:
//   export RENT_ARBITER_PRIVATE_KEY=0x<a funded studionet key>
//   export VITE_CONTRACT_ADDRESS=0x<deployed rent_arbiter contract>
//   node scripts/seed.mjs
//
// The funder key is used as LANDLORD for all three leases; three throwaway
// keypairs act as TENANTS. Each lease is driven through:
//   open_lease -> submit_moveout_evidence -> open_dispute -> adjudicate
// and left in RESOLVED state. Reviewers can then withdraw as landlord if
// they want to walk the CLOSED transition themselves.
//
// Evidence URLs point at plain-text move-in / move-out condition reports
// committed to this repo (docs/samples/evidence/*.txt) and served by
// raw.githubusercontent.com — the AI Jury reads them on-chain.
//
// Requires roughly 3.5 GEN in the funder wallet (3 × ~1 GEN deposit + gas).

import { createClient, createAccount } from "genlayer-js";
import { studionet } from "genlayer-js/chains";

const CONTRACT = process.env.VITE_CONTRACT_ADDRESS;
const PK = process.env.RENT_ARBITER_PRIVATE_KEY;
if (!CONTRACT || !PK) {
  console.error("Set VITE_CONTRACT_ADDRESS and RENT_ARBITER_PRIVATE_KEY first.");
  process.exit(1);
}

const REPO_RAW = "https://raw.githubusercontent.com/phu1271997/RentArbiter/main/docs/samples/evidence";

const funder = createAccount(PK);
const client = createClient({ chain: studionet, account: funder });
console.log("Funder / landlord:", funder.address);

const LEASES = [
  {
    name: "Full refund — apartment returned in move-in condition",
    deposit: 1_000_000n,
    claim: 300_000n,
    movein: {
      url: `${REPO_RAW}/lease0_movein.txt`,
      note: "Move-in inspection: freshly painted, refinished floors, everything clean.",
    },
    moveout: {
      url: `${REPO_RAW}/lease0_moveout.txt`,
      note: "Move-out inspection: unit returned in effectively move-in condition; only trivial wear.",
    },
  },
  {
    name: "Partial split — some real damage, mostly wear",
    deposit: 1_000_000n,
    claim: 400_000n,
    movein: {
      url: `${REPO_RAW}/lease1_movein.txt`,
      note: "Move-in: new paint, new laminate, immaculate quartz counters.",
    },
    moveout: {
      url: `${REPO_RAW}/lease1_moveout.txt`,
      note: "Move-out: one clear wall scratch, one countertop burn, one carpet stain; rest is normal wear.",
    },
  },
  {
    name: "Landlord-favored — heavy damage far beyond ordinary wear",
    deposit: 1_500_000n,
    claim: 1_500_000n,
    movein: {
      url: `${REPO_RAW}/lease2_movein.txt`,
      note: "Move-in: pristine post-renovation, brand new carpet, all appliances new.",
    },
    moveout: {
      url: `${REPO_RAW}/lease2_moveout.txt`,
      note: "Move-out: shredded wall, burnt floor, ruined carpet with pet damage, broken tiles, missing smoke detector.",
    },
  },
];

async function write(fn, args, value = 0n) {
  const hash = await client.writeContract({
    address: CONTRACT,
    functionName: fn,
    args,
    value,
  });
  const r = await client.waitForTransactionReceipt({ hash, status: "FINALIZED" });
  return { hash, receipt: r };
}

for (let i = 0; i < LEASES.length; i++) {
  const L = LEASES[i];
  const tenant = createAccount();
  console.log(`\n── Lease ${i} — ${L.name}`);
  console.log("   tenant (disposable):", tenant.address);

  console.log("   open_lease…");
  await write("open_lease", [tenant.address, L.movein.url, L.movein.note], L.deposit);

  // Read new lease id from the counter.
  const total = Number(await client.readContract({
    address: CONTRACT,
    functionName: "get_total_leases",
    args: [],
  }));
  const leaseId = total - 1;
  console.log("   → lease id:", leaseId);

  console.log("   submit_moveout_evidence…");
  await write("submit_moveout_evidence", [leaseId, L.moveout.url, L.moveout.note]);

  console.log("   open_dispute (claim:", L.claim.toString(), ")…");
  await write("open_dispute", [leaseId, Number(L.claim)]);

  console.log("   adjudicate — this triggers the AI Jury, may take a minute…");
  await write("adjudicate", [leaseId]);

  const raw = await client.readContract({
    address: CONTRACT,
    functionName: "get_lease",
    args: [leaseId],
  });
  const d = typeof raw === "string" ? JSON.parse(raw) : raw;
  console.log("   status:", d.status);
  console.log("   landlord_award:", d.verdict_landlord_award, " tenant_refund:", d.verdict_tenant_refund);
  console.log("   reason:", (d.verdict_reason || "").slice(0, 200));
}

console.log("\nDone. Open the Explorer to verify:");
console.log(`  https://explorer-studio.genlayer.com/address/${CONTRACT}`);
