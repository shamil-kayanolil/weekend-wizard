# Weekend Wizard 🧙‍♂️✨

Weekend Wizard is a friendly CLI agent powered by **MCP (Model Context Protocol)**, free open APIs, and a local **Ollama LLM**. It acts as your personal event planner for the weekend—it can suggest chill itineraries, check out exact weather information, find book recommendations, crack a joke, give you a picture of a dog for good vibes, and even ask a trivia question!

This agent implements a **ReAct loop (Reason and Act)** and one-shot reflection. It autonomously decides when to interact with external tools and processes the data through local LLM processing before replying to the user.

## ✨ Features and Tools

The tools server uses completely free, key-less APIs connected via MCP:
- **`get_weather(lat, lng)`**: Current conditions for given coordinates (via Open-Meteo).
- **`city_to_coords(city)`**: *(Stretch Goal!)* Convert any city name to precise latitude and longitude (via Open-Meteo Geocoding).
- **`book_recs(topic)`**: Simple book suggestions for a given topic (via Open Library).
- **`random_joke()`**: Returns a safe, single-line joke (via JokeAPI).
- **`random_dog()`**: A random dog image URL (via Dog CEO).
- **`trivia()`**: A random multiple-choice trivia question (via Open Trivia DB).

## 🛠️ Prerequisites

- **Python 3.10+**
- **Ollama** installed on your system.

## 🚀 Setup & Installation

*Note: It is highly encouraged to use a Python virtual environment to avoid polluting global packages.*

1. **Create and activate a virtual environment:**
   ```bash
   # Create Virtual Env
   python -m venv .venv
   
   # Activate Virtual Env (Windows)
   .venv\Scripts\activate
   
   # Activate Virtual Env (Mac/Linux)
   source .venv/bin/activate
   ```

2. **Install Required Packages:**
   ```bash
   pip install "mcp>=1.2" requests ollama
   ```

3. **Install Ollama and Pull the Model:**
   Download and install [Ollama](https://ollama.com/), then run the following to retrieve the LLM used by the wizard:
   ```bash
   ollama pull mistral:7b
   ```

## 🎮 How to Run

1. Make sure your virtual environment is activated and Ollama is actively running.
2. Run the agent script. It automatically spins up the `server_fun.py` MCP tools server via process stdio.
   ```bash
   python agent_fun.py
   ```
3. Type in prompts and have fun! 

### Example Prompts:
- *"Plan a cozy Saturday in NYC. Include the current weather, 2 book ideas about mystery, one joke, and a dog pic."*
- *"What’s the temperature now in London? Keep it brief."*
- *"Give me one trivia question."*

## 🧠 Architecture
- **`server_fun.py`**: The MCP Tools Server using `FastMCP`. Exposes no-key APIs, error handling, and robust timeouts.
- **`agent_fun.py`**: The Agent Client. Handles ReAct loop, calls the LLM, attempts JSON repair/reflection, and executes tool actions against the server.
