"""单篇论文的无密钥身份。plan 纯离线，只有显式调用 ensure 才运行 gcloud。

管理员应先核实 GitHub 个人账号及仓库的数字 ID，使用独立的 Google Cloud 项目。
此模块只核查资源自身及直接项目授权，不审计组织、文件夹或群组的继承权限。
"""

import json
import re
import subprocess
import tempfile
import time
from pathlib import Path


_APIS = {"iam.googleapis.com", "iamcredentials.googleapis.com",
         "sts.googleapis.com", "drive.googleapis.com", "cloudresourcemanager.googleapis.com"}
_ISSUER = "https://token.actions.githubusercontent.com"
_MAPPING = {"google.subject": "assertion.repository_id"}
for _claim in ("repository_owner_id", "actor_id", "repository", "repository_owner", "actor",
               "repository_visibility", "event_name", "ref", "workflow_ref"):
    _MAPPING["attribute." + _claim] = "assertion." + _claim
_ROLE = "roles/iam.workloadIdentityUser"
_REF = "refs/heads/research-cloud"
_POOL = ("iam", "workload-identity-pools")
_PROVIDERS = (*_POOL, "providers")
_SA = ("iam", "service-accounts")
_LOCATION = "--location=global"


def plan(project_id, project_number, owner, owner_id, repo, repo_id) -> dict[str, str]:
    """六个参数均为字符串。owner 是个人登录名，repo 是不含 owner 的仓库名。"""
    for label, value, pattern in (
        ("project_id", project_id, r"[a-z][a-z0-9-]{4,28}[a-z0-9]"),
        ("project_number", project_number, r"[1-9][0-9]{0,19}"),
        ("owner", owner, r"(?=.{1,39}$)[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*"),
        ("owner_id", owner_id, r"[1-9][0-9]{0,19}"),
        ("repo", repo, r"[a-zA-Z0-9_.-]{1,100}"),
        ("repo_id", repo_id, r"[1-9][0-9]{0,19}"),
    ):
        if not isinstance(value, str) or not re.fullmatch(pattern, value) or value in {".", ".."}:
            raise ValueError(f"无效参数 {label}")

    pool_id, provider_id = f"paper-{repo_id}", f"github-{repo_id}"
    pool = f"projects/{project_number}/locations/global/workloadIdentityPools/{pool_id}"
    provider = f"{pool}/providers/{provider_id}"
    claims = {
        "repository_id": repo_id,
        "repository_owner_id": owner_id,
        "actor_id": owner_id,
        "repository": f"{owner}/{repo}",
        "repository_owner": owner,
        "actor": owner,
        "repository_visibility": "private",
        "event_name": "push",
        "ref": _REF,
        "workflow_ref": f"{owner}/{repo}/.github/workflows/reproduce.yml@{_REF}",
    }
    return {
        "service_account": f"paper-{repo_id}@{project_id}.iam.gserviceaccount.com",
        "pool_id": pool_id, "provider_id": provider_id, "pool": pool,
        "provider": provider, "workload_identity_provider": provider,
        "condition": " && ".join(f"assertion.{k}=='{v}'" for k, v in claims.items()),
        "member": f"principal://iam.googleapis.com/{pool}/subject/{repo_id}",
    }


class _Pending(RuntimeError):
    """只允许重试只读核查。"""


def _verify(ok, message):
    if not ok:
        raise RuntimeError(message)


def _read_back(read):
    for delay in (0, 3, 8, 16):
        if delay:
            time.sleep(delay)
        try:
            return read()
        except _Pending:
            if delay == 16:
                raise


def ensure(project_id, project_number, owner, owner_id, repo, repo_id) -> dict[str, str]:
    """预检已有配置，只补建缺项。冲突立即停止，失败后可用同一组参数重新核查。"""
    p = plan(project_id, project_number, owner, owner_id, repo, repo_id)
    email = p["service_account"]
    marker = f"ResearchFerry owner_id={owner_id} repository_id={repo_id}"
    location = (_LOCATION, "--workload-identity-pool=" + p["pool_id"])
    binding = {"role": _ROLE, "members": [p["member"]]}

    def gc(*args, write=False):
        cmd = ["gcloud", "--quiet", "--verbosity=error", "--project=" + project_id,
               *args, "--format=none" if write else "--format=json"]
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=180)
        if result.returncode:
            # 不向日志转发可能含账号、策略或本机路径的原始 CLI 输出。
            reason = re.search(r"\b(NOT_FOUND|PERMISSION_DENIED|SERVICE_DISABLED|"
                               r"ALREADY_EXISTS|UNAVAILABLE|UNAUTHENTICATED|"
                               r"FAILED_PRECONDITION|INVALID_ARGUMENT|ABORTED)\b", result.stderr)
            code = reason[0] if reason else f"exit={result.returncode}"
            error = _Pending if not write and code in {"NOT_FOUND", "UNAVAILABLE"} else RuntimeError
            raise error(f"gcloud {' '.join(args[:2])} {code}")
        if not write:
            return json.loads(result.stdout)

    def rows(*args):
        items = gc(*args)
        _verify(isinstance(items, list) and all(isinstance(x, dict) for x in items),
                "无法核实 gcloud 资源列表")
        return items

    def check_project():
        project = gc("projects", "describe", project_id)
        _verify(project.get("projectId") == project_id
                and str(project.get("projectNumber")) == project_number
                and project.get("lifecycleState") == "ACTIVE", "项目 ID、编号或状态不匹配")
        enabled = {item["config"]["name"] for item in rows("services", "list", "--enabled")}
        _verify(_APIS <= enabled, "请管理员先启用 API " + ", ".join(sorted(_APIS - enabled)))
        policy = gc("projects", "get-iam-policy", project_id)
        for grant in policy.get("bindings", []):
            for member in grant["members"]:
                _verify(member != "serviceAccount:" + email and
                        ("iam.googleapis.com/" + p["pool"] + "/") not in member,
                        "该服务账号或身份池已有项目级直接授权")

    def check_account():
        account = gc(*_SA, "describe", email)
        _verify(account.get("email") == email and account.get("projectId") == project_id
                and account.get("description") == marker and not account.get("disabled"),
                "服务账号不匹配或已停用")
        keys = rows(*_SA, "keys", "list", "--iam-account=" + email, "--managed-by=user")
        _verify(not keys, "服务账号已有用户管理的密钥")
        policy = gc(*_SA, "get-iam-policy", email)
        _verify(policy.get("bindings", []) in ([], [binding]), "服务账号 IAM 授权冲突")
        if not policy.get("bindings"):
            _verify(bool(policy.get("etag")), "缺少 IAM 策略 etag，已停止授权")
        return policy

    def active(resource, name):
        if resource.get("state") == "CREATING":
            raise _Pending("资源仍在创建中")
        _verify(resource.get("name") == name and resource.get("description") == marker
                and resource.get("state") == "ACTIVE" and not resource.get("disabled"),
                "身份池或提供方的归属、名称或状态不匹配")

    def check_pool():
        pool = gc(*_POOL, "describe", p["pool_id"], _LOCATION)
        active(pool, p["pool"])
        _verify(pool.get("mode", "FEDERATION_ONLY") in ("FEDERATION_ONLY", "MODE_UNSPECIFIED"),
                "身份池模式冲突")
        providers = rows(*_PROVIDERS, "list", *location, "--show-deleted")
        if not providers:
            return False
        _verify([x["name"] for x in providers] == [p["provider"]], "身份池存在其他提供方")
        provider = gc(*_PROVIDERS, "describe", p["provider_id"], *location)
        active(provider, p["provider"])
        oidc = provider.get("oidc", {})
        _verify(oidc.get("issuerUri") == _ISSUER and not oidc.get("allowedAudiences")
                and not oidc.get("jwksJson") and provider.get("attributeMapping") == _MAPPING
                and provider.get("attributeCondition") == p["condition"], "OIDC 信任配置冲突")
        return True

    def require_provider():
        if not check_pool():
            raise _Pending("未能确认提供方")

    def require_binding():
        if not check_account().get("bindings"):
            raise _Pending("未能确认服务账号授权")

    # 先核对所有已存在的资源，避免遇到已知冲突后还留下新资源。
    check_project()
    has_account = any(x["email"] == email for x in rows(*_SA, "list"))
    if has_account:
        check_account()
    has_pool = any(x["name"] == p["pool"] for x in rows(*_POOL, "list", _LOCATION, "--show-deleted"))
    if not has_pool:
        gc(*_POOL, "create", p["pool_id"], _LOCATION, "--description=" + marker, write=True)
    if not _read_back(check_pool):
        gc(*_PROVIDERS, "create-oidc", p["provider_id"], *location,
           "--description=" + marker, "--issuer-uri=" + _ISSUER,
           "--attribute-mapping=" + ",".join(f"{k}={v}" for k, v in _MAPPING.items()),
           "--attribute-condition=" + p["condition"], write=True)
    _read_back(require_provider)
    if not has_account:
        gc(*_SA, "create", email.split("@")[0], "--description=" + marker, write=True)
    policy = _read_back(check_account)
    if not policy.get("bindings"):
        # 只在空策略上追加唯一授权，保留服务端 etag，避免覆盖并发改动。
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.json"
            path.write_text(json.dumps({**policy, "bindings": [binding]}), encoding="utf-8")
            gc(*_SA, "set-iam-policy", email, str(path), write=True)
    _read_back(require_binding)
    _read_back(require_provider)
    check_project()
    return p
