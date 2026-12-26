# Privacy notice for The Chronicler and The Watch Tower

Desktop v0.6.0 development preview · Chrome companion v0.4.6

## Recording

Get the group's agreement before recording. Confirm separate approval before using cloud processing or capturing Foundry content. Tell the group that playback can include notifications, other apps and conversations on the selected device. Recording can capture private asides. Pause or stop before sensitive discussions. Completed blocks may still process after a pause.

## What stays on the PC

Campaigns are stored as ordinary unencrypted files under %LOCALAPPDATA%\RPGCompanion\campaigns. With PREVIEW.txt in the installation, practice sessions go to the separate preview-campaigns directory instead. Depending on the features used, this includes audio, timing and recovery checkpoints, transcripts, imported reference excerpts, captured Foundry observations, AI reports and previous versions of edited files. The app does not automatically expire this data. Anyone with access to these files may read them. Keep backups private. To remove a session, close the application and delete the corresponding folder and any backup copies.

The Chrome extension remembers the character name by game address in local extension storage. Use **Forget name** on that game or clear the extension's data to remove it. The active tab binding is temporary. Pairing codes can remain on the system clipboard after copying. Clear the clipboard if needed.

## Data shared by optional features

- **The Watch Tower** reads rendered elements of the selected game tab. It sends selected character, chat or combat observations to the local bridge at 127.0.0.1 port 18743. Custom sheets can include unexpected text. Check captures and source permissions. The extension itself does not send observations to OpenAI.
- **Local** runs your selected whisper.cpp and Ollama programs. Local inference does not send campaign material to OpenAI. Only use tools from trusted sources. Whisper writes temporary text on disk. Ollama receives approved text over the local loopback interface. Other software on your PC may be able to access these files or the local service. The app does not sandbox third-party programs. Engine installers, updates and model downloads need network access. Get Whisper contacts Hugging Face and its download hosts. Get Qwen uses Ollama’s model registry. The selected model folder is remembered under %LOCALAPPDATA%\RPGCompanion\model-storage.json. Switching folders leaves previous models in place.
- **Hybrid** keeps speech recognition on the PC. Approved text including transcripts can be sent to OpenAI. **Cloud** can also send audio and game-system context to OpenAI for transcription. Both modes use your configured OpenAI account. Summaries and questions may send transcripts, game and campaign names, questions, notes, selected Foundry data and approved imported or historical excerpts. Live processing is off by default. Local recording works without an API key. The app does not save a typed API key to its campaign files. An environment variable may persist independently. See [OpenAI API data controls](https://platform.openai.com/docs/guides/your-data) for provider handling.
- **Updates** contact GitHub when requested or if startup checks are enabled. The updater requests release metadata and changed project files. GitHub receives network request information and, when needed for private access, authentication. No campaign files are included by the updater. A manually entered GitHub token is held in memory for the operation. CLI and environment credentials are managed separately. Dependency installation may contact PyPI. See [GitHub privacy](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).
- **Sharing** is manual. Review draft recaps for spoilers, personal information and incorrectly attributed events before sharing them.

The project has no central campaign database or built-in analytics. Do not submit recordings, character sheets, API keys, pairing codes, private URLs or unredacted logs in public issues.

## Desktop 0.5.0

The audio test holds short clips in memory for local playback. Listen privately because playback uses the default speakers. The app remembers device names in the campaign folder. Delete audio-devices.json while the app is closed to forget them. Draft edits and backups are unencrypted session files. Copying puts reviewed content on the operating system clipboard, which may keep or synchronize its history.
