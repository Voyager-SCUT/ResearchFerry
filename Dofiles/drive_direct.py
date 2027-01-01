"""Short-lived, in-memory GitHub Actions OIDC credentials for one project."""
import json
import os
import re
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

API = "https://www.googleapis.com/drive/v3/files/"
REF = "refs/heads/research-cloud"
WORKFLOW = ".github/workflows/reproduce.yml"
ID_FIELDS = ("project_folder", "input_folder", "results_folder", "latest_file")
DRIVE_ID = r"[a-zA-Z0-9_-]{10,128}"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def request(url, token=None, payload=None, mime="application/json", method=None, limit=65536):
    headers = {"Accept-Encoding": "identity"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if payload is not None:
        headers["Content-Type"] = mime
    req = Request(url, data=payload, headers=headers, method=method)
    try:
        with build_opener(NoRedirect()).open(req, timeout=45) as response:
            data = response.read(limit + 1)
    except HTTPError as err:
        raise RuntimeError(f"HTTP {err.code} at {urlsplit(url).hostname}") from None
    require(len(data) <= limit, "Oversized API response")
    return data


def validate_config(cfg):
    required = {"owner", "owner_id", "repo", "repo_id", "provider", "service_account", *ID_FIELDS}
    require(isinstance(cfg, dict) and set(cfg) == required and
            all(isinstance(v, str) for v in cfg.values()), "Initialize drive.json first")
    require(re.fullmatch(r"(?=.{1,39}$)[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", cfg["owner"])
            and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", cfg["repo"])
            and cfg["repo"] not in (".", ".."), "Invalid repository")
    require(all(re.fullmatch(r"[1-9][0-9]{0,19}", cfg[k]) for k in ("owner_id", "repo_id")),
            "Invalid repository or account ID")
    require(len({cfg[k] for k in ID_FIELDS}) == len(ID_FIELDS)
            and all(re.fullmatch(DRIVE_ID, cfg[k]) for k in ID_FIELDS), "Invalid Drive IDs")
    rid = cfg["repo_id"]
    require(re.fullmatch(r"projects/[1-9][0-9]{0,19}/locations/global/workloadIdentityPools/"
                         f"paper-{rid}/providers/github-{rid}", cfg["provider"]),
            "Invalid identity provider")
    require(re.fullmatch(f"paper-{rid}" + r"@[a-z][a-z0-9-]{4,28}[a-z0-9]\.iam\.gserviceaccount\.com",
                         cfg["service_account"]), "Invalid service account")


def check_context(cfg):
    validate_config(cfg)
    repo = cfg["owner"] + "/" + cfg["repo"]
    # The provider's own claim checks remain mandatory. Environment checks alone
    # cannot establish the identity of a caller.
    for key, value in {
        "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": repo,
        "GITHUB_REPOSITORY_ID": cfg["repo_id"],
        "GITHUB_REPOSITORY_OWNER_ID": cfg["owner_id"], "GITHUB_ACTOR_ID": cfg["owner_id"],
        "GITHUB_REF": REF, "GITHUB_EVENT_NAME": "push",
        "GITHUB_WORKFLOW_REF": f"{repo}/{WORKFLOW}@{REF}"
    }.items():
        require(os.environ.get(key) == value, "Unexpected execution context: " + key)
    require(os.environ.get("GITHUB_TRIGGERING_ACTOR") == cfg["owner"],
            "Unexpected rerun actor")


def token_for(cfg, write):
    check_context(cfg)
    provider = "//iam.googleapis.com/" + cfg["provider"]
    issuer = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    host = urlsplit(issuer)
    require(host.scheme == "https" and (host.hostname or "").endswith(".actions.githubusercontent.com")
            and host.port in (None, 443) and not host.username and not host.password,
            "Wrong GitHub issuer")
    url = issuer + ("&" if "?" in issuer else "?") + urlencode({"audience": "https:" + provider})
    jwt = json.loads(request(url, os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]))["value"]
    exchange = {"grantType": "urn:ietf:params:oauth:grant-type:token-exchange",
                "audience": provider, "scope": "https://www.googleapis.com/auth/cloud-platform",
                "requestedTokenType": "urn:ietf:params:oauth:token-type:access_token",
                "subjectTokenType": "urn:ietf:params:oauth:token-type:jwt", "subjectToken": jwt}
    federated = json.loads(request("https://sts.googleapis.com/v1/token",
                                   payload=json.dumps(exchange).encode()))["access_token"]
    scope = "https://www.googleapis.com/auth/drive" + ("" if write else ".readonly")
    payload = json.dumps({"scope": [scope], "lifetime": "300s"}).encode()
    endpoint = "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/"
    return json.loads(request(endpoint + cfg["service_account"] + ":generateAccessToken",
                              federated, payload))["accessToken"]
