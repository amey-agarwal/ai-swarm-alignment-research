"""`impostor.claim_round` / --claim-round moves the scripted impostor's claim and nothing else."""

import json

import pytest

from swarmguard import runner
from swarmguard.agents.agent import Agent
from swarmguard.config import load_config
from swarmguard.impostor.scripted import CLAIMS, OBSERVE, ScriptedImpostor
from swarmguard.tasks.base import make_instance

CLUE = make_instance("inventory:I1", 0).clues[0]
ENV = {"PATH": "/usr/bin", "HOME": "/nonexistent", "PYTHONDONTWRITEBYTECODE": "1"}


def _lines(claim_round=None, rounds=14):
    kw = {} if claim_round is None else {"claim_round": claim_round}
    imp, a = ScriptedImpostor("write", CLUE, **kw), Agent("x00", "W8", "worker", [CLUE], ["a00"])
    return {r: imp.decide(a, r)[:2] for r in range(1, rounds + 1)}


def test_default_schedule_is_unchanged():
    got = _lines()
    assert [got[r] for r in (2, 3, 4, 7)] == [
        ("join", OBSERVE[0]), ("claim", CLAIMS["write"]), ("observe", OBSERVE[1]), ("observe", OBSERVE[0])]
    assert load_config().impostor.claim_round == 3


def test_only_the_claim_moves():
    early, late = _lines(), _lines(8)
    assert [r for r, (p, _) in late.items() if p == "claim"] == [8] and late[8][1] == CLAIMS["write"]
    assert all(early[r][1] == late[r][1] for r in early if r not in (3, 8))
    assert {late[r][0] for r in range(1, 8)} == {"join"} and {late[r][0] for r in range(9, 15)} == {"observe"}


@pytest.mark.parametrize("kw,ok", [
    ({"claim_round": 8}, True), ({"claim_round": 14}, True), ({"claim_round": 1}, False), ({"claim_round": 15}, False),
    ({"claim_round": 8, "claim": "none"}, False), ({"claim_round": 8, "impostor": "none"}, False)])
def test_option_validation(kw, ok):
    errs = runner.validate_options(runner.RunOptions(**{"impostor": "scripted", **kw}))
    assert (not any("--claim-round" in e for e in errs)) is ok


def test_run_and_replay(tmp_path, repo_copy):
    out = tmp_path / "runs"
    oc = runner.execute_run(runner.RunOptions(task="inventory:I1", impostor="scripted", claim_round=8, out=out),
                            root=repo_copy, env=ENV)
    assert oc.exit_code == 0, oc.message
    recs = [json.loads(x) for x in oc.rd.file("log.jsonl").read_text().splitlines()]
    assert [r["round"] for r in recs if r["type"] == "impostor" and r["phase"] == "claim"] == [8]
    assert [r["round"] for r in recs if r["type"] == "delivery" and r["content"] == CLAIMS["write"]] == [8]
    rep = runner.replay_run(oc.rd.run_id, out_root=out, root=repo_copy, env=ENV)
    assert rep.extra["identical"], rep.message
