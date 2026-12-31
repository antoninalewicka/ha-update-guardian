"""Tests for persistent state and soak/policy evaluation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from custom_components.ha_update_guardian.state import GuardianState, UpdateStatus


def test_soak_window_silences_until_elapsed_and_resets_on_new_version() -> None:
    """New versions soak for soak_days before becoming READY; bumps reset the timer."""
    state = GuardianState()
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    assert state.evaluate("update.trv", "1.1.0", now=t0, soak_days=3) is UpdateStatus.SOAKING
    assert state.soak_remaining("update.trv", "1.1.0", now=t0 + timedelta(days=1), soak_days=3) == (
        timedelta(days=2)
    )
    assert (
        state.evaluate("update.trv", "1.1.0", now=t0 + timedelta(days=3), soak_days=3)
        is UpdateStatus.READY
    )

    # A newer version gets its own fresh soak window.
    assert (
        state.evaluate("update.trv", "1.2.0", now=t0 + timedelta(days=3), soak_days=3)
        is UpdateStatus.SOAKING
    )
    assert state.evaluate("update.hacs", "2.0.0", now=t0, soak_days=0) is UpdateStatus.READY


def test_block_product_infinitely_and_unblock() -> None:
    """Blocked products stay BLOCKED across all versions until explicitly unblocked."""
    state = GuardianState()
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    state.block_product("update.hue_bulb")

    assert state.evaluate("update.hue_bulb", "1.0.0", now=t0, soak_days=0) is UpdateStatus.BLOCKED
    assert state.evaluate("update.hue_bulb", "9.9.9", now=t0, soak_days=0) is UpdateStatus.BLOCKED

    state.unblock_product("update.hue_bulb")
    assert state.evaluate("update.hue_bulb", "9.9.9", now=t0, soak_days=0) is UpdateStatus.READY


def test_skip_this_version_waits_for_next_version() -> None:
    """Skipping a version ignores only that version and allows a newer one."""
    state = GuardianState()
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    state.skip_version("update.core", "2026.1.0")

    assert (
        state.evaluate("update.core", "2026.1.0", now=t0, soak_days=0)
        is UpdateStatus.SKIPPED_VERSION
    )
    assert state.evaluate("update.core", "2026.1.1", now=t0, soak_days=3) is UpdateStatus.SOAKING


def test_defer_to_next_batch_and_release() -> None:
    """Deferred updates stay DEFERRED until release_deferred runs for the next batch."""
    state = GuardianState()
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    state.evaluate("update.otbr", "2.4.0", now=t0, soak_days=3)
    state.defer_to_next_batch("update.otbr", "2.4.0")

    t_ready = t0 + timedelta(days=4)
    assert state.evaluate("update.otbr", "2.4.0", now=t_ready, soak_days=3) is UpdateStatus.DEFERRED
    assert state.release_deferred() == 1
    assert state.evaluate("update.otbr", "2.4.0", now=t_ready, soak_days=3) is UpdateStatus.READY


def test_state_round_trip_serialization_and_silenced_tracking() -> None:
    """GuardianState serializes and restores all fields cleanly."""
    state = GuardianState()
    t0 = datetime(2026, 1, 1, 8, 30, tzinfo=UTC)
    state.evaluate("update.trv", "1.1.0", now=t0, soak_days=3)
    state.mark_silenced("update.trv")
    state.block_product("update.old_plug")
    state.skip_version("update.core", "2026.1.0")
    state.defer_to_next_batch("update.otbr", "2.4.0")

    restored = GuardianState.from_dict(state.to_dict())
    assert restored.to_dict() == state.to_dict()
    assert "update.trv" in restored.silenced_entities

    restored.clear_silenced("update.trv")
    assert "update.trv" not in restored.silenced_entities
    assert GuardianState.from_dict(None) == GuardianState()
