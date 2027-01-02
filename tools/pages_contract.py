#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Lusoris <lusoris@pm.me>
# SPDX-License-Identifier: EUPL-1.2
"""Exercise the Pages job boundaries using PyYAML from the documentation lock."""

import re
import unittest
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/pages.yml"
PUBLISH = "github.ref == 'refs/heads/main' && github.event_name != 'pull_request'"
DRAFT = "github.event.pull_request.draft == true"
# The whole draft gate script, so no earlier exit can turn a skipped draft into a pass.
DRAFT_STOP = """echo "::error title=$TITLE::$MESSAGE"
echo "$MESSAGE" >> "$GITHUB_STEP_SUMMARY"
exit 1
"""


class WorkflowLoader(yaml.BaseLoader):
    """Keep GitHub's on key and expressions as strings and reject duplicate keys."""

    def construct_mapping(self, node, deep=False):
        """Refuse an ambiguous mapping before testing its values."""
        result = super().construct_mapping(node, deep=deep)
        if len(result) != len(node.value):
            raise ValueError("duplicate workflow key")
        return result


def load_workflow(text):
    """Parse one workflow document; a repeated mapping key is refused."""
    loader = WorkflowLoader(text)
    try:
        return loader.get_single_data()
    finally:
        loader.dispose()


class PublishingContract(unittest.TestCase):
    """Check that the unprivileged build is the only source of a deployment."""

    def check_workflow(self, document):
        """Check job boundaries and action pins before checking individual steps."""
        self.assertEqual(set(document["on"]), {"pull_request", "push", "workflow_dispatch", "merge_group"})
        self.assertEqual(document["permissions"], {"contents": "read"})
        jobs = document["jobs"]
        self.assertEqual(set(jobs), {"build", "deploy"})
        self.assertNotIn("permissions", jobs["build"])
        for job in jobs.values():
            self.assertRegex(job.get("timeout-minutes", ""), r"^[1-9][0-9]?$")
            self.assertNotIn("continue-on-error", job)
            for step in job["steps"]:
                self.assertNotIn("continue-on-error", step)
                if "uses" in step:
                    self.assertRegex(step["uses"], r"^actions/[a-z-]+@[0-9a-f]{40}$")
        self.check_build(jobs["build"]["steps"])
        self.check_deploy(jobs["deploy"])

    def check_build(self, steps):
        """Require the draft stop, hash verification and strict rendering before upload."""
        self.assertEqual(steps[0].get("if"), DRAFT)
        self.assertEqual(steps[0].get("run"), DRAFT_STOP)
        commands = [
            "python -m pip install --disable-pip-version-check --require-hashes -r docs/requirements.txt",
            "python -B tools/pages_contract.py",
            "python -m mkdocs build --strict",
        ]
        runs = [step["run"] for step in steps if "run" in step and "if" not in step]
        self.assertEqual(runs, commands)
        uploads = [s for s in steps if s.get("uses", "").startswith("actions/upload-pages-artifact@")]
        self.assertEqual(len(uploads), 1)
        self.assertIs(steps[-1], uploads[0])
        self.assertEqual(uploads[0].get("if"), PUBLISH)
        self.assertEqual(uploads[0]["with"], {"path": "site"})

    def check_deploy(self, job):
        """Only the verified main commit may publish the build's artifact."""
        self.assertEqual(job.get("needs"), "build")
        self.assertEqual(job.get("if"), PUBLISH)
        self.assertEqual(job["permissions"], {"pages": "write", "id-token": "write"})
        self.assertEqual(len(job["steps"]), 2)
        head, deploy = job["steps"]
        self.assertEqual(head.get("id"), "head")
        self.assertNotIn("if", head)
        self.assertEqual(head.get("env"), {"REPO": "${{ github.repository }}", "SHA": "${{ github.sha }}"})
        self.assertEqual(deploy.get("if"), "steps.head.outputs.current == 'true'")
        self.assertTrue(deploy.get("uses", "").startswith("actions/deploy-pages@"))

    def test_publishing_contract(self):
        """Read the actual workflow before planting each regression independently."""
        text = WORKFLOW.read_text(encoding="utf-8")
        self.check_workflow(load_workflow(text))
        changes = (
            ("SHA: ${{ github.sha }}", "SHA: ${{ github.event.before }}"),
            ("id: head", "id: head\n        if: false"),
            ("id: head", "id: head\n        continue-on-error: true"),
            ("    needs: build", ""),
            ("    if: " + PUBLISH + "\n    needs:", "    needs:"),
            ("    timeout-minutes: 10", ""),
            ("    timeout-minutes: 10\n    # Deploys", "    # Deploys"),
            ("python -B tools/pages_contract.py", "true"),
            ("  contents: read", "  contents: write"),
            ("  pull_request:", "  pull_request_target:"),
            (" --strict", ""),
            (" --require-hashes", ""),
            ("if: " + DRAFT, "if: false"),
            ("          exit 1", "          exit 0"),
            ("        if: " + PUBLISH, ""),
            ("jobs:", "jobs:\n  extra: {}"),
            (re.search(r"actions/deploy-pages@[a-f0-9]{40}", text).group(), "actions/deploy-pages@v5"),
        )
        for before, after in changes:
            with self.subTest(change=before):
                mutated = text.replace(before, after, 1)
                self.assertNotEqual(mutated, text)
                with self.assertRaises(AssertionError):
                    self.check_workflow(load_workflow(mutated))

    def test_drawer_uses_the_workshop_palette(self):
        """Keep Material's default indigo out of the mobile drawer in both schemes."""
        root = WORKFLOW.parents[2]
        config = load_workflow((root / "mkdocs.yml").read_text())
        self.assertIn("assets/workshop.css", config["extra_css"])
        css = (root / "docs/assets/workshop.css").read_text()
        self.check_palette(css)

    def check_palette(self, css):
        """Compare active declarations in the two flat workshop rules."""
        common = {
            "primary-fg-color": "#2a1a12",
            "primary-fg-color--dark": "#20130d",
            "primary-fg-color--light": "#69402a",
            "primary-bg-color": "#fff8eb",
            "typeset-a-color": "#90451c",
            "accent-fg-color": "#71320f",
            "accent-fg-color--transparent": "#71320f1a",
        }
        slate = {
            "typeset-a-color": "#ffbf83",
            "accent-fg-color": "#ffe2b5",
            "accent-fg-color--transparent": "#ffe2b51a",
        }
        css = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
        for selector, expected in (("[data-md-color-scheme]", common), ('[data-md-color-scheme="slate"]', slate)):
            rule = re.match(r"\s*" + re.escape(selector) + r"\s*\{([^{}]*)\}", css)
            self.assertIsNotNone(rule, selector)
            declarations = []
            for assignment in rule[1].split(";"):
                if assignment.strip():
                    key, _, value = assignment.partition(":")
                    declarations.append((key.strip(), value.strip().lower()))
            self.assertCountEqual(declarations, [("--md-" + k, v) for k, v in expected.items()])
            css = css[rule.end():]
        self.assertNotIn("--md-", css, "unexpected palette override")

    def test_drawer_rejects_inactive_or_replaced_colors(self):
        """Reject indigo and commented declarations while allowing uppercase hex."""
        css = (WORKFLOW.parents[2] / "docs/assets/workshop.css").read_text()
        for color in ("#20130d", "#69402a", "#71320f1a", "#ffe2b51a"):
            with self.subTest(color=color):
                self.assertIn(color, css.lower())
                changed = re.sub(color, "#3f51b5", css, flags=re.I)
                with self.assertRaises(AssertionError):
                    self.check_palette(changed)
        line = "--md-primary-fg-color--dark: #20130d;"
        self.assertIn(line, css.lower())
        with self.assertRaises(AssertionError):
            self.check_palette(re.sub(line, f"/* {line} */", css, flags=re.I))
        self.check_palette(re.sub(r"#[a-fA-F0-9]+", lambda m: m[0].upper(), css))

    def test_repeated_key_is_refused(self):
        """Keep one value per key, so no assertion reads a value GitHub would not."""
        with self.assertRaisesRegex(ValueError, "duplicate workflow key"):
            load_workflow("jobs: {}\njobs: {}\n")


if __name__ == "__main__":
    unittest.main()
