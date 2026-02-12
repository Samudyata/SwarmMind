# SwarmMind

> Autonomous Robot Negotiation Through AI Dialogue
> Track 3: Robotic Interaction and Task Execution

## What Makes This Different

**Traditional robotics:** Central AI assigns tasks to robots.
**SwarmMind:** Robots negotiate with each other using LLM-powered dialogue. No central controller - emergent coordination through conversation.

Watch robots figure out how to achieve a goal together, adapting when things go wrong.

## Demo

```
GOAL: "Move all items to shipping zone"

🟠 Picker: "I can reach the red and blue items. Who handles green?"
🔵 Packer: "I'm closer to green. I'll get it. Meet at packing station?"
🟢 Transport: "Standing by at shipping zone for packed items."
🟠 Picker: "Agreed. Starting with red cube now."

[Robots execute their self-negotiated plan...]

🔵 Packer: "Problem - green item dropped. Retry or reassign?"
🟠 Picker: "I'm free. I'll grab green, you continue packing red."

[Robots adapt in real-time through dialogue]
```

## Why This Matters

| Market Trend | Value |
|--------------|-------|
| Multi-agent AI Systems | $5.4B → $230B by 2034 |
| Swarm Robotics | 24.8% CAGR |
| Warehouse Automation | $14.7B → $117B by 2034 |

This demo shows **the future**: robots that coordinate autonomously, not through pre-programmed routines.

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | FastAPI on Vultr |
| AI Agents | Google Gemini 2.0 Flash |
| Simulation | MuJoCo Physics Engine |
| Visualization | Three.js Multi-Robot 3D |
| Communication | WebSocket Real-time |

## Quick Start

### Prerequisites
- Python 3.11+
- Docker (for deployment)
- Gemini API Key

### Local Development

```bash
cd fundYourStartup/backend

# Create virtual environment
python3.11 -m venv .envs/robotics-py311
source .envs/robotics-py311/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set Gemini API key
export GEMINI_API_KEY=your_key_here

# Start backend
uvicorn app.main:app --reload --port 8000
```

In another terminal:
```bash
cd fundYourStartup/frontend
python -m http.server 3000
```

Open http://localhost:3000

### Docker Deployment

```bash
export GEMINI_API_KEY=your_key_here
docker-compose up --build
```

Access at http://localhost

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Frontend                                │
│  ┌──────────────┐  ┌────────────────────────────────────┐   │
│  │  Goal Input  │  │     Robot Chat Log (Live)          │   │
│  └──────────────┘  └────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │         3D Visualization (3 Robots)                   │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                              │ WebSocket
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    Vultr Backend                             │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              Robot Agents (Gemini-powered)            │   │
│  │  Picker • Packer • Transport                          │   │
│  └──────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              Negotiation Engine                       │   │
│  │  Turn-based dialogue → Consensus → Execution          │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Service info |
| `/health` | GET | Health check |
| `/swarm/start` | POST | Start negotiation with goal |
| `/swarm/state` | GET | Current swarm state |
| `/swarm/reset` | POST | Reset to initial state |
| `/swarm/robots` | GET | List all robots |
| `/ws/swarm` | WebSocket | Real-time negotiation stream |

## The Three Robots

| Robot | Role | Capabilities |
|-------|------|--------------|
| 🟠 **Picker** | Pick items from shelves | pick, move, handoff |
| 🔵 **Packer** | Pack items for shipping | pick, pack, receive |
| 🟢 **Transport** | Deliver to shipping zone | carry, move, deliver |

## Demo Script

1. "This is SwarmMind - robots that negotiate with each other"
2. Enter goal: "Organize items by color"
3. Point to chat: "Watch them figure it out themselves"
4. Point to 3D: "And execute what they agreed on"
5. Watch adaptation: "Now they're adapting in real-time"
6. Show metrics: "Zero central control - emergent coordination"

## Project Structure

```
fundYourStartup/
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI + WebSocket
│   │   ├── agents.py         # Robot agent definitions
│   │   ├── negotiation.py    # LLM-powered negotiation
│   │   └── simulation/       # MuJoCo physics
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── index.html            # Split-panel UI
│   ├── app.js                # 3D + Chat + Fleet status
│   ├── styles.css
│   └── nginx.conf
├── docker-compose.yml
└── README.md
```

## Hackathon Requirements

- [x] **Vultr Backend**: FastAPI as central system of record
- [x] **Simulation-First**: MuJoCo physics with 3 robots
- [x] **AI Integration**: Gemini 2.0 Flash for robot dialogue
- [x] **Multi-Robot**: 3 specialized robots negotiating
- [x] **Real-time**: WebSocket streaming of negotiation
- [x] **Novel Concept**: LLM-powered robot-to-robot communication

## License

MIT

---

Built for **Launch & Fund Your Own Startup** Hackathon - Track 3
