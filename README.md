# AipaSemi — Your Local AI Assistant for Windows

AipaSemi is a locally-hosted, privacy-first AI assistant that runs entirely on your Windows PC. No internet account or subscription required. It uses open-source AI models that run on your machine.

This is the Windows port of [SemiAipa](https://github.com/yourusername/semiaipa) (Linux).

---

## Requirements

- **OS**: Windows 10/11
- **CPU**: 4+ cores recommended (6-core Ryzen 5 ideal)
- **RAM**: 16GB minimum
- **Storage**: ~10GB free (for AI models + voice models)
- **GPU**: Not required — runs on CPU only
- **Internet**: Required for initial setup and web search feature only

---

## Installation

1. Open PowerShell as Administrator
2. Navigate to the AipaSemi folder
3. Run:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

The installer will:
1. Check Python 3.10+ is installed
2. Install Python libraries
3. Install Ollama (local AI model runner)
4. Download the two AI models (~6.7GB total)
5. Create Desktop and Start Menu shortcuts

---

## Starting the App

Double-click the **AipaSemi** shortcut on your Desktop, or run:

```powershell
python main.py
```

Ollama runs as a background service on Windows — no need to start it manually.

---

## AI Models Used

| Model | Size | Purpose |
|-------|------|---------|
| Qwen 2.5 3B | ~2GB | Fast conversation, routing decisions |
| Qwen 2.5 7B | ~4.7GB | Complex reasoning, web search summaries |

Expected response times on 6-core Ryzen 5: ~3–5s (3B), ~8–15s (7B).

---

## Features

- **Chat interface** — messaging app style, text and voice
- **Voice input** — hold the microphone button to speak (press-and-hold)
- **Voice output** — agent speaks responses aloud (mute with the speaker button)
- **Web search** — automatically searches DuckDuckGo when needed
- **Wikipedia lookup** — summarizes Wikipedia articles on request
- **Recipes** — extend the agent with your own Python scripts
- **Offline mode** — basic conversation still works without internet
- **Settings** — voice preference (Semi/male or AiPA/female), startup, chat history

---

## Using Recipes

Recipes are Python scripts that give the agent new abilities (e.g., sending emails, opening files).

1. Open **Settings** (gear icon) → **View Recipes**
2. Click **+ Recipe** to add a new one
3. Give it a name, paste your Python code, add a description, and set an activation phrase
4. Say or type the activation phrase to trigger the recipe

---

## Troubleshooting

**App says "Cannot connect to Ollama":**
→ Check if Ollama is running: open Task Manager and look for "ollama" process. If not running, open a terminal and type: `ollama serve`

**No voice output:**
→ Check that your speakers/headphones are working and set as the default audio output device

**Microphone not working:**
→ Check Windows Settings → Privacy → Microphone, ensure Python has access

**Model too slow:**
→ Close other applications to free up RAM. The models need ~8GB total when both are loaded.

---

## Project Structure

```
aiapSemi/
├── main.py              # Start here
├── install.ps1          # One-time Windows setup script
├── requirements.txt     # Python dependencies
├── gui/                 # All interface windows
├── agent/               # AI logic and tools
├── recipes/             # Recipe management + user scripts
└── data/                # Settings and chat history (stays on your PC)
```
