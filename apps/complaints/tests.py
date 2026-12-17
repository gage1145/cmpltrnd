from datetime import date

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.complaints.models import Complaint, ComplaintCoding, Denominator
from apps.complaints.periods import period_start


@pytest.mark.parametrize(
    ('d', 'granularity', 'expected'),
    [
        (date(2026, 12, 13), 'week', date(2026, 12, 7)),  # Sunday -> Monday
        (date(2026, 12, 7), 'week', date(2026, 12, 7)),
        (date(2026, 12, 13), 'month', date(2026, 12, 1)),
        (date(2026, 12, 13), 'quarter', date(2026, 10, 1)),
        (date(2026, 3, 31), 'quarter', date(2026, 1, 1)),
    ],
)
def test_period_start(d, granularity, expected):
    assert period_start(d, granularity) == expected


def test_period_start_unknown_granularity():
    with pytest.raises(ValueError):
        period_start(date(2026, 1, 1), 'year')


@pytest.mark.django_db
def test_denominator_must_be_period_aligned(product):
    d = Denominator(product=product, granularity='month', period_start=date(2026, 1, 15), units=10)
    with pytest.raises(ValidationError):
        d.full_clean()
    d.period_start = date(2026, 1, 1)
    d.full_clean()


@pytest.mark.django_db
def test_complaint_can_carry_multiple_codes(product, codes):
    c = Complaint.objects.create(
        complaint_number='C-1', received_date=date(2026, 1, 5), product=product
    )
    ComplaintCoding.objects.create(complaint=c, code=codes['LEAK-TUBE'], is_primary=True)
    ComplaintCoding.objects.create(complaint=c, code=codes['ALARM'])
    assert set(c.codes.values_list('code', flat=True)) == {'LEAK-TUBE', 'ALARM'}
    with pytest.raises(IntegrityError):
        ComplaintCoding.objects.create(complaint=c, code=codes['ALARM'])
