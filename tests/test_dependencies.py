"""Acceptance tests for dependency-aware selection."""

import json
import sys
import unittest

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from dependency_resolver import resolve_dependencies


class DependencyTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.suites = json.loads(
            (ROOT / "tests/registry.json").read_text()
        )["suites"]

    def resolve(self, *files):
        return resolve_dependencies(files, self.suites)

    def ids(self, *files):
        return set(self.resolve(*files)["selected_ids"])

    def test_direct_unit_mapping(self):
        self.assertEqual(
            self.ids("tests/test_lambda.py"),
            {"unit.monitor"}
        )

    def test_direct_integration_mapping(self):
        self.assertEqual(
            self.ids("tests/integration/test_s3_security.sh"),
            {"integration.s3"}
        )

    def test_monitor_dependencies(self):
        ids = self.ids("app/lambda_function.py")
        self.assertIn("unit.monitor", ids)
        self.assertIn("unit.handler", ids)
        self.assertIn("unit.notifications", ids)

    def test_dashboard_dependencies(self):
        ids = self.ids("app/dashboard.py")
        self.assertIn("unit.dashboard", ids)
        self.assertIn("unit.aggregation", ids)
        self.assertIn("unit.jwt", ids)
        self.assertNotIn("unit.monitor", ids)

    def test_cloudfront_dependencies(self):
        ids = self.ids("terraform/cloudfront.tf")
        self.assertIn("validation.terraform-config", ids)
        self.assertIn("integration.s3", ids)
        self.assertIn("integration.cloudfront-legacy", ids)

    def test_cognito_dependencies(self):
        ids = self.ids("terraform/cognito.tf")
        self.assertIn("integration.cognito", ids)
        self.assertIn("unit.jwt", ids)

    def test_documentation_only(self):
        result = self.resolve("docs/architecture.md")
        self.assertEqual(result["selected_ids"], [])
        self.assertEqual(
            result["ignored_files"], ["docs/architecture.md"]
        )

    def test_empty_changes(self):
        self.assertEqual(self.ids(), set())

    def test_unknown_file_fallback(self):
        result = self.resolve("app/new_component.py")
        self.assertIn(
            "app/new_component.py", result["fallback_files"]
        )
        self.assertIn("unit.monitor", result["selected_ids"])
        self.assertIn("unit.dashboard", result["selected_ids"])

    def test_shared_requirements(self):
        ids = self.ids("requirements.txt")
        self.assertIn("unit.monitor", ids)
        self.assertIn("unit.dashboard", ids)
        self.assertNotIn("benchmark.dashboard-api", ids)

    def test_registry_change(self):
        ids = self.ids("tests/registry.json")
        self.assertIn("unit.git-changes", ids)
        self.assertIn("validation.terraform-config", ids)

    def test_duplicate_prevention(self):
        result = self.resolve(
            "app/dashboard.py",
            "app/dashboard.py",
            "tests/test_dashboard.py",
        )
        ids = result["selected_ids"]
        self.assertEqual(len(ids), len(set(ids)))

    def test_multiple_components(self):
        ids = self.ids(
            "app/dashboard.py", "app/lambda_function.py"
        )
        self.assertIn("unit.dashboard", ids)
        self.assertIn("unit.monitor", ids)

    def test_runner_dependency(self):
        self.assertIn(
            "unit.git-changes",
            self.ids("scripts/git_changes.py")
        )

    def test_frontend_coverage_gap(self):
        result = self.resolve("app/index.html")
        self.assertIn(
            "app/index.html", result["local_coverage_gaps"]
        )

    def test_fallback_excludes_privileged_suites(self):
        ids = self.ids("unknown.py")
        self.assertNotIn("security.cognito-iam", ids)
        self.assertNotIn("security.cognito-pkce", ids)
        self.assertNotIn("benchmark.dashboard-api", ids)

    def test_disabled_direct_suite_preserved(self):
        self.assertIn(
            "integration.cloudfront-legacy",
            self.ids("tests/integration/test_cloudfront.sh")
        )


if __name__ == "__main__":
    unittest.main()
