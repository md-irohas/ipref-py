---
# URL Example: https://github.com/md-irohas/ipref-py/compare/main...develop?template=version_update

# NOTE: This metadata is not recognized automatically. Fill it in manually.
name: Package release
about: For pull requests of package releases.
title: 'Release vX.Y.Z'
labels: ['build']
assignees: 'md-irohas'
---

**Version**

vX.Y.Z


**Changes**

- #issue-number
- Other changes


**Checklist**

- [ ] GitHub Actions results
    - [ ] Formatting checked? (`make format`)
    - [ ] Type check passed? (`make typecheck`)
    - [ ] Lint passed? (`make lint`)
    - [ ] Tests passed? (`make test`)
    - [ ] Mergeable to the main branch?
- [ ] Version update
    - [ ] Update requirements.txt and requirements-dev.txt with `make freeze`
    - [ ] Add the changes to CHANGELOG.md
    - [ ] Update the version in pyproject.toml with `uv version --bump ...`

If the checklist above is fine, merge this branch into `main` or a
`release/v*` branch using **Create a merge commit**.


<!--
**Notes**

- requirements.txt and requirements-dev.txt are not used in the development
  environment, but they are kept for compatibility.
- Update the version with the following commands.
    - Do not use rc versions. The version strings of rc differ between PEP
      (`0.2.0rc1`) and SemVer (`0.2.0-rc1`).

```sh
# You can check the result with --dry-run.
$ uv version --bump major
$ uv version --bump minor
$ uv version --bump patch
```
-->

<!--
**Workflow after the merge**

After the merge, the Build and Release workflow (release.yml) runs the
following steps:

1. Check the version (`uv version --short`). If it is already released, the
   workflow stops there.
1. If the version is not tagged yet, create a tag (`git tag vX.Y.Z`) and push
   it to the repository.
1. Build the packages with `uv build`.
1. GoReleaser creates a GitHub release with the built packages.
1. The same packages are published to PyPI via Trusted Publishing.
-->
