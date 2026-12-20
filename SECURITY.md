# Security and release procedure

Report sensitive issues privately through GitHub private vulnerability reporting when available. Otherwise open a minimal issue asking for a private contact channel. Do not include private data or details that could put users at risk.

## Publisher maintenance

The verified publisher key is included. For future releases use the publisher tools from the source repository on a trusted computer. Review the changes and rebuild the manifest. Run Sign with window.bat after setup. Use the existing signing password. Verify the proof before committing release-public.json with the matching manifest and runtime files. Back up the encrypted key under %LOCALAPPDATA%\ChroniclerPublisher privately and store its password separately.

The desktop checks a newer manifest against the original installation's publisher.pub before offering or installing it. File digests cover the runtime and dependency lock. The release proof does not authenticate the initial ZIP, batch scripts, local Python environment or Chrome installation. This is separate from Windows Authenticode. Users must obtain a trusted initial installer. The client never accepts a replacement key from the network. Lost or compromised keys require a separately trusted replacement installation.

## Before making the repository public

- Secure the account with two-factor authentication and store recovery codes.
- Review collaborators, third-party app access, commit identities, branches, issues, artifacts and Actions logs. Names removed in current code may still appear in history.
- Enable available security settings, including dependency graph, Dependabot alerts, push protection, secret scanning and private vulnerability reporting. Review again after visibility changes.
- Protect main against deletion and force pushes. Use pull requests and review changes to the updater, lock and release files. Choose review rules appropriate for the number of maintainers.
- Never commit actual campaign files. Ignore rules do not remove tracked files or protect files deliberately added with force. Review staged changes and run a secret scan before publishing.
- The Dependabot file requests pip dependency updates. Regenerate windows.lock from reviewed Windows x64 Python 3.12 wheels and re-test before signing. A dependency PR alone does not update the installer lock.
