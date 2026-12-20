# From setup to your first recap

## Install on Windows

1. Open the [latest release](https://github.com/flyn28261/the-chronicler-public/releases/latest). Under Assets, choose the Windows ZIP. The two source archives are for developers.
2. Install 64-bit Python 3.12 with the Python launcher and Tcl/Tk. Extract the ZIP into a writable folder and run **Start.bat**. Keep this folder after updating.
3. Choose your campaign and role. Keep separate campaigns for separate games. Review permissions again whenever the group changes.
4. To check your version, open **Settings → Check for updates**. You can decline installation. The screenshot shows v0.4.6.

![Settings showing Check for updates and the installed version](docs/settings.webp)

## Make a one-minute practice recording

Get permission from everyone before recording. In **Settings**, choose the playback device used by Discord and your own microphone. The recorder hears other sounds on that playback device too. Silence notifications or use a dedicated output.

Leave paid live processing off to try local recording without an API key. Start a session, speak and have a consenting player answer. Check both meters. Click **Stop & finish**, then **Open session folder** and listen to both WAV tracks before game night.

## Pair Foundry in Chrome (optional)

![The Watch Tower version 0.4.6 in Chrome](docs/extension.webp)

With GM approval, open chrome://extensions, disable older copies, enable Developer mode and choose **Load unpacked**. Select Foundry_Companion from the extracted ZIP. Keep that folder in place. Desktop updates leave the installed Chrome extension alone.

1. Select the campaign first. Open **Foundry** in the desktop app and enable capture. Keep the pairing code private.
2. Open your game in Chrome. Open just your character sheet. Check the game address in The Watch Tower, enter your character name exactly as displayed and paste the code.
3. Select approved sources, confirm consent and choose **Start monitoring**. Begin recording in the desktop app. Visit the sheet tabs you want to capture and check that observations arrive.
4. Stop monitoring after play. Pair again after a reload or when the next session starts.

## Review before sharing

Select the saved session. **Process saved audio / retry** uses the API and may incur charges. Review the cost estimate and sources first. AI processing sends selected material to OpenAI. Check [privacy details](PRIVACY.md) with the group.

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
