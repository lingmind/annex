import runpy
import unittest
from pathlib import Path
from unittest.mock import Mock

root = Path(__file__).resolve().parents[1]
check = runpy.run_path(str(root / "plugins/lingmind-operator/skills/lingmind-operator-backup-restore/scripts/backup_check.py"))["backup_check"]


class PreflightTest(unittest.TestCase):
    def setUp(self):
        self.env = dict(id="example", isActive=True)
        self.props = {}
        self.tools = {"operator_capabilities_list": {"inputSchema": {"properties": self.props}},
                      "backup_targets_list": {}, "backup_run_plan": {}, "k8s_namespaces_list": {},
                      "k8s_workloads_list": {}, "service_deploy_configs_list": {}}

    def run_check(self, *results):
        invoke = Mock(side_effect=[self.env, *results])
        report = check("example", "demo", self.tools, invoke)
        for call in invoke.call_args_list:
            self.assertTrue(call.args[0].endswith(("_list", "_get")))
            if call.args[0] != "operator_capabilities_list" or self.props:
                self.assertEqual(call.args[1]["environmentId"], "example")
        return report

    def test_static_catalog_does_not_imply_readiness(self):
        for coverage, expected in [("cluster_namespaces", False), ("policy", None)]:
            r = self.run_check([dict(name="backup.run", available=True)], [dict(service="demo")], [],
                               dict(items=[], coverage=coverage))
            self.assertIsNone(r["backupAvailable"])
            self.assertIs(r["runnerReady"], expected)
            self.assertFalse(r["runnerConfig"])
            self.assertEqual(r["targetCount"], 1)

    def test_live_denial_stops(self):
        self.props["environmentId"] = {}
        r = self.run_check([dict(name="backup.run", available=False)])
        self.assertIs(r["backupAvailable"], False)
        self.assertIsNone(r["targetCount"])

    def test_second_page(self):
        r = self.run_check([], [], [], {"items": [], "continue": "next"},
                           dict(items=[dict(name="matrix")]),
                           dict(items=[dict(kind="Deployment", name="matrix-backup-runner", availableReplicas=1)]))
        self.assertTrue(r["runnerReady"])

    def test_mismatch_and_incomplete(self):
        with self.assertRaises(RuntimeError):
            self.run_check([], [], [], dict(items=[], truncated=True))
        self.env["id"] = "other"
        with self.assertRaises(RuntimeError):
            self.run_check()


if __name__ == "__main__":
    unittest.main()
