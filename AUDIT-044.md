# v0.4.4 audit follow-up

Baseline 1348581. The table describes implemented changes and remaining verification. See TEST RESULTS.txt for runtime coverage. This release does not certify a live Windows session.

| Finding | Change | Remaining check |
| --- | --- | --- |
| H1 Audio loss | Five-second PCM checkpoints, atomic WAV replacement, retry and local recovery | Power loss and full disk on Windows |
| H2 Capture scope | Confirm game address, require a recognized unique actor by default, omit textareas and restrict optional fields | Check custom sheets and private field styling |
| H3 Failed saves | Stage changes, sync append before deduplication, roll back failed writes and return a storage error | Physical media faults |
| H4 Partial drafts | Track expected files, flag gaps and require explicit partial drafts. Invalidate stale notes and archive revisions | Legacy sessions lack complete manifests |
| H5 Session boundaries | Separate reference retrieval from reports, exclude chat without a confirmed session timestamp, instruct the model to skip spoken recaps | Human review for speech and AI output |
| M1 Stale resources | Reassemble resource fragments within a session, actor, section and component | Custom DOM reordering |
| M2 Missed cards | Batch visible cards, retry pending transfers and report oversized records | Background throttling and very large sheets |
| M3 Stream health | Per-track meters, silence and stream checks, overflow flags, storage warnings | Live headset removal |
| M4 Timing | Shared monotonic start, actual block ranges, pause and frame metadata, chronological report inputs | Mixed speakers remain approximate |
| M5 Consent | Reset on campaign switch, separate sheet, chat, library and recap permissions | Reconfirm changed participants manually |
| M6 Pairing | Worker restricts the active tab and address. Stop all and per-address name storage | Installed Chrome and multiple profiles |
| M7 Privacy | Mask key, categorize errors, avoid raw exception output, document retention | Local data remains unencrypted |
| M8 Performance | Incremental log offset and range index, cached history and term counts, coalesced refresh, redraw only changed tabs | Benchmark a full campaign on Windows |
| M9 UI resilience | Reschedule polling after exceptions, skip damaged profiles and flag unreadable records | Corrupt or locked files may need manual repair |
| M10 AI completion | Reject incomplete responses, preserve record labels, join evidence once, show progress and optional rate estimate | Live token cost and quality |
| M11 Local bridge | Bounded workers, timeouts, pre-decode authorization and shutdown on disable | Verify firewall and port conflicts |
| L1 Installer | Versioned readiness and lock comparison, hashed Windows wheels and dependency check | Fresh Windows launch |
| L2 Tests | Portable browser path, development requirements and separate worker and browser checks | Automated Windows CI remains future work |
| L3 Maintainability | Separate recording and evidence modules and format modified application sources | Further split desktop UI orchestration |
