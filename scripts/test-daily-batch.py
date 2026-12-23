import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1]
        / "plugins/lingmind-operator/skills/lingmind-operator-daily-release/scripts"
    ),
)
import batch
import business
import daily
import release


class Simulation(unittest.TestCase):
    def setUp(self):
        self.commits = {s: "a" * 40 for s in daily.SERVICES}
        self.builds = {
            s: dict(
                gitCommit=sha,
                result="SUCCESS",
                building=False,
                buildNumber=11,
                parameters=daily.parameters(s),
                checkoutRefs=["refs/remotes/origin/main"],
                imageTag="2.2-b11",
                registryImages=[
                    dict(
                        repository=release.REGISTRY + repo,
                        imageTag="2.2-b11",
                        registryManifestDigest="sha256:" + str(i) * 64,
                    )
                    for i, repo in enumerate(release.IMAGES.get(s, [s]), 1)
                ],
            )
            for s, sha in self.commits.items()
        }
        self.work = batch.targets(self.commits, self.builds)
        self.ids = {n: n for n in self.work["targets"]}
        self.vertex = dict(
            batch=self.work["batch"],
            code="alpha",
            environmentId="env",
            verified=True,
            tag="2.2-b11",
            stableSeconds=62,
            clients={},
            mqttClientsVerified=False,
            clientStatus="no_managed_clients",
            workloads={
                r["repository"].split("/")[-1]: dict(
                    digest=r["registryManifestDigest"], pods={"uid": 0}
                )
                for r in self.builds["vertex"]["registryImages"]
                if not r["repository"].endswith("mqtt-client")
            },
        )

    def invoke(self, k, args):
        if k == "service_upgrade_status":
            name = args["planId"]
        elif k == "service_diagnostics_get":
            name = args["service"]
        else:
            self.fail("unexpected operation")
        e = self.work["targets"][name]
        p = dict(
            e["params"],
            configService=e["configService"],
            container=e["container"],
            configRevision="1",
        )
        repo = release.REGISTRY + (
            name
            if p["configService"] == "vertex"
            else "cortex-infer"
            if name == "cortex-infer"
            else p["configService"]
        )
        w = dict(kind="Deployment", namespace=p["namespace"], name=name, generation=3)
        if k == "service_diagnostics_get":
            return dict(
                status=dict(
                    ready=True,
                    workload=dict(
                        w,
                        replicas=1,
                        availableReplicas=1,
                        readyReplicas=1,
                        updatedReplicas=1,
                        observedGeneration=3,
                    ),
                ),
                pods=[
                    dict(
                        name="pod",
                        phase="Running",
                        containers=[
                            dict(ready=True, restartCount=0, name=p["container"])
                        ],
                    )
                ],
                events=[],
                eventsTruncated=False,
                podsTruncated=False,
            )
        result = dict(
            configRevision="1",
            imageVerified=True,
            rolloutVerified=True,
            workloadVerified=True,
            workload=w,
            image=dict(
                repository=repo,
                container=p["container"],
                image=repo + ":" + p["imageTag"] + "@" + p["imageDigest"],
            ),
        )
        return dict(
            state="succeeded",
            action="service.workload.upgrade",
            environmentId="env",
            planId=name,
            parameters=p,
            resultSummary=result,
        )

    def test_full_batch(self):
        self.assertEqual(
            len(
                batch.audit("env", self.work, self.ids, self.invoke, self.vertex)[
                    "deployments"
                ]
            ),
            11,
        )
        self.assertEqual(
            sum(len(v["registryImages"]) for v in self.builds.values()), 10
        )

    def test_missing_client(self):
        self.builds["vertex"]["registryImages"].pop()
        with self.assertRaises(ValueError):
            batch.targets(self.commits, self.builds)

    def test_stale_client(self):
        self.vertex.update(
            clients={"mqtt-client-x": "mqtt-broker-x"},
            clientStatus="verified",
            mqttClientsVerified=True,
        )
        self.vertex["workloads"]["mqtt-client-x"] = dict(
            pods={"uid": 0}, digest="stale"
        )
        with self.assertRaises(ValueError):
            batch.audit("env", self.work, self.ids, self.invoke, self.vertex)

    def test_missing_workload(self):
        del self.ids["onyx-worker"]
        with self.assertRaises(ValueError):
            batch.audit("env", self.work, self.ids, self.invoke, self.vertex)

    def test_wrong_branch(self):
        self.builds["crux"]["parameters"]["BRANCH"] = "dev"
        with self.assertRaises(ValueError):
            batch.targets(self.commits, self.builds)

    def test_main_drift(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(
                release,
                "snapshot",
                side_effect=[self.commits, dict(self.commits, onyx="b" * 40)],
            ),
            patch.object(release, "collect", side_effect=lambda x: self.builds[x[0]]),
        ):
            root = Path(temp) / "batch"
            with self.assertRaises(ValueError):
                release.run("lock", root)
            self.assertFalse(root.exists())

    def test_lock_and_verify(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(release, "snapshot", return_value=self.commits),
            patch.object(release, "collect", side_effect=lambda x: self.builds[x[0]]),
            patch.object(
                release,
                "manifest",
                side_effect=lambda repo, tag: next(
                    i
                    for b in self.builds.values()
                    for i in b["registryImages"]
                    if i["repository"] == release.REGISTRY + repo
                ),
            ),
        ):
            root = Path(temp) / "batch"
            release.run("lock", root)
            release.run("verify", root)
            p = root / "release-lock.json"
            p.write_text(
                p.read_text().replace("sha256:" + "1" * 64, "sha256:" + "a" * 64)
            )
            with self.assertRaises(ValueError):
                release.run("verify", root)

    def test_login_gate(self):
        self.assertFalse(business.passed([dict(http=401, shapePassed=True)] * 11))
        self.assertFalse(business.passed([dict(http=200, shapePassed=False)] * 11))


if __name__ == "__main__":
    unittest.main()
