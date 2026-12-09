from __future__ import annotations

from apps.core.tests.phase8_base import Phase8TestCase
from apps.instances import services
from apps.instances.models import StrategyInstance
from apps.instances.services import InstanceError, StateConflictError


class InstanceServiceTests(Phase8TestCase):
    def make_instance(self, user=None, name="Inst"):
        return services.create_instance(
            user=user or self.user, strategy=self.strategy, name=name
        )

    def test_create_instance(self):
        instance = self.make_instance()
        self.assertEqual(instance.status, StrategyInstance.Status.CONFIGURED)
        self.assertEqual(instance.plugin_id, "demo-momentum")
        self.assertEqual(instance.execution_mode, "PAPER")

    def test_create_requires_entitlement(self):
        with self.assertRaises(InstanceError):
            self.make_instance(user=self.other)

    def test_live_mode_rejected(self):
        with self.assertRaises(InstanceError):
            services.create_instance(
                user=self.user,
                strategy=self.strategy,
                name="Live",
                execution_mode="LIVE",
            )

    def test_invalid_config_rejected(self):
        with self.assertRaises(InstanceError):
            services.create_instance(
                user=self.user, strategy=self.strategy, name="Bad", config={}
            )

    def test_lifecycle(self):
        instance = self.make_instance()
        services.start_instance(instance)
        self.assertEqual(instance.status, StrategyInstance.Status.RUNNING)
        services.stop_instance(instance)
        self.assertEqual(instance.status, StrategyInstance.Status.STOPPED)
        services.disable_instance(instance)
        self.assertEqual(instance.status, StrategyInstance.Status.DISABLED)
        services.enable_instance(instance)
        self.assertEqual(instance.status, StrategyInstance.Status.CONFIGURED)

    def test_configure(self):
        instance = self.make_instance()
        new_config = {
            "symbol": "DEMO2",
            "lookback": 5,
            "enabled": True,
            "mode": "PAPER",
        }
        services.configure_instance(instance, new_config)
        instance.refresh_from_db()
        self.assertEqual(instance.config["symbol"], "DEMO2")

    def test_configure_invalid(self):
        instance = self.make_instance()
        with self.assertRaises(InstanceError):
            services.configure_instance(instance, {"symbol": ""})

    def test_state_versions_and_isolation(self):
        a = self.make_instance(name="A")
        b = self.make_instance(name="B")
        entry = services.set_state(a, "portfolio", "positions", {"x": 1})
        self.assertEqual(entry.version, 1)
        entry = services.set_state(
            a, "portfolio", "positions", {"x": 2}, expected_version=1
        )
        self.assertEqual(entry.version, 2)
        with self.assertRaises(StateConflictError):
            services.set_state(a, "portfolio", "positions", {"x": 3}, expected_version=1)
        self.assertIsNone(services.get_state(b, "portfolio", "positions"))
        other = services.set_state(b, "portfolio", "positions", {"y": 9})
        self.assertEqual(other.version, 1)


class InstanceApiTests(Phase8TestCase):
    def test_requires_auth(self):
        self.assertEqual(self.client.get("/api/v1/strategy-instances/").status_code, 401)

    def test_create_list_detail(self):
        access = self.login_access("p8@example.com")
        created = self.client.post(
            "/api/v1/strategy-instances/",
            {"strategy_slug": "demo-momentum", "name": "API Inst"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(created.status_code, 201)
        body = created.json()
        self.assertEqual(body["status"], "CONFIGURED")
        listed = self.client.get("/api/v1/strategy-instances/", **self.auth(access))
        self.assertEqual(len(listed.json()), 1)
        detail = self.client.get(
            f"/api/v1/strategy-instances/{body['id']}/", **self.auth(access)
        )
        self.assertEqual(detail.status_code, 200)

    def test_idor_other_instance(self):
        instance = StrategyInstance.objects.create(
            user=self.other,
            strategy=self.strategy,
            plugin_id="demo-momentum",
            name="Other",
            status=StrategyInstance.Status.READY,
        )
        access = self.login_access("p8@example.com")
        resp = self.client.get(
            f"/api/v1/strategy-instances/{instance.pk}/", **self.auth(access)
        )
        self.assertEqual(resp.status_code, 404)

    def test_actions_and_health(self):
        access = self.login_access("p8@example.com")
        iid = self.client.post(
            "/api/v1/strategy-instances/",
            {"strategy_slug": "demo-momentum", "name": "Act"},
            content_type="application/json",
            **self.auth(access),
        ).json()["id"]
        start = self.client.post(
            f"/api/v1/strategy-instances/{iid}/start/",
            {},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(start.status_code, 200)
        self.assertEqual(start.json()["status"], "RUNNING")
        health = self.client.get(
            f"/api/v1/strategy-instances/{iid}/health/", **self.auth(access)
        )
        self.assertEqual(health.json()["health"], "OK")
        stop = self.client.post(
            f"/api/v1/strategy-instances/{iid}/stop/",
            {},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(stop.json()["status"], "STOPPED")

    def test_state_api(self):
        access = self.login_access("p8@example.com")
        iid = self.client.post(
            "/api/v1/strategy-instances/",
            {"strategy_slug": "demo-momentum", "name": "State"},
            content_type="application/json",
            **self.auth(access),
        ).json()["id"]
        put = self.client.put(
            f"/api/v1/strategy-instances/{iid}/state/portfolio/positions/",
            {"value": {"open": 1}},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(put.status_code, 200)
        self.assertEqual(put.json()["version"], 1)
        got = self.client.get(
            f"/api/v1/strategy-instances/{iid}/state/portfolio/positions/",
            **self.auth(access),
        )
        self.assertEqual(got.json()["value"], {"open": 1})
        listing = self.client.get(
            f"/api/v1/strategy-instances/{iid}/state/", **self.auth(access)
        )
        self.assertEqual(len(listing.json()), 1)

    def test_live_mode_rejected_by_api(self):
        access = self.login_access("p8@example.com")
        resp = self.client.post(
            "/api/v1/strategy-instances/",
            {"strategy_slug": "demo-momentum", "name": "Live", "execution_mode": "LIVE"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 400)

    def test_unentitled_create_rejected(self):
        access = self.login_access("p8other@example.com")
        resp = self.client.post(
            "/api/v1/strategy-instances/",
            {"strategy_slug": "demo-momentum", "name": "NoSub"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 400)
