# The Chronicler v0.6.0 • Local AI preview

Windows desktop RPG recorder with the optional **The Watch Tower** Chrome extension. The app runs on the player's PC. It needs no Discord bot or server changes.

**[Stable Windows releases](https://github.com/flyn28261/the-chronicler-public/releases/latest)** · [First session and troubleshooting](GUIDE.md)

**Unsigned development branch.** Extract into a new directory and keep PREVIEW.txt beside Start.bat. This build uses separate test campaigns. It does not replace the stable installation. [Try local AI on Windows](GUIDE.md) · [Preview notes](RELEASE-0.6.0.md)

Choose **Local** for English transcription with whisper.cpp and text with Ollama, **Hybrid** for local speech and paid OpenAI text, or **Cloud** for paid OpenAI processing. Local mode requires separate tool and model downloads. Choose a model drive in Settings. Obtain the group's consent before recording or sharing material.

| Desktop settings (v0.4.6) | Chrome extension (v0.4.6) |
| --- | --- |
| ![Desktop update controls](docs/settings.webp) | ![The Watch Tower extension](docs/extension.webp) |

[Windows setup](START%20HERE.txt) · [Chrome pairing](FOUNDRY%20START%20HERE.txt) · [Audit follow-up](AUDIT-044.md) · [Tests](TEST%20RESULTS.txt) · [Roadmap](ROADMAP.md)

[Privacy](PRIVACY.md) · [Security and publisher setup](SECURITY.md) · [License](LICENSE)

**Current preview** retains the [0.5.2 API settings changes](RELEASE-0.5.2.md) · [Windows packaging](PACKAGING.md). The Watch Tower remains at v0.4.6.

## Getting started

Back up the campaign folder and extract into a new directory. Use 64-bit Python 3.12 with the Windows launcher and Tcl/Tk. Start.bat creates a virtual environment on first run and when windows.lock changes. Setup.bat can be run manually. The full distribution contains the locked wheels. GitHub source downloads fetch them from PyPI. This is a Python application, not a signed executable.

Select or create a campaign, choose Player or GM, and confirm permissions with the group. Use separate campaigns for separate worlds or roles. The app initially offers Cosmere RPG and Dungeon Crawler Carl. Switching campaigns resets permissions. Review them again if participants change. An API key is unnecessary for recording.

### Launch with the d20 and quill

Run **Start.bat** once. On Windows, The Chronicler creates a **The Chronicler** shortcut next to Start.bat. Use **Settings → Create desktop shortcut** to put one on your desktop. The shortcut always opens the original Start.bat, including after an update. Keep the installation folder in place.

If Windows blocks shortcut creation, Start.bat still works. To make a shortcut manually, right-click Start.bat and select **Show more options → Create shortcut**. Open the shortcut’s **Properties → Shortcut → Change Icon → Browse** and pick **TheChronicler.ico** in the installation folder. If you move the folder, remove the old shortcut and run Start.bat again.

### Windowed startup

Launch with the d20 shortcut or **Start.bat**. The command window closes after setup and launch. It can appear briefly while Windows runs the batch file. Startup failures show a dialog.

If the black window stays open on an existing public installation, download **Chronicler-Windowed-Start.zip** under Assets. Close the app, right-click the shortcut and choose **Open file location**. Extract both **Start.bat** and the **tools** folder into that original folder, replacing Start.bat. Keep the existing shortcut. In-app updates run in a separate folder and leave these startup files in place.

## Desktop updates
 
Settings shows the running version above the update button. After an upgrade, it also shows the previous version when available. A fresh install shows Original installation.

Use **Settings → Check for updates**. The installed version is shown at the top of Settings. If a newer release exists, read the notes and choose Yes to install and restart. Canceling leaves your installation unchanged. Check on startup is optional and off by default. Checks try anonymous access first and never install silently.

This public channel needs no GitHub credentials. If moving from the private build, install the public ZIP in a new folder once to switch channels.

Use Start.bat in the original installation folder for every launch. Updates are blocked while recording or processing. Leave the window open during installation. New desktop files are staged in .updates and checked against the release manifest from GitHub. A changed dependency lock triggers a separate environment and requires internet access. Newer updates require an Ed25519 signature matching the public key pinned in the original installation. The first installation must come from a trusted source.

The previous version stays available. If a new desktop fails before its startup confirmation, the launcher reopens the previous version. To return to the original packaged version manually, close the app and rename the .active file in the installation folder to .active.saved. Keep the parent folder, Start.bat, .venv and .updates together. Campaigns stay in the usual separate data folder. The updater makes no changes to the extension Chrome has loaded. Load The Watch Tower v0.4.6 separately to use its generic character example.

### Publishing a desktop update

Change VERSION in updater.py, run `python build_feed.py "Release notes"` and follow [the publisher instructions](SECURITY.md) to sign and commit update.json, release-public.json and the matching runtime files together. Generate from clean source with LF line endings for runtime files. Update checks compare numeric versions, independent of GitHub tags. The launcher protocol, Windows batch scripts and Python prerequisite are fixed for this channel. Deliver launcher changes through the full Windows ZIP and a compatible launcher patch.

## Recording and recovery

- Choose the endpoint carrying Discord and optionally your microphone. All playback on the chosen endpoint can be recorded. Prefer a dedicated endpoint. Check both meters, stop a practice session and listen to the WAVs. A silent meter may simply indicate nobody is speaking.
- Pause discards incoming audio. Processing of saved blocks may continue. The timer includes pauses. Track timing, gaps and pause metadata accompany the minute WAVs. Order within each block is approximate. Remote voices are mixed.
- The recorder checkpoints mono audio about every five seconds. Keep at least 1 GB available for four hours with two tracks and more for long campaigns. Restore storage before retrying a failed save. A forced exit can lose any uncommitted audio.
- After a crash, select the saved session and use Recover audio locally. The app assembles intact checkpoints. Interrupted recordings remain marked for review. Missing or corrupt audio cannot be reconstructed. Older recordings without manifests have limited gap detection.
- Audio and local data are ordinary unencrypted files in %LOCALAPPDATA%\RPGCompanion\campaigns (preview-campaigns for this preview). Back up with the app closed. Delete unwanted session folders, including their versions and checkpoints, when no longer needed. Avoid sharing a complete campaign folder. API keys are masked and held in memory or read from OPENAI_API_KEY. Do not include keys in support messages.

## AI processing

Live processing is off by default. After recording, use Process saved audio / retry in the selected mode. Only Hybrid and Cloud require cloud consent and a separately billed OpenAI API key. Optional rate fields provide a rough estimate based on user-supplied prices, not a billing cap. Silence, reuse, model usage, retries and extra synthesis calls change costs. Review the selected uploads. Text and audio models are editable.

Session reports use current-session transcripts and explicitly approved Foundry sources. Live minute notes use audio only. Ask AI can use private campaign material when enabled, including imported PDF, TXT and Markdown excerpts and previous summaries. Scanned PDFs need text extraction first. Only import material appropriate to your role.

Draft player recap uses transcripts and, if separately approved, confirmed-time chat and visible combat observations. It excludes character records and reference files. Spoken secrets and recaps can still enter transcripts. Check names, uncertain events, table talk, spoilers and omissions before sharing. The app never publishes a draft automatically. Correct a transcript in the session folder, save as UTF-8 and run processing again. Superseded reports and notes are copied to versions.

## Foundry limitations

Read-only observations depend on visible sheet structure, browser scheduling and selected permissions. Values can be stale and missing rows do not establish deletion. Damage rolls are not proof of applied damage. Check timestamps and verify critical details in the game. Unverified chat remains available for local review. One active tab is enforced within a single extension installation. Character names use the origin and path, so different worlds served at the same address can share the remembered name. Use Forget name when needed.

## Troubleshooting

If setup fails, inspect setup.log privately. Confirm that py -3.12 works and the ZIP has been extracted. For missing audio, verify Windows audio access and Discord's output device. For failed pairing, check that only one desktop and extension copy is active, then reload the game and pair again. The bridge uses 127.0.0.1 port 18743. Keep it local. Confirm the extension status after several seconds. Background tabs can be throttled.


## License

Original project code is offered under **MIT OR GPL-3.0-only**, at your choice. See [LICENSE](LICENSE), [MIT](LICENSE-MIT) and [GPLv3](LICENSE-GPL-3.0). Bundled dependencies retain their own licenses.
