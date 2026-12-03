<p align="center">
  <img src="https://img.shields.io/badge/VocalFlow%20AI-Neural%20TTS%20%26%20Document%20Synthesis-8B0000?style=for-the-badge&logo=soundcharts&logoColor=white" alt="VocalFlow AI Badge"/>
  <br/>
  <img src="https://img.shields.io/badge/Python-Desktop%20App-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/UI-CustomTkinter-1E1E1E?style=flat-square" alt="CustomTkinter"/>
  <img src="https://img.shields.io/badge/TTS-Edge--TTS%20Neural%20Voices-00C853?style=flat-square" alt="Edge-TTS"/>
  <img src="https://img.shields.io/badge/PDF%20Engine-PyMuPDF-FF6F00?style=flat-square" alt="PyMuPDF"/>
  <img src="https://img.shields.io/badge/Async-Non--Blocking%20UI-8A2BE2?style=flat-square" alt="Async"/>
  <img src="https://img.shields.io/badge/STT-Voice%20Dictation-FF4081?style=flat-square" alt="Speech-to-Text"/>
</p>

<h1 align="center">VocalFlow AI</h1>
<p align="center"><strong>High-Performance Neural Text-to-Speech & Voice Dictation Studio</strong></p>
<p align="center">Desktop • Asynchronous • No Paid API Keys</p>

<p align="center">
  <em>Speak it, and watch it turn into clean, punctuated text — or drop in a PDF, DOCX, PPTX, or TXT file and get studio-quality narrated audio back. Either way, the UI never freezes.</em>
</p>

---

## 📑 Table of Contents
- [Project Overview & Objectives](#-project-overview--objectives)
- [Core Features](#-core-features)
- [Tech Stack & Dependencies](#-tech-stack--dependencies)
- [System Architecture](#-system-architecture)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Author & Contact](#-author--contact)
- [License](#-license)

---

## 🎯 Project Overview & Objectives

VocalFlow AI is a desktop application built to bridge heavy document
consumption and accessible neural speech synthesis — for researchers,
students, and professionals who'd rather listen than read. It parses
large-scale documents (PDF, DOCX, PPTX, TXT) and converts them into
studio-quality audio using Microsoft's Edge-TTS neural voices.

Four objectives drive the design:

1. **Ultra-fast ingestion.** C-bound extraction libraries eliminate the
   multi-page-PDF bottleneck, cutting parsing time from minutes to
   milliseconds.
2. **Asynchronous audio generation.** The UI main loop is decoupled from
   the synthesis pipeline via asynchronous threading and chunk-based text
   processing, so the app never locks up while generating audio.
3. **A modern, responsive interface.** A dark-themed, cyberpunk-inspired
   UI with real-time status indicators, dynamic progress bars, and glowing
   active states.
4. **Unhindered playback control.** Robust OS-level file handling gives
   seamless Play, Pause, Resume, and Stop — without triggering
   "Permission Denied" file-lock errors on Windows.

---

## 🌟 Core Features

- **Multi-format ingestion** — PDF, DOCX, PPTX, and TXT, auto-detected by
  MIME/file type.
- **C-accelerated PDF parsing** via PyMuPDF, traversing the document tree
  and ripping out text arrays instantly rather than page-by-page.
- **Office document support** — DOCX and PPTX parsed through their native
  XML-tree libraries, normalized into the same UI preview buffer as PDFs.
- **Chunked, boundary-aware synthesis** — text is sliced into ~1500-
  character chunks using regex-based sentence-boundary detection, so the
  TTS API is never overloaded with a single oversized request.
- **File-lock-safe audio generation** — each synthesis run writes a
  timestamped temporary `.mp3`, so sequential generations never collide
  with Windows file locks.
- **Full playback state machine** — Playing / Paused / Stopped is tracked
  explicitly, driving live UI feedback (button colors, pulse animation,
  status text) rather than polling.
- **No paid API keys** — Edge-TTS provides international neural voices
  without an API key or subscription.
- **Live speech-to-text with auto-formatting** — raw dictation is
  cleaned in real time: sentence capitalization, standalone "i" → "I",
  and dynamic auto-punctuation on detected clause boundaries.
- **Dedicated Quick Speak bar** — a top-level input strip for testing
  short phrases without touching or clearing the main document workspace.
- **One-click STT → TTS bridge** — send dictated text straight into the
  synthesis engine, no manual copy-paste.
- **Ambient noise calibration** — dynamic energy thresholding (300
  baseline) with an extended 0.8s pre-capture calibration window, to stop
  clipped first words and false triggers from background noise.
- **Animated cyber-dark UI** — custom `AnimatedButton` hover-glow
  transitions and a sine-wave-pulsing recording border (red while
  capturing, mint on completion) for unambiguous visual feedback.

---

## 🛠️ Tech Stack & Dependencies

| Package | Purpose in VocalFlow AI |
| :--- | :--- |
| **CustomTkinter** | Powers the modern, dark, hardware-accelerated UI and custom widgets |
| **Edge-TTS** | International neural voice synthesis, no API key required |
| **PyMuPDF (fitz)** | High-speed, C-based engine for ultra-fast PDF text extraction |
| **python-docx** | Text extraction from Word documents |
| **python-pptx** | Text extraction from PowerPoint documents |
| **Pygame** | Audio mixer — manages memory buffers for pause/resume/unload |
| **SpeechRecognition** | Captures and transcribes live microphone audio for dictation |
| **asyncio & threading** | Concurrent execution of the UI loop and network-bound TTS calls |

---

## 🏗️ System Architecture

The application is organized into three operational layers:

### 1. Ingestion & Parsing Layer — `parsers.py`
Detects the loaded document's MIME/file type. PDFs go through PyMuPDF for
instant text-array extraction; Office documents go through their
respective XML-tree libraries. Extracted text is normalized and fed into
the UI preview buffer.

### 2. Synthesis Pipeline — `tts_engine.py`
On triggering synthesis, text is sliced into ~1500-character chunks via
regex sentence-boundary detection to keep the TTS API from being
overloaded. The engine generates timestamped temporary `.mp3` files so
sequential runs never hit Windows file-locking conflicts.

### 3. Audio Controller & UI State — `app.py`
`pygame.mixer` takes control of the finalized audio file. A dedicated
state machine tracks exact playback status (Playing / Paused / Stopped),
and the UI reacts in real time — button colors, the pulse animation
container, and status text all update from that state.

### 4. Dictation & Widget Layer — `ui_components.py`
An `STTEngine` module handles live microphone capture (with ambient
noise calibration) and runs recognized text through a rule-based
cleanup pass — capitalization, pronoun fixes, auto-punctuation — before
it reaches the screen or gets bridged into `tts_engine.py`. The same
file hosts the custom `AnimatedButton` and sine-wave-driven
`AnimatedPulseFrame` widgets that drive the app's hover-glow and
recording-feedback animations.

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  parsers.py      │ ──▶ │  tts_engine.py    │ ──▶ │  app.py         │
│  (Ingestion)     │     │  (Synthesis)      │     │  (Playback/UI)  │
│  PDF/DOCX/PPTX/  │     │  Chunking +       │     │  pygame.mixer + │
│  TXT → clean text│     │  Edge-TTS → .mp3  │     │  state machine  │
└─────────────────┘     └──────────────────┘     └────────┬────────┘
                                  ▲                        │
                         STT → TTS bridge          ┌───────┴────────┐
                                  └────────────────│ ui_components.py│
                                                    │ STTEngine +     │
                                                    │ animated widgets│
                                                    └─────────────────┘
```

---

## 📁 Project Structure

```bash
VocalFlowAI/
├── parsers.py       # Ingestion & parsing layer — PDF/DOCX/PPTX/TXT → clean text
├── tts_engine.py     # Synthesis pipeline — chunking + Edge-TTS → timestamped .mp3
├── ui_components.py  # STTEngine (dictation + auto-formatting) + AnimatedButton/AnimatedPulseFrame widgets
├── app.py            # Audio controller & UI — CustomTkinter interface, playback state machine
├── requirements.txt  # customtkinter, edge-tts, pymupdf, python-docx, python-pptx, pygame
└── README.md         # This file
```

---

## 🚀 Getting Started

### 1. Prerequisites
- **Python 3.10+** recommended.
- Internet access at runtime — Edge-TTS synthesis is a network call.

### 2. Install dependencies

```bash
pip install customtkinter edge-tts pymupdf python-docx python-pptx pygame speechrecognition pyaudio
```

### 3. Run the app

```bash
python app.py
```

Load a document from the UI, preview the extracted text, then trigger
synthesis — playback controls (Play/Pause/Resume/Stop) become active once
the audio finishes generating.

---

## 👨‍💻 Author & Contact

**Abdur Rahman Khan (ARK)**
*Computer Science Undergraduate @ UET Peshawar*

VocalFlow AI is part of the **ARK Ecosystem** — alongside arkBrowse,
arkEngine, arkDownload, arkType, arkSnap, arkPlay, GitGuard, and
TrustWrap/PasteWrap.

<p align="left">
  <a href="https://github.com/AbdurRahmanKhan000" target="_blank">
    <img src="https://img.shields.io/badge/GitHub-AbdurRahmanKhan000-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub"/>
  </a>
  <a href="https://www.linkedin.com/in/abdur-rahman-khan-a51ba33ab/" target="_blank">
    <img src="https://img.shields.io/badge/LinkedIn-Abdur%20Rahman%20Khan-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white" alt="LinkedIn"/>
  </a>
  <a href="mailto:abdurrehman200khan@gmail.com" target="_blank">
    <img src="https://img.shields.io/badge/Gmail-Contact-D14836?style=for-the-badge&logo=gmail&logoColor=white" alt="Gmail"/>
  </a>
</p>

---

## 📄 License

*Not yet specified.* Add your chosen license here (e.g. MIT, Apache-2.0,
or "Private & Proprietary — all rights reserved") before publishing this
repository publicly.

---

<p align="center">
  <strong>VocalFlow AI</strong> — turn documents into something you can listen to.
</p>
