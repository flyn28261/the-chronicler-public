# The Chronicler development checklist

[Installation and usage](README.md) · Windows desktop and [The Watch Tower Chrome extension](Foundry_Companion/INSTALL.txt)

## v0.4.3 baseline

- [x] Record playback and microphone separately on Windows without a Discord bot or server.
- [x] Provide an RPG dashboard, campaign profiles and rulebook import.
- [x] Generate transcripts, private reports and player recap drafts.
- [x] Render Markdown and mask API key entry.
- [x] Request startup permissions and default paid live processing to off.
- [x] Pair Chrome before recording and remember the character name.
- [x] Display observed Foundry character data, inventory, combat and quests.

## v0.5.0 proposed milestones

1. **Recording confidence.** Show a preflight check for both audio inputs and free space. Test muted microphones, disconnected headsets and a four-hour session with interruptions.
2. **Session-only notes.** Give players a recap mode limited to the selected session. Link claims to transcript times or approved observations. Test two campaigns with overlapping names and a GM-only clue. Require zero cross-campaign references.
3. **Discord review.** Preview editable Markdown, preserve bold and lists, and split long recaps at section boundaries. Copy only after review. Test long names, nested lists and spoiler markers.
4. **Release gate.** Test recovery on a copy of an interrupted session, verify existing campaign data, and demonstrate an upgrade and fallback on Windows before distribution.

## v0.5 — Session notes and reliability

Target workflow: confirm permissions, pair Foundry if desired, check audio, record locally, stop, generate notes, review and copy for Discord.

- [x] Generate notes with one click after recording ends.
- [ ] Filter unrelated conversation and table chatter.
- [ ] Exclude spoken recaps of earlier sessions from current events.
- [ ] Improve PC and NPC name recognition.
- [ ] Separate confirmed events from speculation and plans.
- [ ] Keep spoilers, private information and external lore out of player notes.
- [x] Format the recap as Discord Markdown.
- [x] Add Copy for Discord without automatically posting.
- [x] Split long messages while preserving formatting.
- [x] Allow corrections before sharing and save edits.
- [x] Show separate microphone and playback meters.
- [x] Offer a short recording and playback test.
- [x] Alert on recording failures.
- [x] Autosave and recover interrupted sessions.
- [x] Remember audio device choices.
- [ ] Offer opt-in secure key storage.
- [x] Estimate processing costs before upload.

## 0.6.0 local processing preview

- [x] Choose a local model drive and show available space.
- [x] Separate test campaigns from regular sessions in the preview.
- [x] Support local transcription, local Qwen text and optional Hybrid text processing.
- [x] Keep local-only failures local and expose standalone transcription.
- [ ] Measure speed and memory use during a real Windows session with Foundry and Discord.
- [ ] Compare a player recap with the original, checking name spelling and GM-only details.
- [ ] Verify optional GPU acceleration on a physical PC.
- [ ] Review changes and sign before public distribution.

## Foundry follow-up

- [ ] Improve character synchronization.
- [ ] Remember a character per campaign.
- [ ] Track inventory additions and removals.
- [ ] Distinguish equipped items.
- [ ] Track currency changes.
- [ ] Track health and resource changes.
- [ ] Detect combat rounds more accurately.
- [ ] Count only confirmed damage dealt and received.
- [ ] Improve quest progress detection.
- [ ] Prevent duplicate events after reconnecting.
- [ ] Reconnect the extension automatically when authorized.
- [ ] Display connection status and last sync time.

## v0.7 — Campaign history

- [ ] Maintain an NPC directory.
- [ ] Record relationships and affiliations.
- [ ] Maintain a location directory.
- [ ] Build a campaign timeline.
- [ ] Track active and completed quests across sessions.
- [ ] List unresolved mysteries.
- [ ] Keep party loot history.
- [ ] Show character progression.
- [ ] Search past sessions.
- [ ] Generate a previous-session refresher separately from new events.
- [ ] Cite session sources in AI answers.
- [ ] Separate player and GM knowledge.
- [ ] Enforce campaign isolation across all features.

## v0.8 — Additional features

- [ ] Expand Cosmere RPG support.
- [ ] Add Dungeon Crawler Carl campaign support.
- [x] Open Foundry VTT pairing directly from the session controls.
- [ ] Explore speaker identification.
- [ ] Support custom campaign themes.
- [ ] Export PDF session reports.
- [ ] Back up and restore campaigns.
- [x] Add desktop update checks and installation with confirmation (v0.4.5).
- [ ] Package a standalone Windows installer.
- [x] Offer offline transcription after model setup in the 0.6.0 preview.

## Validation still needed

See [packaged test results](TEST%20RESULTS.txt) for the simulation coverage.

- [ ] Record and replay both Windows audio sources.
- [ ] Install the Chrome extension and verify pairing before recording.
- [ ] Check live Foundry synchronization with player permissions.
- [ ] Verify optional OpenAI processing and local-only mode.
- [ ] Run a four-hour recording test.
- [ ] Disconnect the internet and retry processing after reconnection.
- [ ] Recover a recording after unexpected shutdown.
- [ ] Switch campaigns and verify that data stays separate.
- [ ] Check logs, exports and the UI for exposed credentials.
- [ ] Compare a recap against a consented local transcript. Verify events, loot, names and session boundaries. Keep private test data out of Git.
