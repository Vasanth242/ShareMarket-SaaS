from __future__ import annotations

from django.test import SimpleTestCase

from apps.plugins.config import validate_config
from apps.plugins.contract import StrategyPlugin
from apps.plugins.errors import PluginMetadataError
from apps.plugins.tests.factories import DummyPlugin, make_metadata
from apps.plugins.versioning import (
    PLUGIN_CONTRACT_VERSION,
    is_contract_compatible,
    parse_semver,
)


class MetadataTests(SimpleTestCase):
    def test_valid_metadata(self):
        make_metadata().validate()

    def test_invalid_plugin_id(self):
        with self.assertRaises(PluginMetadataError):
            make_metadata(plugin_id="Bad Id!").validate()

    def test_invalid_semver(self):
        with self.assertRaises(PluginMetadataError):
            make_metadata(plugin_version="1.0").validate()

    def test_incompatible_contract_version(self):
        with self.assertRaises(PluginMetadataError):
            make_metadata(contract_version="2.0").validate()

    def test_unknown_capability(self):
        with self.assertRaises(PluginMetadataError):
            make_metadata(capabilities=("teleport",)).validate()

    def test_unknown_required_interface(self):
        with self.assertRaises(PluginMetadataError):
            make_metadata(required_interfaces=("database",)).validate()

    def test_invalid_default_config(self):
        with self.assertRaises(PluginMetadataError):
            make_metadata(default_config={}).validate()


class ContractComplianceTests(SimpleTestCase):
    def test_plugin_is_abstract(self):
        with self.assertRaises(TypeError):
            StrategyPlugin()  # type: ignore[abstract]

    def test_dummy_implements_contract(self):
        plugin = DummyPlugin()
        plugin.validate_metadata()
        self.assertEqual(plugin.validate_config({"x": 1}), [])


class VersioningTests(SimpleTestCase):
    def test_parse_semver(self):
        v = parse_semver("1.2.3")
        self.assertEqual((v.major, v.minor, v.patch), (1, 2, 3))

    def test_contract_compatibility(self):
        self.assertTrue(is_contract_compatible(PLUGIN_CONTRACT_VERSION))
        self.assertTrue(is_contract_compatible("1.0"))
        self.assertFalse(is_contract_compatible("2.0"))
        self.assertFalse(is_contract_compatible("0.9"))
        self.assertFalse(is_contract_compatible("garbage"))


class ConfigValidationTests(SimpleTestCase):
    SCHEMA = {
        "type": "object",
        "properties": {
            "name": {"type": "string", "minLength": 2, "maxLength": 5},
            "count": {"type": "integer", "minimum": 1, "maximum": 10},
            "ratio": {"type": "number", "minimum": 0, "maximum": 1},
            "flag": {"type": "boolean"},
            "mode": {"type": "string", "enum": ["A", "B"]},
        },
        "required": ["name"],
        "additionalProperties": False,
    }

    def test_valid(self):
        self.assertEqual(validate_config(self.SCHEMA, {"name": "abc", "count": 3}), [])

    def test_missing_required(self):
        errors = validate_config(self.SCHEMA, {})
        self.assertTrue(any("required" in e or "name" in e for e in errors))

    def test_wrong_type(self):
        errors = validate_config(self.SCHEMA, {"name": "abc", "count": "three"})
        self.assertTrue(errors)

    def test_min_max(self):
        self.assertTrue(validate_config(self.SCHEMA, {"name": "abc", "count": 0}))
        self.assertTrue(validate_config(self.SCHEMA, {"name": "abc", "ratio": 2}))
        self.assertTrue(validate_config(self.SCHEMA, {"name": "abc", "ratio": 0.5}) == [])

    def test_enum(self):
        self.assertTrue(validate_config(self.SCHEMA, {"name": "abc", "mode": "C"}))

    def test_min_length(self):
        self.assertTrue(validate_config(self.SCHEMA, {"name": "a"}))

    def test_additional_properties(self):
        self.assertTrue(validate_config(self.SCHEMA, {"name": "abc", "extra": 1}))
