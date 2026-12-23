from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1]
        / "plugins/lingmind-operator/skills/lingmind-operator-daily-release/scripts"
    ),
)
import daily as d


class Daily(unittest.TestCase):
    def test_scope(self):
        with self.assertRaises(ValueError):
            d.preflight("s11", {}, Mock(return_value=[dict(code="s11")]))


class PostDeploy(unittest.TestCase):
    def setUp(self):
        self.work = dict(kind="Deployment", name="demo", namespace="ns", generation=4)
        self.params = dict(
            imageTag="v2",
            namespace="ns",
            service="demo",
            container="web",
            configRevision="cfg",
        )
        self.plan = dict(
            planId="one",
            environmentId="alpha-id",
            action="service.workload.upgrade",
            parameters=self.params,
            state="succeeded",
            resultSummary=dict(
                image=dict(repository="r/demo", image="r/demo:v2", container="web"),
                workload=self.work,
                workloadVerified=True,
                imageVerified=True,
                rolloutVerified=True,
                configRevision="cfg",
            ),
        )
        self.diag = dict(
            status=dict(
                ready=True,
                workload=dict(
                    self.work,
                    replicas=1,
                    observedGeneration=4,
                    availableReplicas=1,
                    readyReplicas=1,
                    updatedReplicas=1,
                ),
            ),
            eventsTruncated=False,
            podsTruncated=False,
            events=[],
            pods=[
                dict(
                    phase="Running",
                    name="pod",
                    containers=[dict(name="web", ready=True, restartCount=0)],
                )
            ],
        )

    def check(self):
        call = Mock(side_effect=[self.plan, self.diag])
        result = d.verify_plan("alpha-id", "one", "v2", "", call)
        self.assertTrue(
            all(
                c.args[0] in ("service_upgrade_status", "service_diagnostics_get")
                for c in call.call_args_list
            )
        )
        return result["verified"]

    def test_ready(self):
        self.assertTrue(self.check())
        self.diag["pods"][0]["containers"][0]["ready"] = False
        self.assertFalse(self.check())

    def test_preview(self):
        self.plan["state"] = "prepared"
        self.params["requiresAgentUpgrade"] = True
        self.assertFalse(self.check())

    def test_wrong_version(self):
        self.params["imageTag"] = "old"
        with self.assertRaises(ValueError):
            self.check()

    def test_drift(self):
        self.diag["status"]["workload"]["generation"] = 5
        self.assertFalse(self.check())

    def test_partial(self):
        self.diag["podsTruncated"] = True
        self.assertFalse(self.check())

    def test_wrong_target(self):
        self.plan["environmentId"] = "other"
        with self.assertRaises(ValueError):
            self.check()


if __name__ == "__main__":
    unittest.main()
