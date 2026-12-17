import pytest

from apps.catalog.models import ComplaintCode, Product, ProductFamily

PASSWORD = 'correct-horse-battery'


@pytest.fixture
def make_user(django_user_model):
    def make(username, **extra):
        return django_user_model.objects.create_user(username=username, password=PASSWORD, **extra)

    return make


@pytest.fixture
def author(make_user):
    return make_user('author', first_name='Ada', last_name='Author')


@pytest.fixture
def approver(make_user):
    return make_user('approver', first_name='Ray', last_name='Approver')


@pytest.fixture
def family(db):
    return ProductFamily.objects.create(code='PF-INF', name='Infusion pumps')


@pytest.fixture
def product(family):
    return Product.objects.create(code='P-100', name='Pump 100', family=family)


@pytest.fixture
def codes(db):
    """A small hierarchy: LEAK > (LEAK-SEAL > LEAK-SEAL-O, LEAK-TUBE); ALARM."""
    leak = ComplaintCode.objects.create(code='LEAK', name='Leak')
    seal = ComplaintCode.objects.create(code='LEAK-SEAL', name='Seal leak', parent=leak)
    oring = ComplaintCode.objects.create(code='LEAK-SEAL-O', name='O-ring leak', parent=seal)
    tube = ComplaintCode.objects.create(code='LEAK-TUBE', name='Tubing leak', parent=leak)
    alarm = ComplaintCode.objects.create(code='ALARM', name='Alarm failure')
    return {c.code: c for c in (leak, seal, oring, tube, alarm)}


@pytest.fixture
def monitor(author):
    from apps.monitors.models import Monitor

    return Monitor.objects.create(name='Pump leaks', owner=author)


@pytest.fixture
def draft(monitor, author, product, codes):
    """A complete, approvable v1 draft: Pump 100 x LEAK (rolled up), MK + p-chart."""
    from apps.monitors.models import MonitorCriterion

    v = monitor.create_draft(author, change_reason='Initial monitor')
    v.products.add(product)
    v.complaint_codes.add(codes['LEAK'])
    MonitorCriterion.objects.create(version=v, method='mann_kendall', params={'window': 12})
    MonitorCriterion.objects.create(version=v, method='p_chart', order=1)
    return v


@pytest.fixture
def approved(draft, approver):
    draft.approve(approver, PASSWORD, reason='Reviewed scope and limits')
    return draft
