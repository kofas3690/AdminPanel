# Releasing AdminPanel from any machine

Since 7.2.1, GitHub builds every release. On any machine you apply the update kit and push its tag. GitHub then runs the release check, builds the `.deb` and the `.rpm`, and makes the GitHub release. Then it waits for you to approve publishing the APT repository, and signs that with a **signing subkey**. Your main key never goes to GitHub.

## Every release

On whichever machine you are on, inside `~/adminpanel`:

```bash
tools/sync.sh --pull                                   # bring this copy up to date first
tools/apply-kit.sh ~/adminpanel-X.Y.Z-only.tar.gz SHA256
tools/release.sh                                       # checks here, then tags and pushes
```

`tools/release.sh` stops after the push and says so. On GitHub, under **Actions, Release**, the run builds and releases. Then it shows **Waiting for review: apt-publish**:
1. Open it in the GitHub app or on the website.
2. Press **Review deployments**, then **Approve and deploy**.

GitHub then signs and publishes the APT repository, and servers get the release with `sudo apt update && sudo apt upgrade` (or by themselves, from the Servers page's schedule).

Since 7.8.0 the same step publishes the .rpm to the dnf repository beside it (`rpm/` in the APT repository), signed with the same subkey, so Fedora, AlmaLinux and Rocky Linux servers get it with `sudo dnf upgrade`. Releasing here with `--local` does that too when `rpm` and `createrepo-c` are installed (`sudo apt install rpm createrepo-c`); without them it says the dnf repository was left out.

`tools/sync.sh` shows where the copy stands:
- whether it is behind or ahead of GitHub;
- changes that are not committed;
- tags that were never pushed;
- your APT repository folder, if this machine has one.

It never pushes. If a copy went its own way (the same kit applied on two machines), it says how to choose.

To do it all on one machine instead, signed with the main key, as before 7.2.1, use `tools/release.sh --local`.

## Setting it up, once

Do this on the machine that holds your APT signing key, inside `~/adminpanel`, after applying the 7.2.1 kit.

1. **Turn on two-step sign-in on GitHub** (Settings, Password and authentication). From now on, whoever can sign in as you could approve a release.
2. **Let gh change workflows and environments:** `gh auth refresh -s workflow` (once). Pushing the workflow file needs the `workflow` scope.
3. **Run the setup helper**: `tools/ci-setup.sh`. It asks before each step, and `tools/ci-setup.sh --check` shows what is done:
   - It makes a signing subkey under your APT key: `gpg --quick-add-key FINGERPRINT rsa4096 sign 2y`. gpg asks for the key's passphrase.
   - It writes the public key, now with the subkey, to `packaging/files/usr/share/adminpanel/apt-keyring.gpg`, and commits it here.
   - It makes the GitHub environment **apt-publish**, which only you can approve and only for tags `vX.Y.Z`.
   - It stores three secrets in that environment: the subkey's secret part only (`gpg --export-secret-subkeys SUBKEY!`, never the main key), its passphrase, and the subkey's fingerprint (the variable `APT_SIGNER`).
   - It makes a deploy key on the APT repository that can write there and nowhere else, and stores its private half as a secret. The copy on your machine is deleted.
4. **Release 7.2.1 from this machine:** `tools/release.sh --local`. 7.2.1 is signed with the main key, so every server can still check it. Installing it gives each server the key with the subkey. The .deb replaces the server's APT key only with a key that has the same main fingerprint. When GitHub then asks to publish 7.2.1 as well, you can approve it (it finds 7.2.1 already published and changes nothing) or reject it.
5. **From 7.2.2 on:** `tools/release.sh` on any machine, then approve on GitHub.

Approvals need a public repository, or a paid GitHub plan for a private one.

## A server that missed 7.2.1

A server that never installed 7.2.1 does not know the subkey. `apt update` then says the repository's signature cannot be checked. Give it the key once, the same command as when the repository was added:

```bash
curl -fsSL https://kofas3690.github.io/apt/key.asc | sudo gpg --dearmor --yes -o /usr/share/keyrings/adminpanel.gpg
```

Then check that the fingerprint is the one in the README.

## If something goes wrong

| What | What to do |
|---|---|
| The workflow says the tag is not on main | Tags are released only from main. Push main first, then the tag. |
| The build fails | Its log shows the release check's FAIL lines. Fix them, then release a new version: a published tag is never moved. |
| Publishing fails, "could not clone the APT repository" | The deploy key is missing or read-only: run `tools/ci-setup.sh` again. |
| Publishing fails, "could not sign" | The passphrase secret is wrong, or the subkey expired. Run `tools/ci-setup.sh` again; to extend the subkey: `gpg --quick-set-expire FINGERPRINT 2y SUBKEY`, then store it again. |
| "holds the MAIN key's secret part" | The wrong key was stored. Delete the secret on GitHub at once and store the subkey with `tools/ci-setup.sh`. Your main key was refused, not used. |
| You think the subkey leaked | Revoke it: `gpg --edit-key FINGERPRINT`, then `key N`, `revkey`, `save`. Publish once with `tools/release.sh --local`, so the APT repository's `key.asc` shows the revocation. Then make a new subkey with `tools/ci-setup.sh`. |

The workflow runs no third-party actions, only `git`, `gh` and this repository's scripts. The release check refuses a workflow that uses one.
