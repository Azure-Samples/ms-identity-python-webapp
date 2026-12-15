"""Plan from public maintainer evidence; only materialize the one allowed edit."""
import argparse
import base64
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


SOURCE = "Azure-Samples/ms-identity-python"
PREFIX = "ms_identity_python[flask] @ https://github.com/azure-samples/ms-identity-python/archive/"
LINE = r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"
SHA = r"[0-9a-f]{40}"
REQ = re.compile(re.escape(PREFIX) + rf"(?:refs/heads/({LINE})|({SHA}))\.zip")


def api(path, pages=False):
    args = ["gh", "api", path]
    if pages:
        args += ["--paginate", "--slurp"]
    result = json.loads(subprocess.check_output(args))
    return [item for page in result for item in page] if pages else result


def source_file(ref, path):
    data = api(f"repos/{SOURCE}/contents/{path}?ref={ref}")
    return base64.b64decode(data["content"]).decode("utf-8-sig")


def version(ref, line=None):
    text = source_file(ref, "identity/version.py")
    match = re.search(rf'^__version__ = "({LINE}\.(?:0|[1-9]\d*))"', text, re.M)
    if not match or (line and match[1].rsplit(".", 1)[0] != line):
        raise ValueError("Missing or inconsistent stable source version")
    return tuple(map(int, match[1].split(".")))


def plan(manifest, repo, base):
    lines = manifest.decode().splitlines()
    direct = [s for s in lines if re.match(r"(?i)ms[-_.]identity[-_.]python\b", s.strip())]
    current = REQ.fullmatch(direct[0]) if len(direct) == 1 else None
    if not current:
        raise ValueError("Expected one supported direct helper requirement")
    # This project has no release tags: its own default-branch install instruction
    # selects the supported release line. Never pick an arbitrary numbered branch.
    readme_ref = api(f"repos/{SOURCE}/commits/HEAD")["sha"]
    readme = source_file(readme_ref, "README.md")
    advertised = set(re.findall(re.escape(PREFIX) + rf"refs/heads/({LINE})\.zip", readme))
    if len(advertised) != 1:
        raise ValueError("No unambiguous maintainer Flask installation recommendation")
    line = advertised.pop()
    sha = api(f"repos/{SOURCE}/commits/{line}")["sha"]
    if not re.fullmatch(SHA, sha):
        raise ValueError("Invalid source revision")
    latest = version(sha, line)
    old = version(current[2] or current[1], current[1])
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read_string(source_file(sha, "setup.cfg"))
    if (cfg["metadata"]["name"] != "ms-identity-python" or not cfg["options.extras_require"]["flask"]
            or cfg["options"]["python_requires"].strip() != ">=3.8"):
        raise ValueError("Metadata or runtime policy changed; review migration separately")
    evidence = {"version": ".".join(map(str, latest)), "source": sha, "recommendation": readme_ref}
    if old > latest:
        raise ValueError("Refusing downgrade")
    if old == latest:
        return dict(evidence, status="current"), manifest
    for pr in api(f"repos/{repo}/pulls?state=open&base={base}&per_page=100", pages=True):
        files = api(f"repos/{repo}/pulls/{pr['number']}/files?per_page=100", pages=True)
        if len(files) >= 3000:
            raise ValueError("PR file inventory may be truncated")
        if any("requirements.txt" in (f["filename"], f.get("previous_filename")) for f in files):
            return dict(evidence, status="overlap", pr=pr["number"]), manifest
    updated = manifest.replace(current[0].encode(), f"{PREFIX}{sha}.zip".encode(), 1)
    if updated.decode().splitlines() != [
            f"{PREFIX}{sha}.zip" if s == current[0] else s for s in lines]:
        raise ValueError("Change outside the direct dependency")
    return dict(evidence, status="update", digest=hashlib.sha256(updated).hexdigest()), updated


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    path = Path("requirements.txt")
    try:
        result, candidate = plan(path.read_bytes(), os.environ["GITHUB_REPOSITORY"], "main")
    except (ValueError, KeyError, configparser.Error, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"BLOCKED: dependency or overlap evidence unavailable: {exc}") from exc
    print(json.dumps(result))
    if args.apply and result["status"] == "update":
        path.write_bytes(candidate)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            for key, value in result.items():
                print(f"{key}={value}", file=out)


if __name__ == "__main__":
    main()
