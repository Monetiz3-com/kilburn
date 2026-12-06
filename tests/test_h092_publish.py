"""KI-9: the publishing tools that the list of refused commands did not name. Each is refused in every mode of practice
work, with the read-only forms of the same tools as controls."""

import unittest

import _paths  # noqa: F401

import test_h092_guard as base


class PublishingTools(base.Base):
    cfg = dict(base.CFG, agent_code_guard=[])  # no kind of the code guard: these are the list of refused commands

    def test_the_tools_a_report_named_are_refused(self):
        self.refused(
            'npm pub', 'pnpm pub', 'jsr publish', 'deno publish', 'python3 setup.py sdist upload',
            'python3 setup.py upload', 'python3 setup.py register', 'hub release create v1',
            'glab release create v1', 'hub release upload v1 x', 'docker trust sign x', 'podman trust sign x',
            'lein deploy', 'lein release', 'rebar3 hex publish', 'rebar3 hex owner add u', 'choco push x.nupkg',
            'pod repo push x', 'anaconda upload x', 'conda upload x', 'jf rt u a b', 'jfrog rt upload a b',
            'jf u a b', 'appcenter distribute release', 'jreleaser release', 'yarn npm tag add x@1 latest',
            says='does not run',
        )  # fmt: skip

    def test_the_tools_that_were_already_named_stay_refused(self):
        self.refused(
            'npm publish', 'pnpm publish', 'yarn publish', 'yarn npm publish', 'twine upload dist/x', 'poetry publish',
            'uv publish', 'cargo publish', 'gem push x.gem', 'docker push x', 'docker image push x', 'mvn deploy',
            'gradle publish', 'vsce publish', 'dotnet nuget push x.nupkg', 'pod trunk push x', 'helm push x oci://y',
            says='does not run',
        )  # fmt: skip

    def test_control_the_read_only_forms_of_the_same_tools_stay_allowed(self):
        self.allowed(
            'npm pack', 'npm pack --dry-run', 'twine check dist/x', 'cargo package', 'gem build x.gemspec',
            'poetry build', 'uv build', 'docker build .', 'docker images', 'mvn package', 'mvn verify', 'gradle build',
            'yarn pack', 'npm view x', 'npm search x', 'cargo search x', 'pip download x', 'helm lint x',
            'python3 setup.py --version', 'python3 setup.py build', 'hub release list', 'conda list',
            'docker trust inspect x',
        )  # fmt: skip


if __name__ == '__main__':
    unittest.main()
