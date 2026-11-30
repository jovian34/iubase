import pytest


@pytest.mark.django_db
def test_about_page_renders_the_migrated_wordpress_content(client):
    response = client.get("/about/")

    assert response.status_code == 200
    assert b"We bundle up our 3 week old" in response.content
    assert b"We long for Fall Ball" in response.content
    assert b"We are iubase.com" in response.content
