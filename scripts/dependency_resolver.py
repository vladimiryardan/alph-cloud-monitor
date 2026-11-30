"""Map changed project files to registered test suites."""

from fnmatch import fnmatchcase


RULES = {
    "app/lambda_function.py": {
        "monitor", "lambda", "sns", "dynamodb"
    },
    "app/dashboard.py": {
        "dashboard", "aggregation", "jwt"
    },
    "app/dashboard.js": {
        "frontend", "auth", "pkce"
    },
    "app/index.html": {
        "frontend"
    },
    "terraform/cloudfront.tf": {
        "terraform", "cloudfront", "frontend", "s3", "jwt"
    },
    "terraform/cognito.tf": {
        "terraform", "cognito", "auth", "jwt", "pkce"
    },
    "terraform/jwt_authorizer.tf": {
        "terraform", "jwt", "auth", "api-gateway"
    },
    "terraform/api_gateway.tf": {
        "terraform", "api-gateway", "dashboard", "jwt"
    },
    "terraform/dashboard.tf": {
        "terraform", "dashboard", "lambda"
    },
    "terraform/s3.tf": {
        "terraform", "s3", "cloudfront", "frontend"
    },
    "terraform/dynamodb.tf": {
        "terraform", "dynamodb", "monitor", "dashboard"
    },
    "terraform/scheduler.tf": {
        "terraform", "scheduler", "monitor"
    },
    "terraform/sns.tf": {
        "terraform", "sns", "monitor"
    },
    "scripts/git_changes.py": {
        "runner"
    },
    "scripts/dashboard_local.py": {
        "dashboard", "frontend", "api-gateway"
    },
    "ansible/*": {
        "ansible"
    },
    "ansible.cfg": {
        "ansible"
    },
}

BROAD_PATTERNS = (
    "requirements*.txt",
    "terraform/*",
    ".github/workflows/*",
    ".gitignore",
    ".gitattributes",
    "tests/registry.json",
    "scripts/test.sh",
    "scripts/test_runner.py",
    "scripts/dependency_resolver.py",
)

DOC_PATTERNS = (
    "docs/*",
    "README.md",
    "LICENSE",
    "CHANGELOG.md",
)


def standard_suites(suites):
    return {
        s["id"] for s in suites
        if s["enabled"]
        and not set(s["tags"]) & {
            "admin", "interactive", "benchmark", "mutating"
        }
    }


def direct_matches(path, suites):
    matches = set()

    for suite in suites:
        command = suite["command"]

        if path in command[1:]:
            matches.add(suite["id"])

        if "-p" in command and "-s" in command:
            directory = command[command.index("-s") + 1]
            pattern = command[command.index("-p") + 1]

            if fnmatchcase(path, f"{directory}/{pattern}"):
                matches.add(suite["id"])

    return matches


def resolve_dependencies(changed_files, suites):
    selected = set()
    explanations = {}
    fallback = []
    ignored = []
    gaps = []

    for path in sorted(set(changed_files)):
        direct = direct_matches(path, suites)

        if direct:
            matches = direct
            reason = "direct test mapping"

        elif any(fnmatchcase(path, p) for p in DOC_PATTERNS):
            ignored.append(path)
            explanations[path] = {
                "reason": "documentation",
                "suites": [],
            }
            continue

        else:
            tags = set()

            for pattern, rule_tags in RULES.items():
                if fnmatchcase(path, pattern):
                    tags.update(rule_tags)

            if tags:
                matches = {
                    s["id"] for s in suites
                    if tags & set(s["tags"])
                }
                reason = "component: " + ",".join(sorted(tags))

                if not any(
                    s["enabled"] and "local" in s["tags"]
                    and s["id"] in matches
                    for s in suites
                ):
                    gaps.append(path)

            else:
                matches = standard_suites(suites)
                fallback.append(path)

                known_broad = any(
                    fnmatchcase(path, p)
                    for p in BROAD_PATTERNS
                )

                reason = (
                    "shared configuration"
                    if known_broad
                    else "unknown dependency fallback"
                )

        selected.update(matches)

        explanations[path] = {
            "reason": reason,
            "suites": sorted(matches),
        }

    return {
        "selected_ids": sorted(selected),
        "fallback_files": fallback,
        "ignored_files": ignored,
        "local_coverage_gaps": gaps,
        "explanations": explanations,
    }
