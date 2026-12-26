# From setup to your first recap

## Try local AI in the 0.6.0 preview

1. Close your normal installation. Extract the development ZIP into its own writable folder. Keep **PREVIEW.txt** next to **Start.bat**. Run **Start.bat** with 64-bit Python 3.12, Tcl/Tk and the Windows Python launcher. The Windows preview artifact includes locked Python packages. If using a source ZIP, first setup downloads them. Skip startup permissions for setup.
2. Check that the title says **Preview**. This copy uses `%LOCALAPPDATA%\RPGCompanion\preview-campaigns`. Your usual games remain in `campaigns`. Use practice material here. Leave your regular desktop shortcut in place and launch the preview from its own folder.
3. Choose a campaign and open **Settings → Local AI setup → Choose drive or folder**. Select a writable local disk or directory. The app remembers its **Chronicler Models** subfolder. Changing the selection leaves old downloads and recordings in place. Reconnect an unavailable drive or choose another. Use **Refresh space** to check it.
4. For transcription, extract the complete [whisper.cpp Windows x64 ZIP](https://github.com/ggml-org/whisper.cpp/releases/download/v1.8.2/whisper-bin-x64.zip) to its own folder. Keep the DLLs beside **whisper-cli.exe**. This is a CPU option. Choose **Select whisper-cli.exe** and approve only the installation you trust. Click **Get Whisper** for Large v3 Turbo weights (about 1.62 GB, requires 3 GiB free), then **Test Whisper**. This checks decoding with generated silence. Test speech separately below.
5. For local text, install [Ollama for Windows](https://ollama.com/download/windows). Choose **Select ollama.exe**. Look under `%LOCALAPPDATA%\Programs\Ollama` if needed. Keep **qwen3:8b** for the first test. Click **Get Qwen** (7 GiB free required for 8B or 12 GiB for 14B), then **Test local AI**. This checks both engines with sample input. You can skip this step for transcription alone or Hybrid.
6. **Check GPU** reports a snapshot of NVIDIA memory when available. It does not establish that either engine used the GPU. A GPU-capable Whisper build requires its own compatible dependencies. Select **Use CPU for Whisper** to disable acceleration if needed. Start with post-session processing. Check speed and memory before enabling live processing while playing.

Choose the tools again on each launch. The drive selection persists. Models already on that drive are reused. The Chronicler starts its own Ollama service on the PC for the selected model folder, requests one loaded model at a time and asks Ollama to unload after 60 idle seconds. **Stop Ollama** closes that service. Other installed Ollama services may still be running.

### First local test

With consent, select your Discord playback device and microphone. Keep live processing off. Record one minute, including a made-up fact such as “The party found a silver key at the well.” Click **Stop & finish**. Play back the WAV tracks. Choose **Settings → Local AI setup → Transcribe locally**. This fills missing transcripts only and needs no Qwen model. Check **Transcript** for the fact and names. Never assume a silence test proves the right microphone is selected.

With both engines ready, check that **AI processing** says **Local**. Choose **Process saved audio / retry**, then **Draft player recap**. Review the source choices and compare the results to what was said. Use **Review / copy** before sharing. Drafting does not post to Discord. Local errors do not switch providers. A long recording may take several passes. If a request exceeds the local context, shorten the question or exclude extra references.

### Processing choices

| Mode | Speech | Notes, reports, questions and recaps | OpenAI API |
| --- | --- | --- | --- |
| Local | Whisper on your PC | Qwen3 on your PC | Unused |
| Hybrid | Whisper on your PC | Approved text sent to OpenAI | Paid |
| Cloud | Approved audio sent to OpenAI | Approved text sent to OpenAI | Paid |

Changing mode clears live processing and cloud consent. Changing campaign also resets recording and Foundry permissions and returns to Local. The startup option for paid live notes explicitly selects Cloud with both permissions. Recording without live AI works without the extra tools.

## Install the stable release on Windows

1. Open the [latest release](https://github.com/flyn28261/the-chronicler-public/releases/latest). Under Assets, choose the Windows ZIP. The two source archives are for developers.
2. Install 64-bit Python 3.12 with the Python launcher and Tcl/Tk. Extract the ZIP into a writable folder and run **Start.bat**. Keep this folder after updating.
3. Choose your campaign and role. Keep separate campaigns for separate games. Review permissions again whenever the group changes.
4. To check your version, open **Settings → Check for updates**. You can decline installation. The screenshot shows v0.4.6.

![Settings showing Check for updates and the installed version](docs/settings.webp)

## Make a one-minute practice recording

Get permission from everyone before recording. In **Settings**, choose the playback device used by Discord and your own microphone. The recorder hears other sounds on that playback device too. Silence notifications or use a dedicated output.

Leave live processing off to try local recording without an API key. Start a session, speak and have a consenting player answer. Check both meters. Click **Stop & finish**, then **Open session folder** and listen to both WAV tracks before game night.

## Pair Foundry in Chrome (optional)

![The Watch Tower version 0.4.6 in Chrome](docs/extension.webp)

With GM approval, open chrome://extensions, disable older copies, enable Developer mode and choose **Load unpacked**. Select Foundry_Companion from the extracted ZIP. Keep that folder in place. Desktop updates leave the installed Chrome extension alone.

1. Select the campaign first. Click **Pair Foundry** beside the recording controls or open the **Foundry** tab. Enable capture with GM approval. Keep the pairing code private.
2. Join the correct Foundry VTT world in Chrome and wait for the game to load. Open just your character sheet. Check the game address in The Watch Tower, enter your character name exactly as displayed and paste the code.
3. Select approved sources, confirm consent and choose **Start monitoring**. Begin recording in the desktop app. Visit the sheet tabs you want to capture and check that observations arrive.
4. Stop monitoring after play. Pair again after a reload or when the next session starts.

## Review before sharing

Select the saved session. Check your mode before choosing **Process saved audio / retry**. In Hybrid or Cloud, review the cost estimate and sources before sending approved material to OpenAI. Check [privacy details](PRIVACY.md) with the group.

For a Discord recap, use **Draft player recap**. Verify names, loot, objectives and who knows each detail. Remove private conversations, GM information and unsupported guesses. Copy the reviewed text into Discord yourself.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Startup stops | Run Setup.bat and review setup.log privately. Check that the Windows launcher can run Python 3.12. |
| Missing voices | Confirm the exact output selected in Discord, including Game versus Chat on a headset. Check your mic separately. |
| No Foundry data | Confirm recording is active, reload the game, then pair again. Close duplicate sheets and scroll the visible section. |
| Recording interrupted | Select the saved session and choose Recover audio locally. Preserve the pending folder until you check the recovered tracks. |
| Public update asks for a token | Cancel. Confirm you installed the public Windows package and retry later. Public updates do not require a token. |
| Update signature fails | Stay on the working version. Report the version and error without sharing keys, codes, logs or recordings. |

With the app closed, back up %LOCALAPPDATA%\RPGCompanion\campaigns before replacing an installation. A backup contains sensitive session material. Store it privately.

## Audio and sharing in desktop v0.5.0

1. Choose your campaign and confirm recording consent. Under Settings check free space, select the output used by Discord and choose your microphone. Select None if you want only the playback track.
2. Select **Test audio (5 seconds)** and confirm. Play an approved sound and speak. Listen to each track separately on your default speakers. A signal alone does not establish that the correct device is selected. Close to discard. Actual recordings store device names in audio-devices.json inside the campaign.
3. After stopping, select the saved session. **Draft player recap** offers to transcribe missing WAV tracks. It asks permission before paid processing. Optional price fields in Settings use your own estimates. Extra synthesis calls may increase the total.
4. Read the draft against the transcript. Timestamps refer to approximate block starts. Spoken secrets can still appear. Use **Save edits** for a local copy in player-recap-edited.md. Older edits are retained under versions. **Review / copy** can reopen your edits without contacting OpenAI.
5. Open **Discord messages**. Check each part, select **Reviewed this part**, then **Copy for Discord**. Paste manually and repeat with Next. Message splitting prefers headings and paragraphs and uses a conservative 1,900-unit limit. Remove pings and close markup before copying. The local preview may differ from Discord.

## Desktop v0.5.1

The session heading displays AI work and elapsed time. Recording time remains separate.
In Review / copy, Edit Markdown retains the original gap list. Preview and Discord messages show a short warning. Hide timestamps affects those two views only.
Check Reviewed this part for each message before copying it. Copy all is for saving the complete reviewed text elsewhere. Use Copy for Discord for one message at a time.
