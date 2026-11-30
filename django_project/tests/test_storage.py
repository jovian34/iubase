from django.conf import settings


def test_default_storage_uses_spaces_cdn_for_uploaded_media():
    assert "storages" in settings.INSTALLED_APPS
    storage = settings.STORAGES["default"]

    assert storage["BACKEND"] == "storages.backends.s3.S3Storage"
    assert storage["OPTIONS"]["bucket_name"] == "adrastea"
    assert storage["OPTIONS"]["region_name"] == "tor1"
    assert storage["OPTIONS"]["endpoint_url"] == "https://tor1.digitaloceanspaces.com"
    assert storage["OPTIONS"]["custom_domain"] == (
        "adrastea.tor1.cdn.digitaloceanspaces.com"
    )
    assert storage["OPTIONS"]["location"] == "media"
    assert storage["OPTIONS"]["querystring_auth"] is False
    assert storage["OPTIONS"]["file_overwrite"] is False
    assert storage["OPTIONS"]["default_acl"] == "public-read"


def test_static_files_remain_on_the_local_storage_backend():
    assert settings.STORAGES["staticfiles"]["BACKEND"] == (
        "django.contrib.staticfiles.storage.StaticFilesStorage"
    )
