#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Unit tests for filetree_create filetree_vars filter plugin."""

from __future__ import absolute_import, division, print_function

__metaclass__ = type

import importlib.util
import os
import unittest


def _load_filter_module():
    candidates = [
        os.path.join(
            os.path.dirname(__file__),
            "..",
            "..",
            "plugins",
            "filter",
            "filetree_vars.py",
        ),
        os.path.join(
            os.path.dirname(__file__),
            "..",
            "..",
            "roles",
            "filetree_create",
            "filter_plugins",
            "filetree_vars.py",
        ),
    ]
    for candidate in candidates:
        plugin_path = os.path.abspath(candidate)
        if os.path.exists(plugin_path):
            spec = importlib.util.spec_from_file_location("filetree_vars", plugin_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    raise FileNotFoundError("filetree_vars filter plugin not found in plugins/filter or role filter_plugins")


class TestFiletreeVarsFilters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_filter_module()

    def test_var_name_sanitizes(self):
        name = self.mod.filetree_var_name("controller_projects", "My Project!", "scm_url", prefix="vaulted")
        self.assertEqual(name, "vaulted_controller_projects_my_project__scm_url")

    def test_as_var_disabled_returns_value(self):
        result = self.mod.filetree_as_var(
            "https://git.example/repo.git",
            "controller_projects",
            "demo",
            "scm_url",
            enabled=False,
        )
        self.assertEqual(result, "https://git.example/repo.git")

    def test_as_var_enabled_returns_placeholder(self):
        result = self.mod.filetree_as_var(
            "https://git.example/repo.git",
            "controller_projects",
            "demo",
            "scm_url",
            enabled=True,
            prefix="vaulted",
        )
        self.assertEqual(result, "{{ vaulted_controller_projects_demo_scm_url }}")

    def test_filter_module_registers_filters(self):
        filters = self.mod.FilterModule().filters()
        self.assertIn("filetree_as_var", filters)
        self.assertIn("filetree_var_name", filters)
        self.assertIn("filetree_safe_path_component", filters)

    def test_safe_path_component_neutralizes_dotdot(self):
        self.assertEqual(self.mod.filetree_safe_path_component(".."), "_")
        self.assertEqual(self.mod.filetree_safe_path_component("."), "_")
        self.assertEqual(self.mod.filetree_safe_path_component("../x"), "x")
        self.assertEqual(self.mod.filetree_safe_path_component("org/../evil"), "org_evil")

    def test_safe_path_component_collapses_separators(self):
        self.assertEqual(self.mod.filetree_safe_path_component("a/b"), "a_b")
        self.assertEqual(self.mod.filetree_safe_path_component(r"a\b"), "a_b")
        self.assertEqual(self.mod.filetree_safe_path_component(""), "_")
        self.assertEqual(self.mod.filetree_safe_path_component(None), "_")

    def test_safe_path_component_preserves_normal_names(self):
        self.assertEqual(self.mod.filetree_safe_path_component("My Org"), "My Org")
        self.assertEqual(self.mod.filetree_safe_path_component("project-name"), "project-name")

    # --- Variable name collisions --------------------------------------------------------------

    @staticmethod
    def _cred(name, org="Default"):
        return {"name": name, "summary_fields": {"organization": {"name": org}}}

    def _names(self, objects, field="password"):
        collisions = self.mod.filetree_var_collisions(objects, "name", "summary_fields.organization.name")
        return [
            self.mod.filetree_var_name(
                "controller_credentials",
                o["name"],
                field,
                "vaulted",
                o["summary_fields"]["organization"]["name"],
                collisions,
            )
            for o in objects
        ]

    def test_collisions_same_name_in_two_scopes_get_scope_before_name(self):
        objects = [self._cred("GitHub", "Org A"), self._cred("GitHub", "Org B"), self._cred("Other")]
        self.assertEqual(
            self.mod.filetree_var_collisions(objects, "name", "summary_fields.organization.name"),
            {"Org A/GitHub": "org_a_github", "Org B/GitHub": "org_b_github"},
        )
        self.assertEqual(
            self._names(objects),
            [
                "vaulted_controller_credentials_org_a_github_password",
                "vaulted_controller_credentials_org_b_github_password",
                "vaulted_controller_credentials_other_password",
            ],
        )

    def test_collisions_in_same_scope_spell_out_case_and_punctuation(self):
        objects = [self._cred("RH Insights"), self._cred("RH-Insights"), self._cred("rh insights"), self._cred("Other")]
        self.assertEqual(
            self._names(objects),
            [
                "vaulted_controller_credentials_Default_RH_Insights_password",
                "vaulted_controller_credentials_Default_RH_dash_Insights_password",
                "vaulted_controller_credentials_Default_rh_insights_password",
                "vaulted_controller_credentials_other_password",
            ],
        )
        # Independent of list order.
        self.assertEqual(self._names(list(reversed(objects))), list(reversed(self._names(objects))))

    def test_collisions_only_spell_out_where_scope_is_not_enough(self):
        objects = [self._cred("RH Insights", "Org A"), self._cred("RH-Insights", "Org B")]
        self.assertEqual(
            self._names(objects),
            [
                "vaulted_controller_credentials_org_a_rh_insights_password",
                "vaulted_controller_credentials_org_b_rh_insights_password",
            ],
        )

    def test_scoped_name_clashing_with_plain_name_is_spelled_out(self):
        objects = [self._cred("GitHub", "Org"), self._cred("github", "Other"), self._cred("Org GitHub", "Other")]
        names = self._names(objects)
        self.assertEqual(len(set(names)), 3)
        self.assertEqual(names[0], "vaulted_controller_credentials_Org_GitHub_password")
        self.assertEqual(names[2], "vaulted_controller_credentials_org_github_password")

    def test_collisions_none_when_unique(self):
        objects = [self._cred("A"), self._cred("B"), {"name": None}, "not-a-dict", {"no_name": 1}]
        self.assertEqual(self.mod.filetree_var_collisions(objects, "name", "summary_fields.organization.name"), {})
        self.assertEqual(self.mod.filetree_var_collisions(None), {})

    def test_collisions_without_scope_keep_case(self):
        objects = [{"name": "EE"}, {"name": "ee"}]
        self.assertEqual(
            self.mod.filetree_var_collisions(objects, "name", "summary_fields.organization.name"),
            {"/EE": "EE", "/ee": "ee"},
        )

    def test_var_name_without_collisions_is_unchanged(self):
        for collisions in ([], {}, None):
            self.assertEqual(
                self.mod.filetree_var_name("controller_credentials", "RH Insights", "password", "vaulted", "Default", collisions),
                "vaulted_controller_credentials_rh_insights_password",
            )

    def test_as_var_passes_scope_and_collisions(self):
        collisions = {"Org A/GitHub": "org_a_github", "Org B/GitHub": "org_b_github"}
        result = self.mod.filetree_as_var("", "controller_credentials", "GitHub", "password", True, "vault", "Org A", collisions)
        self.assertEqual(result, "{{ vault_controller_credentials_org_a_github_password }}")

    def test_filter_module_registers_collisions_filter(self):
        self.assertIn("filetree_var_collisions", self.mod.FilterModule().filters())


if __name__ == "__main__":
    unittest.main()
