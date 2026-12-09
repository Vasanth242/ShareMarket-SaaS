import os

from django.test import SimpleTestCase

from apps.core import env


class EnvHelperTests(SimpleTestCase):
    def setUp(self):
        self._saved = dict(os.environ)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved)

    def test_bool_true(self):
        os.environ["CC_TEST_BOOL"] = "yes"
        self.assertTrue(env.get_bool("CC_TEST_BOOL"))

    def test_bool_false(self):
        os.environ["CC_TEST_BOOL"] = "off"
        self.assertFalse(env.get_bool("CC_TEST_BOOL"))

    def test_bool_default(self):
        os.environ.pop("CC_TEST_BOOL", None)
        self.assertTrue(env.get_bool("CC_TEST_BOOL", default=True))

    def test_bool_invalid_raises(self):
        os.environ["CC_TEST_BOOL"] = "maybe"
        with self.assertRaises(env.ConfigError):
            env.get_bool("CC_TEST_BOOL")

    def test_int_valid(self):
        os.environ["CC_TEST_INT"] = "42"
        self.assertEqual(env.get_int("CC_TEST_INT", 0), 42)

    def test_int_invalid_raises(self):
        os.environ["CC_TEST_INT"] = "nope"
        with self.assertRaises(env.ConfigError):
            env.get_int("CC_TEST_INT", 0)

    def test_list_parsing(self):
        os.environ["CC_TEST_LIST"] = "a, b ,, c"
        self.assertEqual(env.get_list("CC_TEST_LIST"), ["a", "b", "c"])

    def test_list_default(self):
        os.environ.pop("CC_TEST_LIST", None)
        self.assertEqual(env.get_list("CC_TEST_LIST", ["x"]), ["x"])

    def test_required_missing_raises(self):
        os.environ.pop("CC_TEST_REQUIRED", None)
        with self.assertRaises(env.ConfigError):
            env.get_required("CC_TEST_REQUIRED")
