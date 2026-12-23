import sys
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1]
        / "plugins/lingmind-operator/skills/lingmind-operator-daily-release/scripts"
    ),
)
import vertex_verify as v


class Vertex(unittest.TestCase):
    def setUp(self):
        self.tag = "2.2-b42"
        self.images = []
        self.deps = {}
        self.brokers = []
        self.pods = []
        self.before = dict(environmentId="env", clients={})
        for key in v.release.IMAGES["vertex"]:
            self.images.append(
                dict(
                    repository=v.release.REGISTRY + key,
                    imageTag=self.tag,
                    registryManifestDigest="sha256:" + str(len(self.images) + 1) * 64,
                )
            )
        for name, container in v.FIXED.items():
            self.add(name, container)

    def add(self, name, container, broker=None):
        key = v.CLIENT if broker else name
        row = next(
            i for i in self.images if i["repository"] == v.release.REGISTRY + key
        )
        c = dict(name=container, image=row["repository"] + ":" + self.tag)
        labels = {"app": name}
        meta = dict(name=name, generation=1, labels=labels)
        if name == v.PARENT:
            c.update(
                env=[
                    dict(name="IMAGE_TAG", value=self.tag),
                    dict(name="IMAGE_REPOSITORY", value=v.release.REGISTRY.rstrip("/")),
                ]
            )
        if broker:
            self.before["clients"][name] = broker
            mode = "project" if name.startswith("mqtt-client-") else "discovery"
            self.brokers.append(
                dict(
                    metadata=dict(name=broker),
                    spec=dict(
                        mode=mode, brokerId="a", endpointId="b", image=c["image"]
                    ),
                )
            )
            labels.update({"app": "mqtt-client", v.BROKER_LABEL: broker})
            meta.update(
                ownerReferences=[dict(kind="MQTTBroker", name=broker, controller=True)]
            )
        spec = dict(containers=[c])
        self.deps[name] = dict(
            metadata=meta,
            spec=dict(
                replicas=1, selector=dict(matchLabels=labels), template=dict(spec=spec)
            ),
            status=dict(
                observedGeneration=1,
                replicas=1,
                updatedReplicas=1,
                availableReplicas=1,
                readyReplicas=1,
            ),
        )
        self.pods.append(
            dict(
                metadata=dict(uid=name, labels=labels),
                spec=spec,
                status=dict(
                    phase="Running",
                    conditions=[dict(type="Ready", status="True")],
                    containerStatuses=[
                        dict(
                            name=container,
                            ready=True,
                            state=dict(running={}),
                            restartCount=0,
                            imageID=row["repository"]
                            + "@"
                            + row["registryManifestDigest"],
                        )
                    ],
                ),
            )
        )

    def verify(self):
        return v.verify(
            ("env", self.deps, self.brokers, self.pods), self.images, self.before
        )

    def test_no_clients(self):
        self.assertFalse(self.verify()["mqttClientsVerified"])

    def test_both_kinds(self):
        self.add("mqtt-client-a", "mqtt-client", "mqtt-broker-a")
        self.add("mqtt-discovery-b", "mqtt-client", "mqtt-discovery-b")
        self.assertTrue(self.verify()["mqttClientsVerified"])

    def test_lost_all_clients(self):
        self.before["clients"]["mqtt-client-a"] = "mqtt-broker-a"
        with self.assertRaises(ValueError):
            self.verify()

    def test_stale_image_despite_correct_tag(self):
        self.add("mqtt-client-a", "mqtt-client", "mqtt-broker-a")
        self.pods[-1]["status"]["containerStatuses"][0]["imageID"] = (
            "sha256:" + "0" * 64
        )
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_discovery(self):
        self.add("mqtt-discovery-b", "mqtt-client", "mqtt-discovery-b")
        del self.deps["mqtt-discovery-b"]
        with self.assertRaises(ValueError):
            self.verify()

    def test_pending_rollout(self):
        self.deps[v.PARENT]["status"]["readyReplicas"] = 0
        with self.assertRaises(ValueError):
            self.verify()

    def test_restart_changes_evidence(self):
        first = self.verify()
        self.pods[-1]["status"]["containerStatuses"][0]["restartCount"] += 1
        self.assertNotEqual(first, self.verify())

    def test_old_schema_uses_config(self):
        def invoke(tool, args):
            return {
                "environments_list": [dict(id="env", code="alpha")],
                "environment_get": dict(
                    id="env", code="alpha", name="A", isActive=True
                ),
                "operator_capabilities_list": [],
                "service_deploy_configs_list": [],
                "k8s_namespaces_list": {},
            }[tool]

        tools = {"operator_capabilities_list": {"inputSchema": {"properties": {}}}}
        result = v.daily.preflight("alpha", tools, invoke)
        self.assertFalse(result["mqttPlanSchema"])
        self.assertEqual(result["vertexReleaseMode"], "apex-service-install")


if __name__ == "__main__":
    unittest.main()
