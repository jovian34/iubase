import pytest

from django import urls

from accounts.tests.fixtures import (
    logged_user_schwarbs,
    staff_cass,
    staff_chris,
    staff_josh,
    superuser_houston,
)
from conference.tests.fixtures.pick_reg_annual import pick_reg_annual


@pytest.mark.django_db
def test_admin_can_view_annual_pickem_registrations(admin_client, pick_reg_annual):
    response = admin_client.get(
        urls.reverse("admin:conference_pickemregisterannual_changelist")
    )

    assert response.status_code == 200
    assert "The Founder" in response.content.decode()
