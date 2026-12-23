from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1]
        / "plugins/lingmind-operator/skills/lingmind-operator-daily-release/scripts"
    ),
)
import daily as d


class Daily(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.row = dict(
            buildNumber=1,
            building=False,
            result="SUCCESS",
            gitCommit=self.sha,
            imageTag="2.2-b1",
            parameters=d.parameters("cortex"),
        )
        self.state = dict(
            buildable=True,
            inQueue=False,
            builds=[dict(number=1, building=False)],
            property=[
                dict(
                    parameterDefinitions=[
                        dict(name=n)
                        for n in list(self.row["parameters"])
                        + ["REGISTRY", "TRAIN_VARIANT"]
                    ]
                )
            ],
        )
        self.cli = Mock(return_value=self.row)
        patcher = patch.multiple(
            d,
            cli=self.cli,
            job_state=Mock(return_value=self.state),
            main_sha=Mock(return_value=self.sha),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_no_submit_for_matching(self):
        d.jenkins("cortex", self.sha)
        self.assertEqual(self.cli.call_count, 1)

    def test_wrong_branch_or_component(self):
        for field, val in [
            ("BRANCH", "dev"),
            ("COMPONENT", "train"),
            ("DEPLOY", "true"),
            ("APEX_ENV_IDS", "test"),
        ]:
            row = dict(
                self.row, parameters=dict(self.row["parameters"], **{field: val})
            )
            self.assertFalse(d.matches(row, self.sha, "cortex"))

    def test_submit_once(self):
        self.cli.side_effect = [
            dict(self.row, result="FAILURE"),
            dict(buildNumber=1),
            self.row,
        ]
        d.jenkins("cortex", self.sha)
        args = self.cli.call_args_list[1].args
        self.assertIn("BRANCH=main", args)
        self.assertIn("COMPONENT=infer", args)
        self.assertEqual(
            sum("jenkins-build" in c.args for c in self.cli.call_args_list), 1
        )

    def test_block_busy_changed_or_unknown(self):
        with self.assertRaises(ValueError):
            d.jenkins("cortex", "b" * 40)
        self.state["inQueue"] = True
        with self.assertRaises(ValueError):
            d.jenkins("cortex", self.sha)
        self.state["inQueue"] = False
        self.state["property"] = []
        with self.assertRaises(ValueError):
            d.jenkins("cortex", self.sha)
        self.assertFalse(
            any("jenkins-build" in c.args for c in self.cli.call_args_list)
        )

    def test_scope(self):
        with self.assertRaises(ValueError):
            d.parameters("apex")
        with self.assertRaises(ValueError):
            d.preflight("s11", {}, Mock(return_value=[dict(code="s11")]))
        self.assertEqual(d.parameters("crux")["DEPLOY"], "false")
        self.assertEqual(d.parameters("vertex")["COMPONENT"], "all")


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
