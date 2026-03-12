# LifeBuddy — AI First Aid Assistant

A full-stack AI-powered first aid assistant that answers health and first aid questions through **text chat**, **image analysis**, and **voice calls**. Built with a FastAPI + LangGraph RAG pipeline on the backend and a React Native (Expo) mobile app on the frontend.

## How It Works

1. **Knowledge Ingestion** — Upload first aid PDFs. The backend extracts text, tables, and images, applies semantic chunking with metadata classification (role, priority, context), and stores vector embeddings in PostgreSQL with pgvector.
2. **Query Processing** — User sends a question (text, image, or voice). A 6-node LangGraph pipeline processes it: image-to-text → embed query → retrieve from vector DB → LLM rerank → generate answer → validate & summarize.
3. **Streaming Response** — Answers stream back token-by-token via SSE. Text queries get full markdown responses; voice queries get concise spoken-language answers.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Frontend (React Native / Expo)                         │
│  ┌──────────────┐  ┌──────────────────┐                 │
│  │  Chat Screen  │  │  Voice Call Screen│                │
│  │  (index.tsx)  │  │  (call.tsx)       │                │
│  └──────┬───────┘  └────────┬─────────┘                 │
│         │    SSE stream      │  Audio recording + TTS    │
│         └────────┬───────────┘                           │
│                  ▼                                       │
│         services/api.ts  (XHR + SSE parsing)             │
│         services/voice.ts (expo-av + expo-speech)        │
└──────────────────┬──────────────────────────────────────┘
                   │ POST /api/v1/agent/query
                   ▼
┌──────────────────────────────────────────────────────────┐
│  Backend (FastAPI + LangGraph)                           │
│                                                          │
│  ┌─────────────────────────────────────────────────────┐ │
│  │  RAG Agent Pipeline (LangGraph StateGraph)          │ │
│  │                                                     │ │
│  │  image_to_text → embed → retrieve → rerank →        │ │
│  │  answer → validate → END                            │ │
│  └─────────────────────────────────────────────────────┘ │
│                                                          │
│  PostgreSQL + pgvector  │  Groq (Whisper + Llama)        │
│  HuggingFace Embeddings │  OpenAI-compatible LLM         │
└──────────────────────────────────────────────────────────┘
```

## Agent Pipeline

| Node              | What it does                                                                                       |
| ----------------- | -------------------------------------------------------------------------------------------------- |
| **image_to_text** | Processes attached images using BLIP captioning + Tesseract OCR, appends descriptions to the query |
| **embed**         | Generates a vector embedding of the query using HuggingFace sentence-transformers                  |
| **retrieve**      | Performs similarity search against pgvector to find relevant first aid content                     |
| **rerank**        | LLM-based reranking of retrieved chunks, selects top 5 most relevant contexts                      |
| **answer**        | Generates a markdown answer (or concise voice answer) using the LLM with retrieved context         |
| **validate**      | Validates the answer for first aid safety via Groq, generates a voice-friendly summary for TTS     |

## API Endpoints

| Method   | Endpoint                        | Description                                                                     |
| -------- | ------------------------------- | ------------------------------------------------------------------------------- |
| `POST`   | `/api/v1/agent/query`           | Main query endpoint — accepts text, audio files, and images; returns SSE stream |
| `POST`   | `/api/v1/embeddings/upload`     | Upload a PDF for processing and embedding                                       |
| `DELETE` | `/api/v1/embeddings/`           | Delete all stored embeddings                                                    |
| `POST`   | `/api/v1/retrieval/search`      | Semantic search with optional image support                                     |
| `POST`   | `/api/v1/retrieval/search-text` | Text-only semantic search                                                       |
| `GET`    | `/health`                       | Health check                                                                    |

## Tech Stack

### Backend

- **FastAPI** — async REST API with SSE streaming
- **LangGraph** — stateful agent pipeline with node-based graph execution
- **PostgreSQL + pgvector** — vector storage with HNSW indexing
- **HuggingFace sentence-transformers** — embedding model (`all-MiniLM-L6-v2`)
- **OpenAI-compatible LLM** — answer generation and reranking
- **Groq** — Whisper audio transcription + Llama validation
- **BLIP + Tesseract** — image captioning and OCR
- **PyMuPDF** — PDF text/table/image extraction
- **LangSmith** — tracing and observability

### Frontend

- **React Native** with **Expo 54**
- **expo-av** — audio recording
- **expo-speech** — text-to-speech for voice responses
- **expo-image-picker** — image attachment (up to 2 images)
- **expo-sensors** — light sensor for ear proximity detection
- **expo-router** — file-based navigation
- **react-native-markdown-display** — markdown rendering in chat

## Project Structure

```
LifeBuddy/
├── backend/
│   ├── main.py                          # FastAPI entry point
│   ├── requirements.txt                 # Python dependencies
│   ├── langgraph.json                   # LangGraph deployment config
│   ├── .env                             # Environment variables
│   └── app/
│       ├── router.py                    # Route aggregation
│       ├── core/config.py               # Settings (Pydantic)
│       ├── agent/
│       │   ├── agent.py                 # LangGraph pipeline definition
│       │   ├── schema.py                # AgentState TypedDict
│       │   ├── streaming.py             # SSE streaming logic
│       │   ├── nodes/
│       │   │   ├── image_to_text_node.py
│       │   │   ├── embed_node.py
│       │   │   ├── retrieve_node.py
│       │   │   ├── rerank_node.py
│       │   │   ├── answer_node.py
│       │   │   └── validate_node.py
│       │   └── prompts/                 # LLM prompt templates
│       ├── api/routes/                  # FastAPI route handlers
│       ├── services/                    # Business logic
│       ├── crud/                        # Database operations
│       ├── models/                      # SQLAlchemy models
│       ├── schemas/                     # Pydantic request/response schemas
│       ├── database/                    # DB session management
│       └── utils/                       # Logging, exceptions, semantic utils
│
└── frontend/
    ├── app/
    │   ├── index.tsx                    # Chat screen
    │   ├── call.tsx                     # Voice call screen
    │   └── _layout.tsx                  # Navigation layout
    ├── services/
    │   ├── api.ts                       # Backend API client (SSE)
    │   └── voice.ts                     # Audio recording & TTS
    ├── constants/config.ts              # API URL configuration
    ├── components/                      # Reusable UI components
    ├── hooks/                           # Theme & color scheme hooks
    └── package.json                     # Node dependencies
```

## Setup

### Prerequisites

- Python 3.10+
- PostgreSQL with the [pgvector](https://github.com/pgvector/pgvector) extension
- Node.js 18+
- [Expo CLI](https://docs.expo.dev/get-started/installation/)
- Tesseract OCR installed on your system

### Backend

1. **Install dependencies:**

   ```bash
   cd backend
   pip install -r requirements.txt
   ```

2. **Configure environment variables** — copy `.env.example` or create `.env`:

   ```env
   # Database
   POSTGRES_USER=postgres
   POSTGRES_PASSWORD=your_password
   POSTGRES_HOST=localhost
   POSTGRES_PORT=5432
   POSTGRES_DB=lifebuddy_db

   # Project
   PROJECT_NAME=LifeBuddy - First Aid Assistant
   API_STR=/api/v1
   PROJECT_VERSION=1.0.0
   PROJECT_DESCRIPTION=First Aid Assistant API

   # LLM (OpenAI-compatible)
   OPENAI_API_KEY=your_key
   OPENAI_API_BASE_URL=https://api.openai.com/v1
   OPENAI_MODEL=gpt-4
   OPENAI_TEMPERATURE=0.7
   OPENAI_MAX_TOKENS=1000

   # Groq (for audio transcription & validation)
   GROQ_API_KEY=your_groq_key
   GROQ_MODEL=llama-3.3-70b-versatile

   # Embeddings
   EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
   EMBEDDING_DIMENSION=384
   CHUNK_SIZE=600
   CHUNK_OVERLAP=100

   # Retrieval
   TOP_K_RESULTS=10
   SIMILARITY_THRESHOLD=0.25

   # LangSmith (optional)
   LANGSMITH_TRACING=true
   LANGSMITH_API_KEY=your_langsmith_key
   LANGSMITH_PROJECT=lifebuddy-agent
   LANGSMITH_ENDPOINT=https://api.smith.langchain.com

   STREAMING_ENABLED=true
   ```

3. **Set up the database:**

   ```sql
   CREATE DATABASE lifebuddy_db;
   CREATE EXTENSION vector;
   ```

4. **Run the server:**
   ```bash
   uvicorn main:app --reload
   ```
   The API will be available at `http://localhost:8000`.

### Frontend

1. **Install dependencies:**

   ```bash
   cd frontend
   npm install
   ```

2. **Configure the API URL** in `constants/config.ts`:

   ```ts
   export const API_URL = "http://<your-backend-url>/api/v1";
   ```

3. **Start the app:**
   ```bash
   npx expo start
   ```
   Press `a` for Android or `i` for iOS.

## Usage

1. **Upload knowledge** — Use the `/api/v1/embeddings/upload` endpoint to upload first aid PDF documents.
2. **Chat** — Open the app and type a first aid question. Attach up to 2 images for visual context.
3. **Voice** — Tap the green "Voice" button to enter call mode. Tap the microphone to speak your question and hear the answer read back to you.
