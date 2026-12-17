import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.audit.exceptions import ImmutableRecordError, SignatureError
from apps.audit.models import ESignature
from apps.monitors.models import MonitorCriterion, MonitorRun, MonitorVersion
from conftest import PASSWORD

pytestmark = pytest.mark.django_db
Status = MonitorVersion.Status


# --- Criteria validation -------------------------------------------------------------

def test_unknown_method_rejected(draft):
    c = MonitorCriterion(version=draft, method='nope')
    with pytest.raises(ValidationError) as exc:
        c.full_clean()
    assert 'method' in exc.value.message_dict


def test_unknown_param_rejected(draft):
    c = MonitorCriterion(version=draft, method='p_chart', params={'sigmaa': 3})
    with pytest.raises(ValidationError) as exc:
        c.full_clean()
    assert 'params' in exc.value.message_dict


def test_resolved_params_merges_defaults(draft):
    mk = draft.criteria.get(method='mann_kendall')
    assert mk.resolved_params()['window'] == 12
    assert mk.resolved_params()['alpha'] == 0.05


# --- Approval ------------------------------------------------------------------------

def test_approve_signs_and_locks(approved, approver):
    assert approved.status == Status.APPROVED
    assert approved.approved_by == approver
    sig = approved.approval_signature
    assert sig.meaning == 'approved' and sig.content_object == approved
    assert approved.monitor.approved_version == approved


def test_author_cannot_approve_own_version(draft, author):
    with pytest.raises(ValidationError, match='other than its author'):
        draft.approve(author, PASSWORD)


def test_independent_approval_can_be_disabled(draft, author, settings):
    settings.MONITORS_REQUIRE_INDEPENDENT_APPROVAL = False
    draft.approve(author, PASSWORD)
    assert draft.status == Status.APPROVED


def test_wrong_password_leaves_draft_untouched(draft, approver):
    with pytest.raises(SignatureError):
        draft.approve(approver, 'wrong')
    draft.refresh_from_db()
    assert draft.status == Status.DRAFT
    assert not ESignature.objects.exists()


@pytest.mark.parametrize('missing', ['products', 'complaint_codes', 'criteria'])
def test_incomplete_draft_cannot_be_approved(draft, approver, missing):
    if missing == 'criteria':
        for c in draft.criteria.all():
            c.delete()
    else:
        getattr(draft, missing).clear()
    with pytest.raises(ValidationError):
        draft.approve(approver, PASSWORD)


def test_product_family_satisfies_scope(draft, approver, family):
    draft.products.clear()
    draft.product_families.add(family)
    draft.approve(approver, PASSWORD)
    assert draft.product_ids() == set(family.products.values_list('pk', flat=True))


# --- Immutability --------------------------------------------------------------------

def test_locked_fields_cannot_change(approved):
    approved.lookback_periods = 36
    with pytest.raises(ImmutableRecordError):
        approved.save()


def test_locked_version_cannot_be_deleted(approved):
    with pytest.raises(ImmutableRecordError):
        approved.delete()


@pytest.mark.parametrize(
    'mutate',
    [
        lambda v, codes, product: v.complaint_codes.add(codes['ALARM']),
        lambda v, codes, product: v.products.clear(),
        # Reverse side of the relation is guarded too.
        lambda v, codes, product: product.monitor_versions.clear(),
        lambda v, codes, product: codes['ALARM'].monitor_versions.add(v),
    ],
    ids=['add', 'clear', 'reverse-clear', 'reverse-add'],
)
def test_locked_scope_cannot_change(approved, codes, product, mutate):
    with pytest.raises(ImmutableRecordError):
        mutate(approved, codes, product)


def test_catalog_items_in_scope_cannot_be_deleted(approved, product, codes):
    # Auto-created M2M tables would CASCADE and silently shrink a locked scope.
    with transaction.atomic(), pytest.raises(ProtectedError):
        product.delete()
    with transaction.atomic(), pytest.raises(ProtectedError):
        codes['LEAK'].delete()
    assert approved.products.get() == product


def test_locked_criteria_cannot_change(approved):
    criterion = approved.criteria.first()
    criterion.params = {'alpha': 0.1}
    with pytest.raises(ImmutableRecordError):
        criterion.save()
    with pytest.raises(ImmutableRecordError):
        criterion.delete()
    with pytest.raises(ImmutableRecordError):
        MonitorCriterion.objects.create(version=approved, method='p_chart')


def test_invalid_status_transition(approved):
    approved.status = Status.DRAFT
    with pytest.raises(ImmutableRecordError):
        approved.save()


# --- Versioning ----------------------------------------------------------------------

def test_new_draft_copies_approved_version(approved, author, product, codes):
    v2 = approved.monitor.create_draft(author, change_reason='Tighten alpha')
    assert v2.number == 2 and v2.status == Status.DRAFT
    assert list(v2.products.all()) == [product]
    assert list(v2.complaint_codes.all()) == [codes['LEAK']]
    assert [(c.method, c.params) for c in v2.criteria.all()] == [
        (c.method, c.params) for c in approved.criteria.all()
    ]
    # Editing the draft does not touch the approved version.
    v2.criteria.get(method='mann_kendall').delete()
    assert approved.criteria.count() == 2


def test_only_one_draft_at_a_time(draft, author):
    with pytest.raises(ValidationError):
        draft.monitor.create_draft(author, change_reason='again')


def test_approving_new_version_supersedes_old(approved, author, approver):
    v2 = approved.monitor.create_draft(author, change_reason='Tighten alpha')
    v2.approve(approver, PASSWORD)
    approved.refresh_from_db()
    assert approved.status == Status.SUPERSEDED
    assert approved.monitor.approved_version == v2


def test_db_enforces_single_approved_version(approved, author):
    other = MonitorVersion(
        monitor=approved.monitor, number=99, status=Status.APPROVED,
        created_by=author, change_reason='bypass',
    )
    with pytest.raises(IntegrityError):
        other.save()


def test_scope_expands_code_hierarchy(draft, codes):
    expected = {codes[c].pk for c in ('LEAK', 'LEAK-SEAL', 'LEAK-SEAL-O', 'LEAK-TUBE')}
    assert draft.complaint_code_ids() == expected
    draft.include_code_descendants = False
    assert draft.complaint_code_ids() == {codes['LEAK'].pk}


def test_version_history_records_user(approved, approver):
    latest = approved.history.first()
    assert latest.status == Status.APPROVED
    assert latest.history_user == approver


# --- Runs ----------------------------------------------------------------------------

def test_only_approved_versions_run(draft, approved, author):
    MonitorRun.objects.create(version=approved)
    v2 = approved.monitor.create_draft(author, change_reason='try')
    with pytest.raises(ValidationError):
        MonitorRun.objects.create(version=v2)
    MonitorRun.objects.create(version=v2, trigger=MonitorRun.Trigger.BACKTEST)


def test_finished_runs_are_immutable(approved):
    run = MonitorRun.objects.create(version=approved)
    run.status = MonitorRun.Status.SUCCEEDED
    run.save()
    run.signal = True
    with pytest.raises(ImmutableRecordError):
        run.save()
    with pytest.raises(ImmutableRecordError):
        run.delete()

