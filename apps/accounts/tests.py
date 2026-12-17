import pytest
from django.contrib import admin
from django.urls import reverse


@pytest.mark.django_db
def test_admin_pages_render(admin_client, approved):
    """Every registered model's changelist and add page renders (smoke test for admin config)."""
    for model, model_admin in admin.site._registry.items():
        opts = model._meta
        changelist = reverse(f'admin:{opts.app_label}_{opts.model_name}_changelist')
        assert admin_client.get(changelist).status_code == 200, changelist
        add = reverse(f'admin:{opts.app_label}_{opts.model_name}_add')
        expected = 200 if model_admin.has_add_permission(_request(admin_client)) else 403
        assert admin_client.get(add).status_code == expected, add
    # A locked version's change page renders read-only.
    url = reverse('admin:monitors_monitorversion_change', args=[approved.pk])
    assert admin_client.get(url).status_code == 200


def _request(client):
    from django.contrib.auth import get_user_model
    from django.test import RequestFactory

    request = RequestFactory().get('/')
    request.user = get_user_model().objects.get(username='admin')
    return request
