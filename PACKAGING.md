# Windows releases

1. Review the code and update the desktop version, release notes, setup text and manifest on a release branch. Include RELEASE-X.Y.Z.md. Leave out stale release-public.json on unsigned development branches.
2. Sign locally on the publisher computer using the existing encrypted key. Only release-public.json goes back to GitHub. Confirm that the public key still matches the original installation.
3. Inspect the Windows checks in Actions. A push on main that changes the signed proof runs tests and prepares a seven-day artifact. A manual run also verifies the package. Unsigned development builds can run unit tests but cannot publish.
4. Publish a normal GitHub release for the reviewed commit with tag vX.Y.Z. No ZIP upload is needed. The release workflow checks the tag against the signed manifest, runs the desktop and worker tests, verifies every runtime file and dependency, and attaches the full Windows ZIP, the two-file launcher patch and a SHA-256 file for each. Only the upload job receives write access.
5. Check the release assets after the run. If an asset is already present the workflow leaves it alone. Investigate failures before retrying. A release can be visible before its assets arrive.

The signing proof covers the runtime manifest. The ZIPs, Windows batch files, tools/windowed.py and documentation are outside this signature. Review packaging and workflow changes independently. Never upload signing credentials to GitHub.
