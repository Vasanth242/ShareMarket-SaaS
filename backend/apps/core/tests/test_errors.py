from django.test import TestCase


class ErrorShapeTests(TestCase):
    def test_unknown_route_returns_json_error(self):
        response = self.client.get("/api/v1/does-not-exist/")
        self.assertEqual(response.status_code, 404)
        body = response.json()
        self.assertIn("error", body)
        self.assertEqual(body["error"]["code"], 404)

    def test_method_not_allowed_shape(self):
        response = self.client.post("/health/live/")
        self.assertEqual(response.status_code, 405)
        body = response.json()
        self.assertIn("error", body)
        self.assertEqual(body["error"]["code"], 405)

    def test_error_does_not_leak_traceback(self):
        response = self.client.get("/api/v1/does-not-exist/")
        body = response.json()
        self.assertNotIn("traceback", str(body).lower())
