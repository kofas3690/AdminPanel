**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.62.3_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: running tools/release.sh again
- **A finished release is recognised.** Before, running `tools/release.sh` again for a version already released ended with *FAIL tag already exists on GitHub*. That happened, for example, when it was pasted under an apply that stopped. Now it says *is released already*, runs nothing and asks nothing. A version counts as released when its tag is on GitHub at this commit, its GitHub release exists, and the APT repository has it.
- **A half-finished release can be finished.** The release check now accepts a tag that is on this very commit, here or on GitHub. So when the GitHub release or the APT publish failed after the tag was pushed, running `tools/release.sh` again goes on from there, as it always meant to. A tag on another commit is still refused: a released version is never moved.

**Tip:** to apply a kit and release it only if it applied, use one line:

```bash
tools/apply-kit.sh --release ~/adminpanel-X-only.tar.gz SHA256
```

The panel itself is unchanged.

### Under the hood
- `tools/release.sh` and `tools/release-check.sh`.
- Tests: `tests/test_release.py`, covering everything done, and a version not yet in the APT repository.
