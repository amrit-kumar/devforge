"""
Renders a golden-path template into a working service.

    python scaffolder/scaffold.py java-service --name payments-api --owner payments-team --out ./generated

Backstage's scaffolder does this in production; this is the same substitution without needing
Backstage running, so the templates can be verified in CI and by anyone with Python. The point of a
golden path is that the generated service builds and runs with nothing edited by hand — a template
that produces something needing manual repair is not a golden path, it is a snippet.

The portal's self-service endpoint (DF-20) calls generate() directly rather than this command line.
"""

import argparse
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Matches ${{ values.name }} with any spacing, which is Backstage's syntax.
PLACEHOLDER = re.compile(r"\$\{\{\s*values\.([a-zA-Z0-9_]+)\s*\}\}")

# Rendered as literal text, never substituted: Helm and GitHub Actions use the same braces, and
# eating their expressions would produce a chart that silently loses its templating.
BINARY_SUFFIXES = {".jar", ".png", ".jpg", ".gif", ".ico"}


def render(text: str, values: dict) -> str:
    def replace(match):
        key = match.group(1)
        if key not in values:
            raise ValueError(f"template needs a value for '{key}' and none was given")
        return str(values[key])

    return PLACEHOLDER.sub(replace, text)


def generate(template: str, name: str, owner: str, out: pathlib.Path, port: str = "8080",
             description: str = "") -> tuple[pathlib.Path, int]:
    """Renders the template into out/name and returns the directory and the number of files written. A directory of that
    name is replaced, so a caller that must never overwrite a service checks first."""
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,39}", name):
        raise ValueError("name must be lowercase-kebab, 3-40 chars — it becomes a Kubernetes name")
    # It is rendered inside a quoted YAML string; a quote or a line break would end that string early.
    if '"' in description or "\n" in description:
        raise ValueError("description must be one line, without double quotes")

    skeleton = ROOT / "templates" / template / "skeleton"
    if not skeleton.is_dir():
        raise ValueError(f"no template called '{template}'")

    target = pathlib.Path(out) / name
    if target.exists():
        shutil.rmtree(target)

    values = {"name": name, "owner": owner, "port": port, "description": description}
    written = 0

    for source in skeleton.rglob("*"):
        relative = source.relative_to(skeleton)
        # Build output is not template. An IDE building the skeleton leaves target/ behind (gitignored, so nobody sees
        # it), and without this every generated service would carry a copy.
        if source.is_dir() or "target" in relative.parts:
            continue
        destination = target / render(str(relative), values)
        destination.parent.mkdir(parents=True, exist_ok=True)

        if source.suffix in BINARY_SUFFIXES:
            shutil.copy2(source, destination)
        else:
            # LF whatever the platform. Text mode on Windows would write CRLF, and a chart rendered from CRLF templates
            # comes out with mixed line endings that conftest reads as its first document only - so every rule after
            # the first manifest passed without being checked.
            destination.write_text(
                render(source.read_text(encoding="utf-8"), values), encoding="utf-8", newline="\n")
        written += 1

    # The platform's policies travel with every generated service (DF-15), so its CI checks exactly the rules the
    # platform enforces rather than a copy someone has to remember to update.
    for rule in sorted((ROOT / "policies").glob("*.rego")):
        destination = target / "policy" / rule.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(rule, destination)
        written += 1

    return target, written


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("template")
    parser.add_argument("--name", required=True)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--port", default="8080")
    # Optional here, but the scorecard (DF-16) marks a service without one: a catalog entry nobody can read the purpose of
    # is only half an entry.
    parser.add_argument("--description", default="")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    try:
        target, written = generate(args.template, args.name, args.owner, pathlib.Path(args.out), args.port,
                                   args.description)
    except ValueError as problem:
        return fail(str(problem))

    print(f"generated {args.name} -> {target} ({written} files)")
    print("  build it:  mvn -q package   (nothing should need editing first)")
    return 0


def fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
