# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [2.0.3-amd-ja] - 2026-12-25
### Added
- `model_options.whispercpp.compute_device` setting (`auto` / `gpu` / `cpu`) in
  `src/config_schema.yaml`, `config.yaml.example`, and Settings → Engine & GPU.
- Automatic Vulkan startup fallback in `src/whispercpp_server.py`: in `auto` mode, if
  `whisper-server.exe` exits immediately (e.g. older AMD Vega iGPUs, Vulkan Flash
  Attention incompatibility, or VRAM exhaustion), the app automatically retries with
  `--no-flash-attn` and then `--no-gpu` (CPU mode).
- Detailed startup failure diagnostics in `src/whispercpp_server.py` and `src/engine.py`:
  surfaces Windows exit codes (including `STATUS_ILLEGAL_INSTRUCTION 0xC000001D` and
  `STATUS_DLL_NOT_FOUND 0xC0000135`), the error line from `whisper-server.log`, and the
  log file path directly in the UI.

### Changed
- Portable Windows release (`v2.0.3-amd-ja`) now bundles `whisper-server.exe` built with
  `-DGGML_NATIVE=OFF -DBUILD_SHARED_LIBS=ON -DGGML_BACKEND_DL=ON -DGGML_CPU_ALL_VARIANTS=ON`
  (generic x86-64 core binaries with dynamic CPU backend DLLs from baseline x64/SSE4.2
  through Haswell/AVX2 and Zen4/AVX-512 plus `ggml-vulkan.dll`), eliminating illegal
  instruction crashes on CPUs without AVX-512 (such as Ryzen 4000 / Zen 2).
- Settings → Engine & GPU (`src/ui/settings_page.py`, `src/ui/theme.py`) now disables the
  `faster-whisper` card in portable builds (where `faster-whisper` is intentionally
  excluded) with clear guidance to use `whisper.cpp` with `Compute device = CPU`.

### Fixed
- `whisper-server.exe` built on Zen 5 (`GGML_NATIVE=ON`) crashing immediately on non-AVX-512
  CPUs (e.g. AMD Ryzen 9 4900H / Zen 2).
- Portable build silently reverting engine selection from `faster-whisper` back to
  `whisper.cpp` while leaving the Settings UI out of sync.
- `WhisperCppServer.device_info()` reporting a Vulkan GPU name when running in CPU mode.

## [2.0.2-amd-ja] - 2026-12-24
### Added
- Lightweight UI internationalization (`src/ui/i18n.py`, `src/ui/locales/ja.json`) with live
  Japanese / English switching (`appearance.ui_language`: `auto` / `ja` / `en`) and Windows
  Japanese UI font selection (`Meiryo UI` / `Meiryo` / `BIZ UDPGothic` with monospace fallback).
- Japanese documentation ([README.ja.md](README.ja.md), [INSTALL.ja.md](INSTALL.ja.md)) with
  reciprocal language switcher links in `README.md` and `INSTALL.md`.
- Double-click Windows startup registration and removal scripts (`register_startup.bat`,
  `unregister_startup.bat`) and portable executable support (`WhisperWriter.exe`) in
  `create_shortcut.ps1`.
- GPL v3.0 modification and third-party license notices (`packaging/NOTICE_MODIFICATIONS.txt`,
  `packaging/THIRD_PARTY_LICENSES.txt`) and Corresponding Source bundling (`source/`) in
  `packaging/build_release.ps1`.

### Changed
- Changed default `post_processing.input_method` to `clipboard` in `src/config_schema.yaml`
  for reliable Japanese / CJK text insertion out of the box.
- Improved `packaging/build_release.ps1` to bundle `src/ui/locales`, startup scripts, docs,
  and licenses, and to create the ZIP archive via Python's `zipfile` module.

### Fixed
- Windows right Alt hotkey (`alt_right`) not triggering: mapped `pynput` `Key.alt_gr` (and
  `Key.alt`) in `src/key_listener.py`.
- Standalone Alt hotkey moving focus to the target editor's menu bar on key release: added
  Windows menu-mask key (`VK 0xE8`) suppression in `src/key_listener.py`.
- Clipboard paste reliability on Windows (`src/input_simulation.py`): send explicit `VK_V`
  (`0x56`) with inter-key delays and restore the previous clipboard asynchronously after 0.5 s
  only if unchanged.

## [2.0.2-amd] - 2026-10-19
### Fixed
- "500 Server Error ... /inference" on every dictation when another program (e.g. a WSL or
  Docker service) already listens on port 8080: the app reused that server blindly. It now
  only reuses a real whisper-server (`Server: whisper.cpp` header) and otherwise starts the
  bundled one on a free port.

## [2.0.1-amd] - 2026-10-16
### Fixed
- "No module named 'faster_whisper'" on start: the portable release does not ship
  faster-whisper, so the engine now switches to the bundled whisper.cpp instead. From source,
  a missing faster-whisper is pip-installed automatically.
- Missing whisper.cpp model: `ggml-large-v3-turbo.bin` is downloaded into `models` (or
  `%APPDATA%\WhisperWriter\models` when the program folder is read-only) on first start,
  with progress in the status pill.
- `start.bat` creates `.venv` and installs the dependencies itself on the first start.

## [2.0.0-amd] - 2026-10-16
### Added
- Portable Windows release (`packaging/build_release.ps1`): `WhisperWriter.exe` with a bundled
  whisper.cpp Vulkan server, `whisperwriter-mcp.exe` for Claude Code, and a `models` folder
  that is picked up automatically. Settings live in `%APPDATA%\WhisperWriter`.
- Completely new PySide6 (Qt 6) interface: one main window with session history, live
  record dock, Claude Code context panel, Ctrl+K command palette and in-window settings.
- Session history: every dictation is stored in a local SQLite database with full-text
  search (FTS5); sessions split automatically after an idle gap or manually.
- MCP server (`src/mcp_server.py`) so Claude Code can search and read past dictations.
- Claude Code aware typing: detects Claude Code in the focused terminal, never presses
  Enter there and wraps file names in backticks.
- Project vocabulary, fed to Whisper as part of the initial prompt.
- Floating recorder pill with live waveform that never steals focus.
- "Send last dictation" and "Send session" (plus a send icon per dictation): paste into the
  most recent Claude window (desktop app or Claude Code terminal) and submit right away
  (`claude_code.submit_on_send`, on by default).
- Microphone picker in the record dock, crash log (`%APPDATA%\WhisperWriter\crash.log`), app
  icon, and an autostart shortcut (`create_shortcut.ps1 -Autostart`).
- Session summaries with the local LLM, stored with the session and exposed over MCP.
- Appearance settings: dark, light or system theme and four accent colours.
- Real GPU detection: the engine card shows the device whisper-server picked.

### Changed (continuous mode)
- The microphone stays open while a segment is transcribed, so nothing said meanwhile is lost.
- Stop (■, record button or hotkey) now ends continuous mode; cancel and stop never block the UI.
- Claude Code is detected by window title plus a running Claude process.

### Changed
- Settings apply in-process; only the engine/servers whose settings changed restart.
- Engine start-up runs in the background, so the window opens instantly.
- `faster-whisper` is imported lazily (not loaded at all for the whisper.cpp engine).
- A second launch now brings the running instance to the front instead of exiting silently.

### Fixed
- The hotkey listener was started again after every transcription, stacking listeners.

### Removed
- PyQt5 UI (old main, settings and status windows) and the restart-on-save flow.

## [Unreleased — upstream]
### Added
- New settings window to configure WhisperWriter.
- New main window to either start the keyboard listener or open the settings window.
- New continuous recording mode ([Issue #40](https://github.com/savbell/whisper-writer/issues/40)).
- New option to play a sound when transcription finishes ([Issue #40](https://github.com/savbell/whisper-writer/issues/40)).

### Changed
- Migrated status window from using `tkinter` to `PyQt5`.
- Migrated from using JSON to using YAML to store configuration settings.
- Upgraded to latest versions of `openai` and `faster-whisper`, including support for local API ([Issue #32](https://github.com/savbell/whisper-writer/issues/32)).

### Removed
- No longer using `keyboard` package to listen for key presses.

## [1.0.1] - 2024-01-28
### Added
- New message to identify whether Whisper was being called using the API or running locally.
- Additional hold-to-talk ([PR #28](https://github.com/savbell/whisper-writer/pull/28)) and press-to-toggle recording methods ([Issue #21](https://github.com/savbell/whisper-writer/issues/21)).
- New configuration options to:
  - Choose recording method (defaulting to voice activity detection).
  - Choose which sound device and sample rate to use.
  - Hide the status window ([PR #28](https://github.com/savbell/whisper-writer/pull/28)).

### Changed
- Migrated from `whisper` to `faster-whisper` ([Issue #11](https://github.com/savbell/whisper-writer/issues/11)).
- Migrated from `pyautogui` to `pynput` ([PR #10](https://github.com/savbell/whisper-writer/pull/10)).
- Migrated from `webrtcvad` to `webrtcvad-wheels` ([PR #17](https://github.com/savbell/whisper-writer/pull/17)).
- Changed default activation key combo from `ctrl+alt+space` to `ctrl+shift+space`.
- Changed to using a local model rather than the API by default.
- Revamped README.md, including new Roadmap, Contributing, and Credits sections.

### Fixed
- Local model is now only loaded once at start-up, rather than every time the activation key combo was pressed.
- Default configuration now auto-chooses compute type for the local model to avoid warnings.
- Graceful degradation to CPU if CUDA isn't available ([PR #30](https://github.com/savbell/whisper-writer/pull/30)).
- Removed long prefix of spaces in transcription ([PR #19](https://github.com/savbell/whisper-writer/pull/19)).

## [1.0.0] - 2023-05-29
### Added
- Initial release of WhisperWriter.
- Added CHANGELOG.md.
- Added Versioning and Known Issues to README.md.

### Changed
- Updated Whisper Python package; the local model is now compatible with Python 3.11.

[Unreleased]: https://github.com/savbell/whisper-writer/compare/v1.0.1...HEAD
[1.0.1]: https://github.com/savbell/whisper-writer/releases/tag/v1.0.0...v1.0.1
[1.0.0]: https://github.com/savbell/whisper-writer/releases/tag/v1.0.0
