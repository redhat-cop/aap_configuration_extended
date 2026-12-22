"""Check notification export preserves Jinja messages and descriptions."""

from pathlib import Path
import re
import unittest

from jinja2 import ChainableUndefined, Environment, FileSystemLoader
import yaml

TEMPLATES = Path(__file__).resolve().parents[2] / "roles" / "filetree_create" / "templates"


def dict2items(value):
    return [{"key": key, "value": item} for key, item in value.items()]


def regex_replace(value, pattern, replacement):
    return re.sub(pattern, replacement, value)


def items2dict(value):
    return {item["key"]: item["value"] for item in value}


class TestNotificationTemplateExport(unittest.TestCase):
    def test_description_and_jinja_messages_are_exported(self):
        environment = Environment(loader=FileSystemLoader(TEMPLATES), undefined=ChainableUndefined, trim_blocks=True)
        environment.filters.update(bool=bool, dict2items=dict2items, items2dict=items2dict, regex_replace=regex_replace)
        environment.tests["match"] = lambda value, pattern: re.match(pattern, value) is not None
        notification = {
            "name": "Webhook",
            "description": "Webhook notification",
            "summary_fields": {"organization": {"name": "Test Org"}},
            "notification_type": "webhook",
            "notification_configuration": {},
            "messages": {
                "success": {"body": "{{ job_metadata }}"},
                "workflow_approval": {"approved": {"body": "{{ approval_node_name }} {{ workflow_url }}"}},
            },
        }
        rendered = environment.get_template("controller_notification_templates.j2").render(
            current_notification_template_index=0,
            current_notification_templates_asset_value=notification,
            env_fields_as_variables=False,
            env_fields_as_variables_map={"controller_notification_templates": []},
            secrets_as_variables=False,
            secrets_as_variables_prefix="",
            last_notification_template=True,
        )

        self.assertIn("{%- raw -%}", rendered)
        exported = yaml.safe_load(rendered)["controller_notifications"][0]
        self.assertEqual(exported["description"], notification["description"])
        self.assertEqual(exported["messages"]["success"]["body"], "{%- raw -%}{{ job_metadata }}{%- endraw -%}")
        self.assertEqual(
            exported["messages"]["workflow_approval"]["approved"]["body"],
            "{%- raw -%}{{ approval_node_name }} {{ workflow_url }}{%- endraw -%}",
        )


if __name__ == "__main__":
    unittest.main()
