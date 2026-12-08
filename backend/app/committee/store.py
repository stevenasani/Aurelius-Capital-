"""Persistenza del comitato in DB — AURELIUS CAPITAL (Fase 4, §13).

The in-memory :class:`Committee` gains a durable form: every
proposal (with its votes, vetoes and risk authorisation) is saved to
the ``committee_proposal`` / ``committee_vote_record`` tables, and
:func:`load_committee` rebuilds an identical ``Committee`` from them.
Votes are stored twice — once as JSON on the proposal (snapshot) and
once as one row per vote — so a single-vote audit is a plain query.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.app.committee import Committee, Member, Proposal, VoteRecord
from backend.app.core.db import get_engine, init_db
from backend.app.core.models import CommitteeProposal, CommitteeVoteRecord


def _proposal_to_row(proposal: Proposal) -> dict:
    votes = [
        {
            "member": v.member,
            "role": v.role,
            "vote": v.vote,
            "rationale": v.rationale,
            "evidence": list(v.evidence),
            "cast_at_utc": v.cast_at_utc.isoformat(),
        }
        for v in proposal.votes.values()
    ]
    return {
        "proposal_id": proposal.proposal_id,
        "title": proposal.title,
        "symbol": proposal.symbol,
        "direction": proposal.direction,
        "payload_json": dict(proposal.payload),
        "state": proposal.state,
        "votes_json": votes,
        "vetoes_json": dict(proposal.vetoes),
        "risk_authorized": 1 if proposal.risk_authorized else 0,
        "risk_reason": proposal.risk_reason,
    }


def save_committee(committee: Committee, db_url: str | None = None) -> int:
    """Persist all proposals of ``committee``. Returns rows written."""
    engine = init_db(db_url)
    count = 0
    with Session(engine) as session:
        for proposal in committee.proposals.values():
            row = session.query(CommitteeProposal).filter_by(
                proposal_id=proposal.proposal_id
            ).first()
            data = _proposal_to_row(proposal)
            if row is None:
                row = CommitteeProposal(**data)
                session.add(row)
            else:
                for key, value in data.items():
                    setattr(row, key, value)
            session.query(CommitteeVoteRecord).filter_by(
                proposal_id=proposal.proposal_id
            ).delete()
            for vote in data["votes_json"]:
                session.add(
                    CommitteeVoteRecord(
                        proposal_id=proposal.proposal_id,
                        member=vote["member"],
                        role=vote["role"],
                        vote=vote["vote"],
                        rationale=vote["rationale"],
                        evidence_json=list(vote["evidence"]),
                    )
                )
            count += 1
        session.commit()
    return count


def load_committee(db_url: str | None = None) -> Committee:
    """Rebuild a Committee from the DB (empty committee if no rows)."""
    engine = get_engine(db_url)
    init_db(db_url)
    committee = Committee()
    with Session(engine) as session:
        rows = (
            session.query(CommitteeProposal)
            .order_by(CommitteeProposal.created_at)
            .all()
        )
        for row in rows:
            proposal = Proposal(
                proposal_id=row.proposal_id,
                title=row.title or "",
                symbol=row.symbol or "",
                direction=row.direction or "LONG",
                payload=dict(row.payload_json or {}),
                state=row.state or "PROPOSED",
                risk_authorized=bool(row.risk_authorized),
                risk_reason=row.risk_reason,
            )
            proposal.vetoes = dict(row.vetoes_json or {})
            for vote in row.votes_json or []:
                cast_at = vote.get("cast_at_utc")
                try:
                    cast_dt = (
                        datetime.fromisoformat(cast_at)
                        if cast_at
                        else datetime.now(timezone.utc)
                    )
                except ValueError:
                    cast_dt = datetime.now(timezone.utc)
                proposal.votes[vote["member"]] = VoteRecord(
                    member=vote["member"],
                    role=vote.get("role", ""),
                    vote=vote["vote"],
                    rationale=vote.get("rationale"),
                    evidence=list(vote.get("evidence") or []),
                    cast_at_utc=cast_dt,
                )
            committee.proposals[proposal.proposal_id] = proposal
    return committee


def list_proposal_ids(db_url: str | None = None) -> list[str]:
    """Proposal ids currently persisted, in creation order."""
    engine = get_engine(db_url)
    init_db(db_url)
    with Session(engine) as session:
        rows = (
            session.query(CommitteeProposal.proposal_id)
            .order_by(CommitteeProposal.created_at)
            .all()
        )
        return [r[0] for r in rows]
