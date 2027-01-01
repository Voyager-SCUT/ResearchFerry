"""仅使用虚构参数和内存中的 gcloud 替身。运行 python -B -m unittest discover -s admin。"""

import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

if __package__:
    from . import identity
else:
    import identity


ARGS = ("example-test-42", "123000000000", "Example-Author", "1234", "ExamplePaper", "5678")


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.runner = self.enterContext(patch.object(identity.subprocess, "run", side_effect=self.fake))
        self.enterContext(patch.object(identity.time, "sleep"))
        self.p = identity.plan(*ARGS)
        self.writes = []
        self.pool = self.provider = self.account = None
        self.policy = {"etag": "test-version"}
        self.project_policy = {}
        self.keys = []
        self.apis = {"iam.googleapis.com", "iamcredentials.googleapis.com",
                     "sts.googleapis.com", "drive.googleapis.com", "cloudresourcemanager.googleapis.com"}

    def fake(self, cmd, **kwargs):
        self.assertEqual(cmd[:4], ["gcloud", "--quiet", "--verbosity=error", "--project=" + ARGS[0]])
        args = cmd[4:-1]
        if cmd[-1] == "--format=none":
            self.writes.append(args)
        flags = dict(x.split("=", 1) for x in args if x.startswith("--") and "=" in x)
        active = {"state": "ACTIVE", "description": flags.get("--description")}
        p = self.p
        data = None
        match args:
            case ["projects", "describe", _]:
                data = {"projectId": ARGS[0], "projectNumber": ARGS[1], "lifecycleState": "ACTIVE"}
            case ["projects", "get-iam-policy", _]:
                data = self.project_policy
            case ["services", "list", "--enabled"]:
                data = [{"config": {"name": name}} for name in self.apis]
            case ["iam", "workload-identity-pools", "list", *_]:
                data = [self.pool] if self.pool else []
            case ["iam", "workload-identity-pools", "create", name, *_]:
                self.assertEqual(name, p["pool_id"])
                self.pool = dict(active, name=p["pool"])
            case ["iam", "workload-identity-pools", "describe", *_]:
                data = self.pool
            case ["iam", "workload-identity-pools", "providers", "list", *_]:
                data = [self.provider] if self.provider else []
            case ["iam", "workload-identity-pools", "providers", "create-oidc", name, *_]:
                self.assertEqual(name, p["provider_id"])
                self.assertEqual(flags["--workload-identity-pool"], p["pool_id"])
                mapping = dict(pair.split("=", 1) for pair in flags["--attribute-mapping"].split(","))
                self.assertEqual(mapping["google.subject"], "assertion.repository_id")
                self.assertEqual(len(mapping), 10)
                self.assertEqual(set(mapping.values()),
                                 {part.split("==")[0] for part in p["condition"].split(" && ")})
                self.assertEqual(flags["--issuer-uri"], "https://token.actions.githubusercontent.com")
                self.provider = dict(active, name=p["provider"], oidc={"issuerUri": flags["--issuer-uri"]},
                                     attributeMapping=mapping,
                                     attributeCondition=flags["--attribute-condition"])
            case ["iam", "workload-identity-pools", "providers", "describe", *_]:
                data = self.provider
            case ["iam", "service-accounts", "list"]:
                data = [self.account] if self.account else []
            case ["iam", "service-accounts", "create", name, *_]:
                self.assertEqual(name, "paper-5678")
                self.account = dict(email=p["service_account"], projectId=ARGS[0],
                                    description=flags["--description"])
            case ["iam", "service-accounts", "describe", _]:
                data = self.account
            case ["iam", "service-accounts", "keys", "list", _, "--managed-by=user"]:
                data = self.keys
            case ["iam", "service-accounts", "get-iam-policy", _]:
                data = self.policy
            case ["iam", "service-accounts", "set-iam-policy", email, file]:
                self.assertEqual(email, p["service_account"])
                self.policy = json.loads(Path(file).read_text(encoding="utf-8"))
            case _:
                self.fail(f"意外命令 {args}")
        return SimpleNamespace(returncode=0, stdout=json.dumps(data), stderr="")

    def test_claims_and_isolation(self):
        p = self.p
        self.assertTrue(all(isinstance(v, str) for v in p.values()))
        self.assertEqual(p["member"], "principal://iam.googleapis.com/" + p["pool"] + "/subject/5678")
        self.assertEqual(p["provider"], p["pool"] + "/providers/github-5678")
        self.assertEqual(set(p["condition"].split(" && ")), {
            "assertion.repository_id=='5678'", "assertion.repository_owner_id=='1234'",
            "assertion.actor_id=='1234'", "assertion.actor=='Example-Author'",
            "assertion.repository_owner=='Example-Author'", "assertion.event_name=='push'",
            "assertion.repository=='Example-Author/ExamplePaper'",
            "assertion.repository_visibility=='private'", "assertion.ref=='refs/heads/research-cloud'",
            "assertion.workflow_ref=='Example-Author/ExamplePaper/.github/workflows/reproduce.yml"
            "@refs/heads/research-cloud'",
        })
        other = identity.plan(*ARGS[:-1], "5679")
        for key in ("service_account", "pool", "provider", "member"):
            self.assertNotEqual(p[key], other[key])
        self.runner.assert_not_called()

    def test_invalid_inputs_are_offline(self):
        for index, value in enumerate(("--project=x", "2.5", "x' || true", "0", "other/repo", "*")):
            with self.subTest(index=index), self.assertRaises(ValueError):
                identity.ensure(*ARGS[:index], value, *ARGS[index+1:])
        self.runner.assert_not_called()

    def test_create_readback_and_repeat(self):
        self.assertEqual(identity.ensure(*ARGS), self.p)
        self.assertEqual(len(self.writes), 4)
        self.assertEqual(self.policy, {"etag": "test-version", "bindings": [
            {"role": "roles/iam.workloadIdentityUser", "members": [self.p["member"]]}]})
        self.writes.clear()
        self.assertEqual(identity.ensure(*ARGS), self.p)
        self.assertFalse(self.writes)

    def test_preflight(self):
        with self.assertRaisesRegex(RuntimeError, "项目"):
            identity.ensure(ARGS[0], "123", *ARGS[2:])
        self.apis.remove("drive.googleapis.com")
        with self.assertRaisesRegex(RuntimeError, "drive.googleapis.com"):
            identity.ensure(*ARGS)
        self.assertFalse(self.writes)

    def test_missing_etag_stops_before_other_creates(self):
        identity.ensure(*ARGS)
        self.writes.clear()
        self.pool = self.provider = None
        self.policy = {}
        with self.assertRaisesRegex(RuntimeError, "etag"):
            identity.ensure(*ARGS)
        self.assertFalse(self.writes)

    def test_conflicts_are_never_repaired(self):
        identity.ensure(*ARGS)
        self.writes.clear()
        for obj, change in (
            (self.account, {"disabled": True}),
            (self.pool, {"description": "other"}),
            (self.provider, {"attributeCondition": "true"}),
            (self.provider["oidc"], {"allowedAudiences": ["other"]}),
            (self.policy, {"bindings": [{"role": "roles/owner", "members": ["allUsers"]}]}),
            (self.project_policy, {"bindings": [{"members": ["serviceAccount:" + self.p["service_account"]]}]}),
        ):
            with self.subTest(change=change), patch.dict(obj, change), self.assertRaises(RuntimeError):
                identity.ensure(*ARGS)
        self.keys.append({"keyType": "USER_MANAGED"})
        with self.assertRaisesRegex(RuntimeError, "密钥"):
            identity.ensure(*ARGS)
        self.assertFalse(self.writes)


if __name__ == "__main__":
    unittest.main()
