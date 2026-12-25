#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Lusoris <lusoris@pm.me>
# SPDX-License-Identifier: EUPL-1.2
"""Verify the current main commit deploys and no run replaces another pending deploy."""

import re
import unittest
from pathlib import Path
from textwrap import dedent

WORKFLOW = Path(__file__).resolve().parent.parent / ".github/workflows/pages.yml"
SHARED_GROUP = "workflow concurrency must give every run outside a pull request a group of its own"
NO_QUEUE = "deploy job must queue its runs with queue: max"
CANCELS = "deploy job must not cancel a run in progress"
# The only workflow-level group accepted; one group per pull request, one per run otherwise.
RUN_GROUP = "pages-${{ github.event_name == 'pull_request' && github.ref || github.run_id }}"
# The one group every deploy waits in so two runs cannot deploy at the same time.
DEPLOY_GROUP = "pages-deploy"
# Problem message when the deploy job does not wait in the shared deploy group.
SPLIT_QUEUE = "deploy job must wait in the one group pages-deploy"
# The whole publishing-contract step: any key added to it breaks this text.
CONTRACT_STEP = """
      - name: Verify the publishing contract
        run: python -B tools/pages_contract.py

      - name: """
SOFT_STEP = "publishing-contract step must be unconditional and blocking"
# Keys of the build job; a job-level if or continue-on-error would cover every step.
BUILD_KEYS = ["name", "runs-on", "timeout-minutes", "steps"]
SOFT_JOB = "build job must be unconditional and blocking"


class CheckError(Exception):
    """The check could not run; distinct from a defect found by the check."""


def scalar(value: str) -> str:
    """One YAML scalar as written on its line: the quotes and a trailing comment go."""
    if value[0] in "'\"":
        end = value.find(value[0], 1)
        if end < 0:
            raise CheckError(f"a workflow value opens a quote it does not close: {value!r}")
        return value[1:end]
    return value.split(" #", 1)[0].strip()


def job_lines(text: str, job: str) -> list[str]:
    """Find one job's lines beneath the top-level jobs mapping."""
    in_jobs, in_job, found = False, False, False
    lines = []
    for line in text.splitlines():
        if line and not line.startswith((" ", "#")):
            if in_job:
                break
            in_jobs = line.split("#", 1)[0].rstrip() == "jobs:"
        elif in_jobs and re.match(r"^  [^ #][^:]*:\s*(?:#.*)?$", line):
            if in_job:
                break
            in_job = line.split(":", 1)[0].strip() == job
            found = found or in_job
        elif in_job:
            lines.append(line)
    if not found:
        raise CheckError(f"workflow has no {job} job")
    return lines


def mapping(lines: list[str], header: str) -> dict[str, str]:
    """Read the first flat mapping at the given exact header."""
    result = {}
    found = False
    indent = len(header) - len(header.lstrip()) + 2
    for line in lines:
        if not found:
            found = line.rstrip() == header
            continue
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.match(r"^ {" + str(indent) + r"}([\w-]+):(?:\s+(.*))?$", line)
        if not match:
            break
        key, value = match.groups()
        result[key] = scalar(value) if value else ""
    return result


def concurrency_problems(text: str) -> list[str]:
    """Report concurrency that lets one run replace the pending deploy of another."""
    workflow = mapping(text.splitlines(), "concurrency:")
    deploy = mapping(job_lines(text, "deploy"), "    concurrency:")
    problems = []
    if workflow.get("group", "") != RUN_GROUP:
        problems.append(SHARED_GROUP)
    elif workflow.get("cancel-in-progress") != "${{ github.event_name == 'pull_request' }}":
        problems.append("only superseded pull request runs should be cancelled")
    if deploy.get("group") != DEPLOY_GROUP:
        problems.append(SPLIT_QUEUE)
    if deploy.get("queue") != "max":
        problems.append(NO_QUEUE)
    if "cancel-in-progress" in deploy and deploy["cancel-in-progress"] != "false":
        problems.append(CANCELS)
    return problems


def step_values(lines: list[str]) -> list[dict[str, str]]:
    """Collect step keys and literal run blocks at their expected indentation."""
    steps = []
    in_run = False
    for line in lines:
        if in_run and (not line.strip() or line.startswith("          ")):
            steps[-1]["run"] += "\n" + line
            continue
        in_run = False
        if line.startswith("      - "):
            steps.append({})
            line = "        " + line[8:]
        match = re.match(r"^        ([\w-]+):(?:\s+(.*))?$", line)
        if match and steps:
            key, value = match.groups()
            steps[-1][key] = scalar(value) if value else ""
            in_run = key == "run" and value == "|"
            if in_run:
                steps[-1]["run"] = ""
    return steps


def deploy_steps(text: str) -> list[dict[str, str]]:
    """Read the deploy job's ordered steps from workflow text."""
    lines = job_lines(text, "deploy")
    for index, line in enumerate(lines):
        if re.match(r"^    steps:\s*(?:#.*)?$", line):
            following = lines[index + 1:]
            for end, item in enumerate(following):
                if re.match(r"^    [^ #][^:]*:", item):
                    return step_values(following[:end])
            return step_values(following)
    raise CheckError("deploy job has no steps")


def deploy_problems(text: str) -> list[str]:
    """Report deviations from the required deploy guard."""
    steps = deploy_steps(text)
    deploys = [i for i, step in enumerate(steps) if step.get("uses", "").startswith("actions/deploy-pages@")]
    heads = [i for i, step in enumerate(steps) if step.get("id") == "head"]
    problems = []
    if len(deploys) != 1:
        problems.append("expected exactly one Pages deploy step")
    if len(heads) != 1:
        problems.append("expected exactly one head step")
    if len(deploys) == 1 and steps[deploys[0]].get("if") != "steps.head.outputs.current == 'true'":
        problems.append("deploy condition must require the current head")
    if len(heads) == 1:
        if len(deploys) == 1 and heads[0] >= deploys[0]:
            problems.append("head step must precede deployment")
        run = steps[heads[0]].get("run", "")
        fixture = Path(__file__).with_name("test_pages_head.sh").read_text()
        expected = fixture.split("# BEGIN guard\n", 1)[1].split("# END guard", 1)[0]
        if steps[heads[0]].get("shell") != "bash" or dedent(run).strip() != expected.strip():
            problems.append("head step must match the guard exercised by test_pages_head.sh")
    return problems


def contract_problems(text: str) -> list[str]:
    """Report a publishing-contract step that can be skipped or can fail unnoticed."""
    lines = job_lines(text, "build")
    problems = []
    if CONTRACT_STEP not in "\n".join(lines):
        problems.append(SOFT_STEP)
    if [match[1] for line in lines if (match := re.match(r"^    ([^ #][^:]*):", line))] != BUILD_KEYS:
        problems.append(SOFT_JOB)
    return problems


def push_trigger(text: str) -> list[str]:
    """Return the stripped lines of the push trigger inside the on block."""
    in_on, in_push, found = False, False, False
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            if in_on:
                break
            in_on = line == "on:"
        elif in_on and indent <= 2:
            if in_push:
                break
            in_push = line == "  push:"
            found = found or in_push
        elif in_push:
            lines.append(stripped)
    if not found:
        raise CheckError("workflow has no push trigger in on block")
    return lines


def push_problems(text: str) -> list[str]:
    """Report deviations from the required push trigger."""
    lines = push_trigger(text)
    problems = []
    if any(line.startswith(("paths:", "paths-ignore:")) for line in lines):
        problems.append("push trigger must not filter paths")
    if "branches: [main]" not in lines:
        problems.append("push trigger must name the main branch")
    return problems


class PagesWorkflowTests(unittest.TestCase):
    """Check the Pages deployment workflow and its guards."""

    def setUp(self):
        """Load the workflow and locate its head and deploy steps."""
        self.text = WORKFLOW.read_text(encoding="utf-8")
        self.head = self.text.index("      - name: Stop when main has moved on")
        self.deploy = self.text.index("      - name: Deploy\n", self.head)

    def test_committed_workflow(self):
        """The committed workflow has no deployment guard problems."""
        self.assertEqual(deploy_problems(self.text), [])
        self.assertEqual(push_problems(self.text), [])
        self.assertEqual(concurrency_problems(self.text), [])
        self.assertEqual(contract_problems(self.text), [])

    def assert_contract_problem(self, old, new, expected):
        """Plant one change in the workflow and require the named contract problem."""
        changed = self.text.replace(old, new, 1)
        self.assertNotEqual(changed, self.text)
        self.assertEqual(contract_problems(changed), [expected])

    def test_pages_contract_runs(self):
        """Keep the contract check in the build even if the workflow drops the step."""
        self.assert_contract_problem("run: python -B tools/pages_contract.py", "run: true", SOFT_STEP)

    def test_pages_contract_skipped(self):
        """A condition on the contract step is rejected."""
        self.assert_contract_problem("        run: python -B tools/pages_contract.py\n",
                                     "        if: false\n        run: python -B tools/pages_contract.py\n",
                                     SOFT_STEP)

    def test_pages_contract_nonblocking(self):
        """A contract step whose failure does not stop the build is rejected."""
        self.assert_contract_problem("        run: python -B tools/pages_contract.py\n",
                                     "        run: python -B tools/pages_contract.py\n"
                                     "        continue-on-error: true\n",
                                     SOFT_STEP)

    def test_build_job_soft(self):
        """A condition or a tolerated failure on the whole build job is rejected."""
        for key in ("if: false", "continue-on-error: true"):
            with self.subTest(key=key):
                self.assert_contract_problem("  build:\n", "  build:\n    " + key + "\n", SOFT_JOB)

    def test_readme_iteration_bound(self):
        """A walk of exactly the bound completes, so only faces left over stop it."""
        readme = " ".join((WORKFLOW.parents[2] / "README.md").read_text(encoding="utf-8").split())
        self.assertIn("A walk of exactly `MAX_GEOMETRY_ITERATIONS` faces returns `Completed`; "
                      "`StoppedAtIterationBound` is returned only when faces remain at that limit.", readme)

    def test_geometry_program(self):
        """The copyable Rust example is compiled as a doctest and needs a fallible entry point."""
        crate = (WORKFLOW.parents[2] / "crates/tornus-geometry/src/lib.rs").read_text(encoding="utf-8")
        self.assertIn('#[cfg(doctest)]\n#[doc = include_str!("../../../docs/geometry.md")]\n', crate)
        page = WORKFLOW.parents[2] / "docs/geometry.md"
        programs = re.findall(r"^```rust\n(.*?)^```$", page.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL)
        self.assertEqual(len(programs), 1)
        self.assertIn("fn main() -> Result<(), Box<dyn std::error::Error>> {", programs[0])
        self.assertTrue(programs[0].rstrip().endswith("Ok(())\n}"))

    def test_workflow_cancel_missing(self):
        """Keep superseded pull request builds from consuming runners."""
        changed = self.text.replace("  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n", "")
        self.assertNotEqual(changed, self.text)
        self.assertTrue(concurrency_problems(changed))

    def test_head_guard_mutations(self):
        """Reject an inverted condition, a different branch and lost output."""
        for old, new in (('"$head" == "$SHA"', '"$head" != "$SHA"'),
                         ("refs/heads/main", "refs/heads/other"),
                         (' >> "$GITHUB_OUTPUT"', "")):
            with self.subTest(old=old):
                changed = self.text.replace(old, new)
                self.assertNotEqual(changed, self.text)
                self.assertTrue(deploy_problems(changed))

    def test_shared_workflow_group(self):
        """A shared workflow concurrency group is rejected."""
        changed = self.text.replace(
            "  group: " + RUN_GROUP + "\n",
            "  group: pages-${{ github.ref }}\n",
        )
        self.assertNotEqual(changed, self.text)
        self.assertEqual(concurrency_problems(changed), [SHARED_GROUP])

    def test_reversed_workflow_group(self):
        """A group that gives main pushes one shared group is rejected."""
        changed = self.text.replace(
            "  group: " + RUN_GROUP + "\n",
            "  group: pages-${{ github.event_name == 'pull_request' && github.run_id || github.ref }}\n",
        )
        self.assertNotEqual(changed, self.text)
        self.assertEqual(concurrency_problems(changed), [SHARED_GROUP])

    def test_scalar_workflow_group(self):
        """A scalar workflow group shared by main pushes is rejected."""
        changed = self.text.replace(
            "concurrency:\n  group: " + RUN_GROUP + "\n",
            "concurrency: pages-${{ github.ref }}\n",
        )
        self.assertNotEqual(changed, self.text)
        self.assertEqual(concurrency_problems(changed), [SHARED_GROUP])

    def test_workflow_concurrency_missing(self):
        """A workflow without its concurrency block is rejected."""
        changed = self.text.replace(
            "concurrency:\n  group: " + RUN_GROUP + "\n"
            "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n",
            "",
        )
        self.assertNotEqual(changed, self.text)
        self.assertEqual(concurrency_problems(changed), [SHARED_GROUP])

    def test_deploy_group_per_run(self):
        """A deploy group of its own per run is rejected."""
        changed = self.text.replace(
            "      group: pages-deploy\n",
            "      group: pages-${{ github.run_id }}\n",
        )
        self.assertNotEqual(changed, self.text)
        self.assertEqual(concurrency_problems(changed), [SPLIT_QUEUE])

    def test_deploy_queue_missing(self):
        """A deploy concurrency group without a queue is rejected."""
        changed = self.text.replace("      queue: max\n", "")
        self.assertNotEqual(changed, self.text)
        self.assertEqual(concurrency_problems(changed), [NO_QUEUE])

    def test_deploy_queue_single(self):
        """A deploy queue that replaces pending runs is rejected."""
        changed = self.text.replace("      queue: max\n", "      queue: single\n")
        self.assertNotEqual(changed, self.text)
        self.assertEqual(concurrency_problems(changed), [NO_QUEUE])

    def test_deploy_concurrency_missing(self):
        """A deploy job without concurrency is rejected."""
        changed = self.text.replace("    concurrency:\n      group: pages-deploy\n      queue: max\n", "")
        self.assertNotEqual(changed, self.text)
        self.assertEqual(concurrency_problems(changed), [SPLIT_QUEUE, NO_QUEUE])

    def test_deploy_cancels(self):
        """A deploy job that cancels runs in progress is rejected."""
        changed = self.text.replace("      queue: max\n", "      queue: max\n      cancel-in-progress: true\n")
        self.assertNotEqual(changed, self.text)
        self.assertEqual(concurrency_problems(changed), [CANCELS])

    def test_push_paths(self):
        """A push path filter is rejected."""
        changed = self.text.replace("    branches: [main]\n", "    branches: [main]\n    paths:\n      - \"docs/**\"\n")
        self.assertTrue(push_problems(changed))

    def test_push_paths_ignore(self):
        """A push paths-ignore filter is rejected."""
        changed = self.text.replace("    branches: [main]\n", "    branches: [main]\n    paths-ignore:\n      - \"src/**\"\n")
        self.assertTrue(push_problems(changed))

    def test_push_branch_missing(self):
        """A push trigger without the main branch is rejected."""
        self.assertTrue(push_problems(self.text.replace("    branches: [main]\n", "")))

    def test_push_missing(self):
        """A workflow without a push trigger raises an error."""
        with self.assertRaises(CheckError):
            push_problems("on:\n  workflow_dispatch:\njobs:\n")

    def test_missing_if(self):
        """A deploy step without its condition is rejected."""
        self.assertTrue(deploy_problems(self.text.replace("        if: steps.head.outputs.current == 'true'\n", "")))

    def test_widened_if(self):
        """A deploy condition widened with always is rejected."""
        self.assertTrue(deploy_problems(self.text.replace("steps.head.outputs.current == 'true'\n",
                                                          "steps.head.outputs.current == 'true' || always()\n")))

    def test_head_after_deploy(self):
        """A head check after deployment is rejected."""
        changed = self.text[:self.head] + self.text[self.deploy:] + "\n" + self.text[self.head:self.deploy]
        self.assertTrue(deploy_problems(changed))

    def test_head_missing(self):
        """A missing head check is rejected."""
        self.assertTrue(deploy_problems(self.text[:self.head] + self.text[self.deploy:]))

    def test_timeout_missing(self):
        """A head check without a remote query timeout is rejected."""
        self.assertTrue(deploy_problems(self.text.replace("timeout 60 git ls-remote", "git ls-remote")))

    def test_duplicate_steps(self):
        """Duplicate head or deploy steps are rejected."""
        head = self.text[self.head:self.deploy]
        deploy = self.text[self.deploy:]
        self.assertTrue(deploy_problems(self.text[:self.deploy] + head + deploy))
        self.assertTrue(deploy_problems(self.text + "\n" + deploy))

    def test_steps_missing(self):
        """A deploy job without steps raises an error."""
        with self.assertRaises(CheckError):
            deploy_steps("jobs:\n  deploy:\n    runs-on: ubuntu\n")

    def test_deploy_job_missing(self):
        """A workflow without a deploy job raises an error."""
        with self.assertRaises(CheckError):
            deploy_steps("jobs:\n  build:\n    steps:\n")


if __name__ == "__main__":
    unittest.main()
