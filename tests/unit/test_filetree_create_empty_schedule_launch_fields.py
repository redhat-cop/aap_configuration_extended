"""Check that filetree_create leaves out empty launch fields on schedules.

System job schedules (for example the cleanup jobs) are rejected by the API when
limit, job_tags or skip_tags are sent, even as empty strings.
"""

from pathlib import Path
import unittest

from jinja2 import ChainableUndefined, Environment, FileSystemLoader
import yaml

TEMPLATES = Path(__file__).resolve().parents[2] / "roles" / "filetree_create" / "templates"


def render(schedule):
    environment = Environment(loader=FileSystemLoader(TEMPLATES), undefined=ChainableUndefined, trim_blocks=True)
    environment.filters["bool"] = bool
    environment.filters["to_nice_yaml"] = yaml.safe_dump
    environment.filters["from_yaml"] = yaml.safe_load
    variables = {
        "template_overrides_resources": {},
        "template_overrides_global": {},
        "current_schedules_asset_value": schedule,
        "query_credentials": [],
        "query_instance_groups": [],
        "query_labels": [],
    }
    return yaml.safe_load(environment.get_template("controller_schedules.j2").render(**variables))["controller_schedules"][0]


class TestEmptyScheduleLaunchFields(unittest.TestCase):
    base = {
        "name": "Cleanup Job Schedule",
        "enabled": True,
        "rrule": "DTSTART:20251002T141900Z RRULE:FREQ=WEEKLY;INTERVAL=1",
        "summary_fields": {"unified_job_template": {"name": "Cleanup Job Details"}},
    }

    def test_empty_launch_fields_are_not_exported(self):
        schedule = dict(self.base, limit="", job_tags="", skip_tags="")
        rendered = render(schedule)
        for field in ("limit", "job_tags", "skip_tags"):
            self.assertNotIn(field, rendered)

    def test_set_launch_fields_are_exported(self):
        schedule = dict(self.base, limit="web", job_tags="deploy", skip_tags="slow")
        rendered = render(schedule)
        self.assertEqual((rendered["limit"], rendered["job_tags"], rendered["skip_tags"]), ("web", "deploy", "slow"))


if __name__ == "__main__":
    unittest.main()
