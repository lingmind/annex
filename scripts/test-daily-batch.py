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
import gates
import json
import business
import daily
import release


class Simulation(unittest.TestCase):
    def setUp(self):
        self.commits = {s: "a" * 40 for s in daily.SERVICES}
        self.services = {
            s: dict(
                gitCommit=sha,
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
        self.work = batch.targets(self.commits, self.services)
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
                for r in self.services["vertex"]["registryImages"]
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
            sum(len(v["registryImages"]) for v in self.services.values()), 10
        )

    def test_missing_client(self):
        self.services["vertex"]["registryImages"].pop()
        with self.assertRaises(ValueError):
            batch.targets(self.commits, self.services)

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

    def test_wrong_commit(self):
        self.services["crux"]["gitCommit"] = "b" * 40
        with self.assertRaises(ValueError):
            batch.targets(self.commits, self.services)

    def artifacts(self, temp):
        path = Path(temp) / "artifacts.json"
        path.write_text(json.dumps(dict(services=self.services)))
        return path

    def manifest(self, repo, tag):
        return next(i for b in self.services.values() for i in b["registryImages"]
                    if i["repository"] == release.REGISTRY + repo)

    def test_registry_drift(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(
            release, "snapshot", return_value=self.commits
        ), patch.object(release, "manifest", return_value={}):
            root = Path(temp) / "batch"
            with self.assertRaisesRegex(ValueError, "registry drift"):
                release.run("lock", root, self.artifacts(temp))
            self.assertFalse(root.exists())

    def test_main_drift(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(
                release,
                "snapshot",
                side_effect=[self.commits, dict(self.commits, onyx="b" * 40)],
            ),
            patch.object(release, "manifest", side_effect=self.manifest),
        ):
            root = Path(temp) / "batch"
            with self.assertRaises(ValueError):
                release.run("lock", root, self.artifacts(temp))
            self.assertFalse(root.exists())

    def test_lock_and_verify(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(release, "snapshot", return_value=self.commits),
            patch.object(release, "manifest", side_effect=self.manifest),
        ):
            root = Path(temp) / "batch"
            release.run("lock", root, self.artifacts(temp))
            release.run("verify", root)
            p = root / "release-lock.json"
            p.write_text(
                p.read_text().replace("sha256:" + "1" * 64, "sha256:" + "a" * 64)
            )
            with self.assertRaises(ValueError):
                release.run("verify", root)

    def test_batch_review(self):
        self.simulate(True)

    def test_migration_failure_stops_batch(self):
        self.simulate(False)

    def simulate(self, complete):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "release-lock.json").write_text(
                json.dumps(dict(batch=self.work["batch"], services=self.services))
            )
            (root / "source-lock.json").write_text(
                json.dumps(dict(commits=self.commits))
            )
            previous = root / "previous"
            previous.mkdir()
            services = json.loads(json.dumps(self.services))
            services["radix"]["imageTag"] = "2.2-b10"
            services["radix"]["registryImages"][0]["imageTag"] = "2.2-b10"
            (previous / "release-lock.json").write_text(
                json.dumps(dict(services=services))
            )
            (previous / "source-lock.json").write_bytes(
                (root / "source-lock.json").read_bytes()
            )
            plans = {}
            for n in gates.ORDER:
                plan = self.invoke("service_upgrade_status", dict(planId=n))
                plan.update(
                    state="prepared",
                    risk="high",
                    requiredPermission="service.deploy",
                    impact="rollout",
                    planHash="hash-" + n,
                    expiresAt="2099-01-01T00:00:00.000000001Z",
                    preconditions=dict(
                        resourceVersion="1",
                        currentImage="harbor.lingmind.cn/lingmind/radix:2.2-b10"
                        if n == "radix-app"
                        else "other:old",
                    ),
                )
                plans[n] = plan

            def save():
                for n, plan in plans.items():
                    (root / ("preview-" + n + ".json")).write_text(
                        json.dumps(dict(plan=plan, confirmationToken="private"))
                    )

            save()

            def read(tool, args):
                if tool == "service_upgrade_status":
                    return plans[args["planId"]]
                return self.invoke(tool, args)

            def check():
                return gates.review(root, previous, root, "env", read)

            with patch.object(
                gates, "migrations", return_value={"migration": "checksum"}
            ):
                with self.assertRaisesRegex(ValueError, "mismatched plan"):
                    check()
                plans["radix-app"]["parameters"]["radixMigration"] = True
                save()
                result = check()
                self.assertNotIn("private", json.dumps(result))
                submitted = []

                def send(data):
                    n = data["planId"]
                    submitted.append(n)
                    plans[n]["state"] = "succeeded"
                    if n == "radix-app":
                        plans[n]["resultSummary"].update(
                            radixPreVerified=True, radixPostVerified=complete
                        )

                with self.assertRaisesRegex(ValueError, "approval"):
                    gates.execute(root, result, "bad", read, send)
                self.assertFalse(submitted)
                plans["crux-app"]["expiresAt"] = "2020-01-01T00:00:00Z"
                save()
                with self.assertRaisesRegex(ValueError, "expired"):
                    check()
                plans["crux-app"]["expiresAt"] = "2099-01-01T00:00:00.000000001Z"
                save()
                result = check()
                if complete:
                    gates.execute(root, result, result["reviewId"], read, send)
                    self.assertEqual(submitted, list(gates.ORDER))
                    with self.assertRaises(ValueError):
                        gates.execute(root, result, result["reviewId"], read, send)
                    self.assertEqual(submitted, list(gates.ORDER))
                else:
                    with self.assertRaisesRegex(ValueError, "rollout"):
                        gates.execute(root, result, result["reviewId"], read, send)
                    self.assertEqual(submitted, list(gates.ORDER[:4]))

    def test_missing_post_migration_blocks_onyx(self):
        def read(tool, args):
            row = self.invoke(tool, args)
            if tool == "service_upgrade_status" and args["planId"] == "radix-app":
                row["parameters"]["radixMigration"] = True
                row["resultSummary"]["radixPreVerified"] = True
            return row

        with self.assertRaises(ValueError):
            batch.audit("env", self.work, self.ids, read, self.vertex)

    def test_detect_real_git_migration(self):
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return (
                    subprocess.check_output(
                        [
                            "git",
                            "-C",
                            tmp,
                            "-c",
                            "user.name=Test",
                            "-c",
                            "user.email=test@example.org",
                            "-c",
                            "commit.gpgsign=false",
                            *args,
                        ]
                    )
                    .decode()
                    .strip()
                )

            git("init", "-q")
            git("commit", "--allow-empty", "-qm", "base")
            base = git("rev-parse", "HEAD")
            file = root / "database/post-schema-migrations/202612230001_test.sql"
            file.parent.mkdir(parents=True)
            file.write_text("SELECT 1;")
            git("add", ".")
            git("commit", "-qm", "migration")
            new = git("rev-parse", "HEAD")
            self.assertEqual(
                list(gates.migrations(root, base, new)), [str(file.relative_to(root))]
            )
            file.write_text("SELECT 2;")
            git("commit", "-qam", "rewrite")
            with self.assertRaises(ValueError):
                gates.migrations(root, new, git("rev-parse", "HEAD"))

    def test_login_gate(self):
        self.assertFalse(business.passed([dict(http=401, shapePassed=True)] * 11))
        self.assertFalse(business.passed([dict(http=200, shapePassed=False)] * 11))


if __name__ == "__main__":
    unittest.main()
