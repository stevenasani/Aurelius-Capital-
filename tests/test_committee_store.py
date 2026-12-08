"""Fase 4 — persistenza comitato in DB (§13)."""

from backend.app.committee import Committee
from backend.app.committee.store import (
    list_proposal_ids,
    load_committee,
    save_committee,
)


def _db_url(tmp_path):
    return f"sqlite:///{tmp_path}/committee.db"


def _voted_committee():
    committee = Committee()
    proposal = committee.submit_proposal(
        title="LONG XAUUSD test", symbol="XAUUSD", direction="LONG"
    )
    for member, vote in [
        ("CIO", "bullish"),
        ("Chief Economist", "bullish"),
        ("Gold Analyst", "strongly bullish"),
        ("Crypto Analyst", "neutral"),
        ("Chief Risk Officer", "bearish"),
    ]:
        committee.cast_vote(proposal.proposal_id, member, vote)
    committee.veto(proposal.proposal_id, "Chief Risk Officer", "daily limit")
    committee.authorize_risk(proposal.proposal_id, "Chief Risk Officer", True, "ok")
    committee.decide(proposal.proposal_id)
    return committee, proposal


def test_save_and_load_round_trip(tmp_path):
    committee, proposal = _voted_committee()
    assert save_committee(committee, _db_url(tmp_path)) == 1
    loaded = load_committee(_db_url(tmp_path))
    assert proposal.proposal_id in loaded.proposals
    reloaded = loaded.proposals[proposal.proposal_id]
    assert reloaded.state == "VETOED"  # veto beats the bullish tally
    assert reloaded.vetoes == {"Chief Risk Officer": "daily limit"}
    assert reloaded.risk_authorized is True
    assert reloaded.votes["CIO"].vote == "bullish"
    assert reloaded.votes["Gold Analyst"].vote == "strongly bullish"
    assert loaded.tally(proposal.proposal_id)["consensus"] == "bullish"
    assert loaded.is_tradable(proposal.proposal_id) is False


def test_veto_cleared_after_reload(tmp_path):
    committee, proposal = _voted_committee()
    committee.clear_veto(proposal.proposal_id, "Chief Risk Officer")
    committee.decide(proposal.proposal_id)
    save_committee(committee, _db_url(tmp_path))
    loaded = load_committee(_db_url(tmp_path))
    reloaded = loaded.proposals[proposal.proposal_id]
    assert reloaded.state == "APPROVED"
    assert loaded.is_tradable(proposal.proposal_id) is True


def test_empty_db_loads_empty_committee(tmp_path):
    loaded = load_committee(_db_url(tmp_path))
    assert loaded.proposals == {}
    assert list_proposal_ids(_db_url(tmp_path)) == []


def test_save_is_idempotent_update(tmp_path):
    committee, proposal = _voted_committee()
    url = _db_url(tmp_path)
    save_committee(committee, url)
    committee.cast_vote(proposal.proposal_id, "Statistical Auditor", "bullish")
    save_committee(committee, url)
    loaded = load_committee(url)
    assert len(loaded.proposals[proposal.proposal_id].votes) == 6
    assert list_proposal_ids(url) == [proposal.proposal_id]
