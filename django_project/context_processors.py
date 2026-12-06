from django.conf import settings


def site_metadata(request):
    return {
        "canonical_url": (
            f"{settings.WAGTAILADMIN_BASE_URL.rstrip('/')}{request.path}"
        ),
        "default_social_image": (
            "https://live.staticflickr.com/65535/53826570535_5ea23e55bc_c.jpg"
        ),
    }
