import pytest
from django.core.exceptions import ValidationError

from apps.alerts.models import Signal, SignalNote
from apps.audit.exceptions import ImmutableRecordError, SignatureError
from apps.monitors.models import MonitorRun
from conftest import PASSWORD

pytestmark = pytest.mark.django_db
Status = Signal.Status


def finished_run(version, signal=True, trigger=MonitorRun.Trigger.SCHEDULED):
    run = MonitorRun.objects.create(version=version, trigger=trigger)
    run.status = MonitorRun.Status.SUCCEEDED
    run.signal = signal
    run.save()
    return run


@pytest.fixture
def signal(approved):
    return Signal.record(finished_run(approved))


def test_quiet_run_opens_nothing(approved):
    assert Signal.record(finished_run(approved, signal=False)) is None


def test_backtest_opens_nothing(approved):
    run = finished_run(approved, trigger=MonitorRun.Trigger.BACKTEST)
    assert Signal.record(run) is None


def test_repeat_trips_attach_to_active_signal(approved, signal):
    again = Signal.record(finished_run(approved))
    assert again == signal
    assert signal.runs.count() == 2
    assert Signal.objects.count() == 1


def test_trip_after_close_opens_new_signal(approved, signal, approver):
    signal.start_review(approver)
    signal.close(approver, PASSWORD, Signal.ClosureReason.NOT_CONFIRMED, 'Random variation.')
    new = Signal.record(finished_run(approved))
    assert new != signal and new.status == Status.OPEN


def test_review_assigns_reviewer(signal, approver):
    signal.start_review(approver)
    assert signal.status == Status.UNDER_REVIEW and signal.assigned_to == approver


def test_cannot_close_without_review(signal, approver):
    with pytest.raises(ValidationError):
        signal.close(approver, PASSWORD, Signal.ClosureReason.OTHER, 'skip')


def test_close_requires_justification(signal, approver):
    signal.start_review(approver)
    with pytest.raises(ValidationError, match='justification'):
        signal.close(approver, PASSWORD, Signal.ClosureReason.OTHER, '   ')


def test_close_requires_valid_signature(signal, approver):
    signal.start_review(approver)
    with pytest.raises(SignatureError):
        signal.close(approver, 'wrong', Signal.ClosureReason.OTHER, 'reason')
    signal.refresh_from_db()
    assert signal.status == Status.UNDER_REVIEW


def test_escalate_then_close_as_capa(signal, approver):
    signal.start_review(approver)
    with pytest.raises(ValidationError):
        signal.close(approver, PASSWORD, Signal.ClosureReason.CAPA, 'fixed')
    with pytest.raises(ValidationError):
        signal.escalate(approver, '  ')
    signal.escalate(approver, 'CAPA-2026-041')
    sig = signal.close(approver, PASSWORD, Signal.ClosureReason.CAPA, 'Seal supplier changed.')
    assert signal.status == Status.CLOSED
    assert signal.closure_signature == sig and sig.content_object == signal
    assert signal.history.first().history_user == approver


def test_closed_signal_is_immutable(signal, approver):
    signal.start_review(approver)
    signal.close(approver, PASSWORD, Signal.ClosureReason.DATA_ERROR, 'Duplicate records.')
    signal.capa_reference = 'late edit'
    with pytest.raises(ImmutableRecordError):
        signal.save()
    with pytest.raises(ImmutableRecordError):
        signal.delete()


def test_notes_are_append_only(signal, approver):
    note = SignalNote.objects.create(signal=signal, author=approver, text='Checked lots.')
    note.text = 'edited'
    with pytest.raises(ImmutableRecordError):
        note.save()
    with pytest.raises(ImmutableRecordError):
        note.delete()
