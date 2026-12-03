"""Regression coverage for session_manager.record_step_checked under
concurrent auto-checks.

Root cause this covers: record_step_checked appended the step to the
participant's last TaskRun and saved the whole participant document. Two VA
events that arrive together (an external VA that finishes a task as soon as it
loads sends ``app_loaded`` and ``case_submitted`` within a few milliseconds)
fire two auto-check callbacks. Each loads the participant, appends its own step
and saves, so the later save drops the earlier step. When the dropped step is
the required one, a task in the full VA layout is never submitted and the
participant waits forever.
"""

from __future__ import annotations

import asyncio
import contextlib
import secrets

import pytest

pytestmark = pytest.mark.mongo

TASK = {
    "id": "t1",
    "type": "va_interaction",
    "task_steps": [
        {"id": "loaded", "mode": "auto", "auto_check_on": {"event_type": "app_loaded"}},
        {
            "id": "done",
            "required": True,
            "mode": "auto",
            "auto_check_on": {"event_type": "case_submitted"},
        },
    ],
}


@contextlib.asynccontextmanager
async def studio_db():
    from studio import db

    await db.connect()
    try:
        yield
    finally:
        await db.disconnect()


async def _make_running_task():
    """A running singleplayer session whose participant is on task t1."""
    from studio.models import Participant, Session, Study
    from studio.orchestrator.session_manager import _utcnow

    study = Study(
        slug=f"step-check-race-{secrets.token_hex(6)}",
        name="Step-check race test",
        mode="singleplayer",
        blocks=[{"id": "b", "tasks": [TASK]}],
    )
    await study.insert()
    session = Session(
        study_id=study.id, mode="singleplayer", status="running", current_task_index=0
    )
    await session.insert()
    participant = Participant(
        session_id=session.id,
        study_id=study.id,
        anon_id=f"p_test_{secrets.token_hex(6)}",
        status="in_session",
        task_runs=[{"task_id": "t1", "task_index": 0, "started_at": _utcnow()}],
    )
    await participant.insert()
    return session, participant


class TestConcurrentStepChecks:
    async def test_two_steps_checked_at_once_are_both_kept(self):
        async with studio_db():
            from studio.models import Participant
            from studio.orchestrator import session_manager

            session, participant = await _make_running_task()
            # Each auto-check callback loads its own copy of the participant first.
            first = await Participant.get(participant.id)
            second = await Participant.get(participant.id)
            results = await asyncio.gather(
                session_manager.record_step_checked(
                    first, session, TASK, "done", source="auto"
                ),
                session_manager.record_step_checked(
                    second, session, TASK, "loaded", source="auto"
                ),
            )

            fresh = await Participant.get(participant.id)
            assert sorted(fresh.task_runs[-1].checked_steps) == ["done", "loaded"]
            assert results == [True, True]

    async def test_a_step_checked_twice_counts_once(self):
        async with studio_db():
            from studio.models import Participant
            from studio.orchestrator import session_manager

            session, participant = await _make_running_task()
            first = await Participant.get(participant.id)
            second = await Participant.get(participant.id)
            results = await asyncio.gather(
                session_manager.record_step_checked(
                    first, session, TASK, "done", source="auto"
                ),
                session_manager.record_step_checked(
                    second, session, TASK, "done", source="auto"
                ),
            )

            fresh = await Participant.get(participant.id)
            assert fresh.task_runs[-1].checked_steps == ["done"]
            assert sorted(results) == [False, True]
