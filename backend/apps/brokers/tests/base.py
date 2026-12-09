"""Shared fixtures for broker tests."""
from apps.accounts.tests.base import AuthTestCase


class BrokerTestCase(AuthTestCase):
    SIM_CREDS = {
        "username": "demo",
        "api_key": "abcd1234",
        "api_secret": "supersecret123",
    }
    ZERODHA_CREDS = {"api_key": "abcd1234", "api_secret": "supersecret123"}

    def setUp(self) -> None:
        super().setUp()
        self.user = self.create_user("broker@example.com")
        self.other = self.create_user("otherbroker@example.com")

    def access(self, email: str = "broker@example.com") -> str:
        return self.access_for(email)
