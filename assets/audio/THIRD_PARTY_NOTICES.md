# Third-party notices: audio assets and capture

The process-loopback capture implementation under `src/audio_capture/` is adapted from the audio capture code in [ok-nte](https://github.com/BnanZ0/ok-nte), which is licensed under the GNU General Public License v3.0 (GPL-3.0). The upstream audio capture uses Windows `ActivateAudioInterfaceAsync` with process-loopback activation parameters to read a game's audio stream.

Adaptations for ok-spa:

- Only the capture plumbing is reused (WASAPI process loopback, process-tree resolution and the mono float32 chunk queue).
- The reused code is restructured as a standalone `ProcessLoopbackSource`; ok-nte's sound-combat task, hotkeys and decision actions are not included.
- ok-spa's warning matcher (`src/audio_warning.py`), template builder (`tools/build_audio_warning_templates.py`) and task (`src/tasks/AudioWarningTask.py`) are independent of ok-nte's matching and combat logic.

ok-spa as a whole is distributed under AGPL-3.0-or-later; the adapted capture files retain their GPL-3.0 origin and are distributed consistently with GPL-3.0 section 5 (the combined work is also conveyed under AGPL-3.0-or-later). The template file `yellow_warning_templates.npz` was generated from the project's own game recordings with `tools/build_audio_warning_templates.py`.
