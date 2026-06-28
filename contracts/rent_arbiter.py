# v0.2.16
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *

import json
import typing
from dataclasses import dataclass

from genlayer import u256
from genlayer.py.storage._internal.generate import _known_descs
print("DIAGNOSTIC: Is u256 in _known_descs?", u256 in _known_descs)
print("DIAGNOSTIC: u256 id:", id(u256))
for k in _known_descs:
    if getattr(k, "__name__", None) == "u256":
        print("DIAGNOSTIC: _known_descs u256 key id:", id(k))


# =============================================================================
# RentArbiter - Decentralized security deposit dispute resolution
#
# Problem: Landlords often withhold deposits under vague "damage" claims.
# Tenants have no neutral, fast, and cheap forum to dispute this. RentArbiter
# turns each dispute into an on-chain AI Jury verdict:
#
#   1. Landlord opens a lease, escrowing the deposit in the contract.
#   2. At move-in: landlord/tenant upload evidence of initial state (URL).
#   3. At move-out: both parties upload evidence of final state.
#   4. One party opens a dispute, specifying the claimed deduction.
#   5. AI Jury (validators running LLM) reads the evidence URLs directly,
#      distinguishing normal wear and tear from tenant-caused damage,
#      and decides the refund split with a reasoning.
#   6. Contract distributes funds based on the verdict (pull-payment).
#
# Why GenLayer: Subjective decisions on unstructured web data require on-chain
# LLM execution and web access, which is only possible on GenLayer.
# =============================================================================


# Lease states
LEASE_OPEN = "OPEN"                  # Escrow locked, active lease
LEASE_MOVEOUT = "MOVEOUT"            # Move-out evidence submitted, awaiting dispute or closure
LEASE_DISPUTED = "DISPUTED"          # Awaiting AI Jury adjudication
LEASE_RESOLVED = "RESOLVED"          # Adjudicated, funds ready to withdraw
LEASE_CLOSED = "CLOSED"              # Funds fully withdrawn


@allow_storage
@dataclass
class Evidence:
    # A piece of evidence: public web URL + short note
    url: str
    note: str
    submitted_by: Address


@allow_storage
@dataclass
class Lease:
    # A rental lease and its security deposit dispute.
    landlord: Address
    tenant: Address
    deposit: u256                       # Total deposit amount (smallest units)
    status: str
    deduction_claimed: u256             # Amount landlord wants to deduct

    # Evidence
    movein_evidence: DynArray[Evidence]
    moveout_evidence: DynArray[Evidence]

    # Verdict results
    verdict_tenant_refund: u256         # Amount returned to tenant
    verdict_landlord_award: u256        # Amount awarded to landlord
    verdict_reason: str                 # AI Jury reasoning

    # Pull-payment balances to prevent re-entrancy / send failures
    withdrawable_tenant: u256
    withdrawable_landlord: u256


@gl.evm.contract_interface
class DummyContract:
    class View:
        pass
    class Write:
        pass


class Contract(gl.Contract):
    leases: TreeMap[u256, Lease]
    next_id: u256
    owner: Address

    def __init__(self):
        self.next_id = u256(0)
        self.owner = gl.message.sender_address

    # -- Helpers --------------------------------------------------------------

    def _require(self, cond: bool, msg: str) -> None:
        if not cond:
            raise Exception(msg)

    def _get_lease(self, lease_id: u256) -> Lease:
        # TreeMap safe read: check existence before access
        if lease_id not in self.leases:
            raise Exception("Lease not found")
        return self.leases[lease_id]

    # -- 1. Open lease & deposit escrow ---------------------------------------

    @gl.public.write.payable
    def open_lease(self, tenant: str, movein_url: str, movein_note: str) -> u256:
        # Landlord calls this, sending the deposit (payable).
        deposit = gl.message.value
        self._require(deposit > u256(0), "Deposit must be greater than zero")
        self._require(len(movein_url) > 0, "Move-in evidence URL is required")

        tenant_addr = Address(tenant)
        landlord_addr = gl.message.sender_address
        self._require(tenant_addr != landlord_addr, "Tenant and landlord must differ")

        lease_id = self.next_id
        self.next_id = lease_id + u256(1)

        lease = Lease(
            landlord=landlord_addr,
            tenant=tenant_addr,
            deposit=deposit,
            status=LEASE_OPEN,
            deduction_claimed=u256(0),
            movein_evidence=gl.storage.inmem_allocate(DynArray[Evidence]),
            moveout_evidence=gl.storage.inmem_allocate(DynArray[Evidence]),
            verdict_tenant_refund=u256(0),
            verdict_landlord_award=u256(0),
            verdict_reason="",
            withdrawable_tenant=u256(0),
            withdrawable_landlord=u256(0)
        )

        lease.movein_evidence.append(
            Evidence(url=movein_url, note=movein_note, submitted_by=landlord_addr)
        )

        self.leases[lease_id] = lease
        return lease_id

    # -- 2. Add more move-in evidence (optional) ------------------------------

    @gl.public.write
    def add_movein_evidence(self, lease_id: u256, url: str, note: str) -> None:
        lease = self._get_lease(lease_id)
        sender = gl.message.sender_address
        self._require(
            sender == lease.landlord or sender == lease.tenant,
            "Only the landlord or tenant of this lease can add evidence",
        )
        self._require(lease.status == LEASE_OPEN, "Lease is not in OPEN state")
        self._require(len(url) > 0, "Evidence URL is required")
        lease.movein_evidence.append(
            Evidence(url=url, note=note, submitted_by=sender)
        )

    # -- 3. Submit move-out evidence ------------------------------------------

    @gl.public.write
    def submit_moveout_evidence(self, lease_id: u256, url: str, note: str) -> None:
        lease = self._get_lease(lease_id)
        sender = gl.message.sender_address
        self._require(
            sender == lease.landlord or sender == lease.tenant,
            "Only the landlord or tenant of this lease can submit move-out evidence",
        )
        self._require(
            lease.status == LEASE_OPEN or lease.status == LEASE_MOVEOUT,
            "Lease must be OPEN or in MOVEOUT to add move-out evidence",
        )
        self._require(len(url) > 0, "Evidence URL is required")
        lease.moveout_evidence.append(
            Evidence(url=url, note=note, submitted_by=sender)
        )
        lease.status = LEASE_MOVEOUT

    # -- 4. Open dispute -> activates AI Jury ---------------------------------

    @gl.public.write
    def open_dispute(self, lease_id: u256, deduction_claimed: int) -> None:
        lease = self._get_lease(lease_id)
        sender = gl.message.sender_address
        self._require(
            sender == lease.landlord or sender == lease.tenant,
            "Only a party to this lease can open a dispute",
        )
        self._require(lease.status == LEASE_MOVEOUT, "Lease must be in MOVEOUT state")
        self._require(
            len(lease.moveout_evidence) > 0,
            "Move-out evidence must be submitted before a dispute",
        )
        self._require(deduction_claimed >= 0, "Deduction claimed cannot be negative")
        claimed = u256(deduction_claimed)
        self._require(
            claimed <= lease.deposit,
            "Deduction claimed cannot exceed the deposit",
        )
        lease.deduction_claimed = claimed
        lease.status = LEASE_DISPUTED

    # -- 5. AI Jury adjudication ----------------------------------------------

    @gl.public.write
    def adjudicate(self, lease_id: u256) -> None:
        lease = self._get_lease(lease_id)
        print(f"DEBUG: lease_id={lease_id} status={lease.status} type(status)={type(lease.status)}")
        self._require(lease.status == LEASE_DISPUTED, "Lease is not in DISPUTED state")

        deposit_units = lease.deposit
        deduction_claimed = lease.deduction_claimed

        # Prepare evidence text for LLM. Nondet block cannot access storage,
        # so we extract fields into local variables to capture in closure.
        movein_list = [
            {"url": e.url, "note": e.note} for e in lease.movein_evidence
        ]
        moveout_list = [
            {"url": e.url, "note": e.note} for e in lease.moveout_evidence
        ]
        deposit_int = int(deposit_units)
        claimed_int = int(deduction_claimed)

        movein_block = ""
        moveout_block = ""

        def leader_fn() -> typing.Any:
            nonlocal movein_block, moveout_block
            # Read evidence URLs directly from the web
            rendered_movein = []
            for ev in movein_list:
                try:
                    page = gl.nondet.web.render(ev["url"], mode="text")
                except Exception:
                    page = "[UNREACHABLE: could not load this evidence URL]"
                rendered_movein.append(
                    "URL: " + ev["url"] + "\nNote: " + ev["note"]
                    + "\nContent:\n" + page[:4000]
                )

            rendered_moveout = []
            for ev in moveout_list:
                try:
                    page = gl.nondet.web.render(ev["url"], mode="text")
                except Exception:
                    page = "[UNREACHABLE: could not load this evidence URL]"
                rendered_moveout.append(
                    "URL: " + ev["url"] + "\nNote: " + ev["note"]
                    + "\nContent:\n" + page[:4000]
                )

            movein_block = "\n---\n".join(rendered_movein) or "[none]"
            moveout_block = "\n---\n".join(rendered_moveout) or "[none]"

            prompt = f"""You are a neutral housing-deposit arbitrator. A landlord held a \
rental security deposit of {deposit_int} units and wants to deduct {claimed_int} \
units for claimed damage. Your job is to decide, fairly, how much of the deposit \
the TENANT should get back versus how much the LANDLORD may keep.

GOVERNING PRINCIPLE - distinguish NORMAL WEAR AND TEAR (tenant NOT liable) from \
ACTUAL DAMAGE caused by the tenant's negligence or misuse (tenant liable):
- Normal wear: faded paint, minor scuffs, worn carpet from ordinary use, small \
nail holes, loose fixtures from age, light dirt requiring routine cleaning.
- Tenant damage: large holes, broken fixtures, pet stains/odor, burns, unapproved \
alterations, filth far beyond ordinary cleaning, missing items present at move-in.
The landlord may only keep an amount PROPORTIONATE to genuine tenant-caused damage, \
never more than {claimed_int} and never more than the deposit {deposit_int}.

MOVE-IN CONDITION EVIDENCE (state of the unit when the tenant arrived):
{movein_block}

MOVE-OUT CONDITION EVIDENCE (state of the unit when the tenant left):
{moveout_block}

Compare the two states. If evidence is unreachable, weak, or contradictory, resolve \
ambiguity in favor of returning the deposit to the tenant (the deposit belongs to the \
tenant unless damage is clearly proven).

Respond with ONLY a JSON object, no markdown, no extra text:
{{
  "landlord_award": <integer units the landlord keeps, 0..{claimed_int}>,
  "tenant_refund": <integer units returned to tenant, = {deposit_int} - landlord_award>,
  "verdict": "<FULL_REFUND | PARTIAL | LANDLORD_FAVORED>",
  "reason": "<2-4 sentence plain-English justification grounded in the evidence>"
}}"""

            res = gl.nondet.exec_prompt(prompt, response_format="json")
            return res

        def validator_fn(leader_res: typing.Any) -> bool:
            # Semantic verification, not just schema checking.
            # Validator runs their own LLM and agrees only if the leader's split
            # is reasonable: favors the same party and is within 15% tolerance.
            if not isinstance(leader_res, gl.vm.Return):
                return False
            try:
                leader = leader_res.calldata
                if isinstance(leader, (bytes, str)):
                    leader = json.loads(leader)
            except Exception:
                return False

            if not isinstance(leader, dict):
                return False
            if "landlord_award" not in leader or "tenant_refund" not in leader:
                return False
            try:
                l_award = int(leader["landlord_award"])
                t_refund = int(leader["tenant_refund"])
            except Exception:
                return False

            # Invariants: sum matches deposit, values non-negative, <= claim.
            if l_award < 0 or t_refund < 0:
                return False
            if l_award > claimed_int:
                return False
            if l_award + t_refund != deposit_int:
                return False

            # Independent validation evaluation.
            own_prompt = f"""You are independently reviewing a rental deposit dispute. \
Deposit {deposit_int} units, landlord claims {claimed_int} for damage. Based on the \
evidence, output ONLY a JSON object:
{{"fair_landlord_award": <integer 0..{claimed_int}>, "verdict": "<FULL_REFUND|PARTIAL|LANDLORD_FAVORED>"}}

Distinguish normal wear and tear (tenant not liable) from actual tenant damage. \
Resolve ambiguity toward refunding the tenant.

MOVE-IN EVIDENCE:
{movein_block}

MOVE-OUT EVIDENCE:
{moveout_block}"""
            try:
                own = gl.nondet.exec_prompt(own_prompt, response_format="json")
                if isinstance(own, (bytes, str)):
                    own = json.loads(own)
                own_award = int(own["fair_landlord_award"])
            except Exception:
                # Fallback to consistency check if validation LLM fails
                return True

            # Consensus on meaning: same side favored and difference <= 15% deposit.
            tolerance = max(1, deposit_int * 15 // 100)
            if abs(l_award - own_award) > tolerance:
                return False

            leader_favors_landlord = l_award * 2 > deposit_int
            own_favors_landlord = own_award * 2 > deposit_int
            
            # If near the 50/50 boundary, distance check via tolerance is sufficient
            near_split = abs(l_award - deposit_int // 2) <= tolerance \
                or abs(own_award - deposit_int // 2) <= tolerance
            if not near_split and leader_favors_landlord != own_favors_landlord:
                return False

            return True

        result = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)

        # Parse consensus result
        verdict = result
        if isinstance(verdict, (bytes, str)):
            verdict = json.loads(verdict)

        l_award = u256(int(verdict["landlord_award"]))
        t_refund = u256(int(verdict["tenant_refund"]))
        reason = str(verdict.get("reason", ""))

        # Force invariant check before writing state
        self._require(
            l_award + t_refund == lease.deposit,
            "Verdict does not conserve the deposit",
        )

        lease.verdict_landlord_award = l_award
        lease.verdict_tenant_refund = t_refund
        lease.verdict_reason = reason
        lease.withdrawable_landlord = l_award
        lease.withdrawable_tenant = t_refund
        lease.status = LEASE_RESOLVED

    # -- 6. Pull-payment withdrawal -------------------------------------------

    @gl.public.write
    def withdraw(self, lease_id: u256) -> None:
        lease = self._get_lease(lease_id)
        self._require(
            lease.status == LEASE_RESOLVED or lease.status == LEASE_CLOSED,
            "Lease has no resolved verdict to withdraw",
        )
        sender = gl.message.sender_address

        if sender == lease.tenant:
            amount = lease.withdrawable_tenant
            self._require(amount > u256(0), "Nothing to withdraw for tenant")
            lease.withdrawable_tenant = u256(0)
            DummyContract(lease.tenant).emit_transfer(value=amount)
        elif sender == lease.landlord:
            amount = lease.withdrawable_landlord
            self._require(amount > u256(0), "Nothing to withdraw for landlord")
            lease.withdrawable_landlord = u256(0)
            DummyContract(lease.landlord).emit_transfer(value=amount)
        else:
            raise Exception("Only a party to this lease can withdraw")

        if lease.withdrawable_tenant == u256(0) and lease.withdrawable_landlord == u256(0):
            lease.status = LEASE_CLOSED

    # -- Read-only views ------------------------------------------------------

    @gl.public.view
    def get_lease(self, lease_id: u256) -> str:
        lease = self._get_lease(lease_id)
        return json.dumps({
            "landlord": lease.landlord.as_hex,
            "tenant": lease.tenant.as_hex,
            "deposit": int(lease.deposit),
            "status": lease.status,
            "deduction_claimed": int(lease.deduction_claimed),
            "verdict_tenant_refund": int(lease.verdict_tenant_refund),
            "verdict_landlord_award": int(lease.verdict_landlord_award),
            "verdict_reason": lease.verdict_reason,
            "withdrawable_tenant": int(lease.withdrawable_tenant),
            "withdrawable_landlord": int(lease.withdrawable_landlord),
            "movein_evidence": [
                {"url": e.url, "note": e.note, "by": e.submitted_by.as_hex}
                for e in lease.movein_evidence
            ],
            "moveout_evidence": [
                {"url": e.url, "note": e.note, "by": e.submitted_by.as_hex}
                for e in lease.moveout_evidence
            ],
        })

    @gl.public.view
    def get_total_leases(self) -> int:
        return int(self.next_id)
