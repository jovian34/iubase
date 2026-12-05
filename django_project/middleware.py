from urllib.parse import urlsplit

from django.http import HttpResponsePermanentRedirect


class RedirectLegacyAppsHostMiddleware:
    """Permanently move the old apps subdomain to the primary site."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = urlsplit(f"//{request.get_host()}").hostname
        if host and host.lower() == "apps.iubase.com":
            return HttpResponsePermanentRedirect(
                f"https://iubase.com{request.get_full_path()}"
            )
        return self.get_response(request)
