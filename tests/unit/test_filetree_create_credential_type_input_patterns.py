"""Check that AAP UI validation metadata is omitted from credential type exports."""

from pathlib import Path
import unittest

from jinja2 import ChainableUndefined, Environment, FileSystemLoader
import yaml

TEMPLATES = Path(__file__).resolve().parents[2] / "roles" / "filetree_create" / "templates"


class TestCredentialTypeInputPatterns(unittest.TestCase):
    def test_controller_and_eda_exports_omit_validation_metadata(self):
        environment = Environment(loader=FileSystemLoader(TEMPLATES), undefined=ChainableUndefined, trim_blocks=True)
        environment.filters["to_nice_yaml"] = lambda value, indent=2, sort_keys=False: yaml.safe_dump(
            value, indent=indent, sort_keys=sort_keys, default_flow_style=False
        )
        inputs = {
            "fields": [
                {
                    "id": "url",
                    "type": "string",
                    "pattern": "^safe$",
                    "patternDescription": "UI validation",
                    "flags": "i",
                }
            ],
            "required": ["url"],
        }
        overrides = {"template_overrides_resources": {}, "template_overrides_global": {}}

        for template, variables, key in (
            (
                "controller_credential_types.j2",
                {"current_credential_types_asset_value": [{"name": "controller type", "kind": "cloud", "inputs": inputs}]},
                "controller_credential_types",
            ),
            (
                "eda_credential_types.j2",
                {"current_eda_credential_types_asset_value": [{"name": "eda type", "namespace": "default", "kind": "cloud", "inputs": inputs}]},
                "eda_credential_types",
            ),
        ):
            with self.subTest(template=template):
                rendered = yaml.safe_load(environment.get_template(template).render(**overrides, **variables))
                exported_field = rendered[key][0]["inputs"]["fields"][0]
                self.assertEqual(exported_field, {"id": "url", "type": "string"})
                self.assertEqual(rendered[key][0]["inputs"]["required"], ["url"])


if __name__ == "__main__":
    unittest.main()
