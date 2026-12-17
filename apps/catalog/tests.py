import pytest
from django.core.exceptions import ValidationError

from apps.catalog.models import ComplaintCode

pytestmark = pytest.mark.django_db


def test_expand_ids_includes_all_descendants(codes):
    ids = ComplaintCode.expand_ids([codes['LEAK']])
    expected = {codes[c].pk for c in ('LEAK', 'LEAK-SEAL', 'LEAK-SEAL-O', 'LEAK-TUBE')}
    assert ids == expected


def test_expand_ids_without_descendants(codes):
    assert ComplaintCode.expand_ids([codes['LEAK']], include_descendants=False) == {
        codes['LEAK'].pk
    }


def test_descendant_ids_exclude_self(codes):
    assert codes['LEAK-SEAL'].descendant_ids(include_self=False) == {codes['LEAK-SEAL-O'].pk}


def test_cycle_rejected(codes):
    leak = codes['LEAK']
    leak.parent = codes['LEAK-SEAL-O']
    with pytest.raises(ValidationError):
        leak.full_clean()


def test_catalog_changes_are_historized(product):
    product.name = 'Pump 100 Gen 2'
    product.save()
    assert [h.name for h in product.history.all()] == ['Pump 100 Gen 2', 'Pump 100']
