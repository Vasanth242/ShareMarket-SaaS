from django.test import TestCase


class HealthEndpointTests(TestCase):
    def test_liveness_ok(self):
        response = self.client.get("/health/live/")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["check"], "liveness")

    def test_readiness_ok(self):
        response = self.client.get("/health/ready/")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["checks"]["database"]["status"], "ok")

    def test_health_summary(self):
        response = self.client.get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_api_root(self):
        response = self.client.get("/api/v1/")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["name"], "trading-platform-api")
        self.assertEqual(body["api_version"], "v1")

    def test_request_id_header_present(self):
        response = self.client.get("/health/live/")
        self.assertIn("X-Request-ID", response.headers)
        self.assertTrue(response.headers["X-Request-ID"])

    def test_request_id_echoed(self):
        response = self.client.get("/health/live/", HTTP_X_REQUEST_ID="abc123")
        self.assertEqual(response.headers["X-Request-ID"], "abc123")
