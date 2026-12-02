"""The sign-in providers this deployment offers. A provider is offered only when its client id and secret are set.

To add another OpenID Connect provider (Microsoft, LinkedIn), add its settings to app/config.py and a builder to
_BUILDERS; the routes, the login page's provider list and account linking pick it up unchanged.
"""

from collections.abc import Callable
from dataclasses import dataclass

from app.config import Settings, settings

GOOGLE_DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"
# Google documents both forms of its issuer; ID tokens from the code exchange use the https one.
GOOGLE_ALTERNATE_ISSUERS = ("accounts.google.com",)


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    discovery_url: str
    client_id: str
    client_secret: str
    scopes: str
    # Issuers accepted besides the one in the discovery document.
    alternate_issuers: tuple[str, ...] = ()

    @property
    def enabled(self) -> bool:
        return bool(self.client_id and self.client_secret)

    @property
    def redirect_uri(self) -> str:
        return f"{settings.public_base_url}/api/auth/{self.id}/callback"

    @property
    def login_url(self) -> str:
        return f"/api/auth/{self.id}/login"


def _google(config: Settings) -> Provider:
    return Provider(
        id="google",
        name="Google",
        discovery_url=config.google_discovery_url or GOOGLE_DISCOVERY_URL,
        client_id=config.google_client_id,
        client_secret=config.google_client_secret,
        scopes="openid email profile",
        alternate_issuers=GOOGLE_ALTERNATE_ISSUERS,
    )


_BUILDERS: dict[str, Callable[[Settings], Provider]] = {"google": _google}


def known(provider_id: str) -> bool:
    return provider_id in _BUILDERS


def get_provider(provider_id: str) -> Provider | None:
    """The provider if it is known and configured, else None."""
    builder = _BUILDERS.get(provider_id)
    if builder is None:
        return None
    provider = builder(settings)
    return provider if provider.enabled else None


def enabled_providers() -> list[Provider]:
    return [provider for build in _BUILDERS.values() if (provider := build(settings)).enabled]
