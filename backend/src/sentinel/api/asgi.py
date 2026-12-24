"""The application as a module attribute, for hosts that cannot call a factory."""

from sentinel.api.app import create_app

app = create_app()
