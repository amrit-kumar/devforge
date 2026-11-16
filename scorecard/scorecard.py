"""Developer scorecard (DF-16): where a service stands on what the platform measures, read from the service itself, a
scan of what it ships and its own request metrics - not from anything a team declares about itself.

    python scorecard/scorecard.py <service-dir> [--prometheus URL] [--json]

Each check is pass, warn, fail or not measured. Not measured is never counted as a pass.
"""
import argparse
import json
import math
import pathlib
import re
import subprocess
import sys
import urllib.parse
import urllib.request

TRIVY = "aquasec/trivy:0.74.0"
RANK = {"pass": 0, "warn": 1, "fail": 2}


def field(text, name):
    # ponytail: a regex over YAML, enough for a flat catalog descriptor; a YAML parser once descriptors nest.
    match = re.search(rf'^\s*{re.escape(name)}:\s*"?([^"\n]+?)"?\s*$', text, re.M)
    return match.group(1) if match else None


def catalog(service, descriptor):
    if descriptor is None:
        return "fail", "no catalog-info.yaml"
    if not field(descriptor, "owner"):
        return "fail", "no owner - nobody to page, nobody to ask"
    missing = [name for name in ("lifecycle", "description") if not field(descriptor, name)]
    return ("warn", "missing " + ", ".join(missing)) if missing else ("pass", "owner, lifecycle and description set")


def docs(service, descriptor):
    readme = service / "README.md"
    if not readme.exists():
        return "fail", "no README.md"
    content = [line for line in readme.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    if len(content) < 3:
        return "warn", "README.md is little more than headings"
    return "pass", f"README.md, {len(content)} lines beyond headings"


def vulnerabilities(service, descriptor):
    target = service / "target"
    if not list(target.glob("*.jar")):
        return "not measured", "no built jar in target/"
    # The same scan the generated pipeline runs on the jar (DF-14), read as JSON.
    scan = subprocess.run(["docker", "run", "--rm", "-v", "devforge-trivy-cache:/root/.cache/trivy",
                           "-v", f"{target.resolve()}:/target", TRIVY, "rootfs", "--scanners", "vuln",
                           "--severity", "HIGH,CRITICAL", "--format", "json", "--quiet", "/target"],
                          capture_output=True, text=True)
    if scan.returncode != 0:
        return "not measured", "trivy failed: " + scan.stderr.strip()[-160:]
    findings = [v for result in json.loads(scan.stdout).get("Results", []) for v in result.get("Vulnerabilities") or []]
    if not findings:
        return "pass", "no HIGH or CRITICAL findings in the jar"
    critical = sum(v["Severity"] == "CRITICAL" for v in findings)
    ids = sorted({v["VulnerabilityID"] for v in findings})
    return "fail", f"{len(findings)} HIGH/CRITICAL, {critical} critical: {', '.join(ids[:3])}"


def slo(service, descriptor, prometheus):
    objective = field(descriptor or "", "devforge/slo-availability")
    if not objective:
        return "not measured", "no availability objective in catalog-info.yaml"
    if not prometheus:
        return "not measured", "no Prometheus to ask"
    name = field(descriptor, "name")
    requests = f'http_server_requests_seconds_count{{application="{name}"}}'
    good = f'http_server_requests_seconds_count{{application="{name}",status!~"5.."}}'
    # Availability as users saw it: the share of requests over the last hour that did not end in a server error.
    query = f"sum(increase({good}[1h])) / sum(increase({requests}[1h]))"
    url = prometheus.rstrip("/") + "/api/v1/query?" + urllib.parse.urlencode({"query": query})
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            result = json.load(response)["data"]["result"]
    except OSError as error:
        return "not measured", f"Prometheus unreachable: {error}"
    value = float(result[0]["value"][1]) if result else math.nan
    if math.isnan(value):
        return "not measured", "no requests recorded in the last hour"
    availability, target = value * 100, float(objective)
    verdict = "pass" if availability >= target else "fail"
    return verdict, f"{availability:.2f}% of requests succeeded in the last hour, objective {target:g}%"


def coverage(service, descriptor):
    report = service / "target" / "site" / "jacoco" / "jacoco.xml"
    if not report.exists():
        return "not measured", "no JaCoCo report - automated tests are deferred in this portfolio (ADR-0002)"
    # The last LINE counter in a JaCoCo report is the total for the whole report.
    missed, covered = map(int, re.findall(r'<counter type="LINE" missed="(\d+)" covered="(\d+)"/>', report.read_text())[-1])
    percent = 100 * covered / max(missed + covered, 1)
    return ("pass" if percent >= 70 else "warn"), f"{percent:.1f}% of lines covered"


def main():
    parser = argparse.ArgumentParser(description="Score a service on real signals.")
    parser.add_argument("service", type=pathlib.Path)
    parser.add_argument("--prometheus", help="base URL, e.g. http://localhost:9091")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    path = args.service / "catalog-info.yaml"
    descriptor = path.read_text(encoding="utf-8") if path.exists() else None
    checks = {
        "catalog": catalog(args.service, descriptor),
        "docs": docs(args.service, descriptor),
        "vulnerabilities": vulnerabilities(args.service, descriptor),
        "slo": slo(args.service, descriptor, args.prometheus),
        "coverage": coverage(args.service, descriptor),
    }
    measured = [verdict for verdict, _ in checks.values() if verdict in RANK]
    overall = max(measured, key=RANK.get) if measured else "not measured"

    if args.json:
        print(json.dumps({"service": field(descriptor or "", "name"), "overall": overall,
                          "checks": {name: {"verdict": v, "detail": d} for name, (v, d) in checks.items()}}, indent=2))
    else:
        print(f"{field(descriptor or '', 'name') or args.service.name} (owner: {field(descriptor or '', 'owner') or 'none'})")
        for name, (verdict, detail) in checks.items():
            print(f"  {name:<16} {verdict:<13} {detail}")
        print(f"  {'overall':<16} {overall}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
