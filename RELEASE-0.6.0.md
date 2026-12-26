# The Chronicler 0.6.0 • Local AI preview

Unsigned development build for Windows. No change to the public update feed or the separate 0.5.2 candidate. The Watch Tower remains at 0.4.6.

- **Local** uses whisper.cpp for English audio and Ollama with Qwen3 for notes, reports, questions and draft player recaps. No OpenAI key is required.
- **Hybrid** transcribes on the PC. Approved text goes to OpenAI for paid generation.
- **Cloud** keeps the OpenAI audio and text workflow. Switching modes resets live processing and cloud consent.
- Select a model drive, check NVIDIA memory, verify downloaded Whisper weights, test local engines or transcribe missing WAV tracks separately.
- Local processing errors retain recordings. There is no automatic switch to cloud processing.

Use **Start.bat** from a fresh extraction with **PREVIEW.txt** present. See [the setup guide](GUIDE.md). Do not sign or publish this preview. Local engine binaries and weights are separate downloads. Run the one-minute exercise before trying a full session. Test quality and GPU load on your own hardware. The preview does not separate voices on a shared output track.
