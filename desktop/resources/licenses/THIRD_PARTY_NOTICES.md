# Third-party notices

The installer must include the license text and exact version/hash for every bundled component.

- FFmpeg: distribute according to the selected Windows binary build's GPL/LGPL terms.
- PySide6 / Qt: comply with the selected Qt licensing path.
- PyInstaller and Python runtime: include their respective notices.
- `remove-ai-watermarks` 0.14.1: Apache-2.0. The Google Omni detector and alpha asset are used only for the calibrated profile; the application does not invoke its MP4 metadata writer.
- CUDA/PyTorch are not bundled in this release. A future temporal repair model may only be bundled after a written review of its code/model redistribution terms, required non-commercial attribution, exact source revision, and calibrated Windows benchmark.
