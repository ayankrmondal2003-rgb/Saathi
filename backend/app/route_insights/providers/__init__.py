"""Routing providers behind one contract (base.RoutingProvider). openrouteservice is the default; fake needs no key.
A Google Routes API adapter (for real two-wheeler routes) is not written: it would need a billing account."""
from app.route_insights.providers.base import (LatLng, Mode, NoRoute, ProviderBusy, ProviderError, ProviderFailure,
                                                ProviderResult, ProviderRoute, ProviderTimeout, RoutingProvider,
                                                straight_line_m)
from app.route_insights.providers.fake import FakeProvider
from app.route_insights.providers.ors import OrsProvider


def provider_for(settings):
    """The configured provider, or None when openrouteservice is chosen but no key is set."""
    if settings.route_provider == "fake":
        return FakeProvider()
    if settings.ors_api_key is None or not settings.ors_api_key.get_secret_value():
        return None
    return OrsProvider(settings.ors_api_key.get_secret_value(), settings.ors_base_url,
                       settings.route_provider_timeout_seconds)
