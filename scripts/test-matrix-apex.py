import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1]
        / "plugins/lingmind-operator/skills/lingmind-operator-daily-release/scripts"
    ),
)
import apex


class MatrixApex(unittest.TestCase):
    def setUp(self):
        self.env = "a" * 24
        self.matrix = Mock()
        self.matrix.apex_gateway_base.return_value = apex.ORIGIN + "/api/v1/gateway"
        self.matrix.http_json.return_value = (
            200,
            None,
            None,
            dict(id=self.env, isActive=True, secrets="private"),
        )
        for m in (
            patch.object(apex, "matrix_client", return_value=self.matrix),
            patch.object(
                apex.business,
                "login_session",
                return_value={"access_token": "test-only"},
            ),
        ):
            m.start()
            self.addCleanup(m.stop)

    def test_auth_and_minimal_output(self):
        result = apex.run("alpha", self.env, "apex-env-get")
        args, kwargs = self.matrix.http_json.call_args
        self.assertEqual(
            args, ("GET", apex.ORIGIN + "/api/v1/gateway/environments/" + self.env)
        )
        self.assertEqual(kwargs["headers"], {"Authorization": "Bearer test-only"})
        self.assertEqual(set(result), {"code", "authenticated", "environmentId"})

    def test_denied_does_not_retry_or_leak(self):
        self.matrix.http_json.return_value = (401, None, "private", None)
        with self.assertRaisesRegex(SystemExit, "HTTP 401") as error:
            apex.run("alpha", self.env, "apex-service-install")
        self.assertNotIn("private", str(error.exception))
        self.assertEqual(self.matrix.http_json.call_count, 1)

    def test_target_drift(self):
        with self.assertRaises(ValueError):
            apex.run("alpha", "b" * 24, "apex-service-install")
        self.assertEqual(self.matrix.http_json.call_count, 1)

    def test_only_coordinated_tags(self):
        data = dict(
            components={
                k: dict(image=dict(tag="2.2-b1"))
                for k in ["gateway", "media", "mqttOperator", "mqttClient"]
            }
        )
        current = json.dumps(data)
        apex.validate_change(current, current.replace("2.2-b1", "2.2-b2"))
        with self.assertRaises(ValueError):
            apex.validate_change(current, current.replace("2.2-b1", "2.2-b2", 1))
        with self.assertRaises(ValueError):
            apex.validate_change(
                current, current.replace("2.2-b1", "2.2-b2").replace("gateway", "wrong")
            )


if __name__ == "__main__":
    unittest.main()
