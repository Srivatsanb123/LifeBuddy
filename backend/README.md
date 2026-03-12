# LifeBuddy - First Aid Assistant

A FastAPI-based service for processing first-aid content with advanced semantic understanding, creating intelligent vector embeddings for accurate retrieval.

## 🌟 Key Features

- **PDF Upload & Processing**: Upload PDF files and automatically extract content
- **Multi-Content Support**: Extracts and processes text, tables, and images from PDFs
- **🆕 Semantic Chunking**: Intelligent text splitting based on document structure (headings, bullets, sections)
- **🆕 Metadata Enrichment**: Automatic classification by role, priority, and context
- **🆕 Intelligent Image Filtering**: Only embeds meaningful images with captions or OCR text
- **🆕 Table Normalization**: Converts tables to natural language for better search
- **Vector Embeddings**: Creates embeddings using sentence-transformers for semantic search
- **🆕 Priority-Based Ranking**: Life-threatening content appears first in search results
- **Advanced Search Filters**: Filter by priority, role, and context tags
- **PostgreSQL + pgvector**: Stores embeddings with HNSW indexing for fast similarity search

## 🚀 Recent Enhancements (January 2026)

✅ **Semantic Chunking**: Text is now split by meaning, not character count  
✅ **Metadata Classification**: Every chunk has role (action/safety_rule/education), priority (life_threatening/high/general), and context tags  
✅ **Image Filtering**: ~30-50% fewer images embedded by skipping non-informative ones  
✅ **Table Normalization**: Tables converted to "column: value" sentences  
✅ **Smart Search**: Filter results by priority, role, and context before ranking

📚 **Documentation**: See [ENHANCEMENTS.md](./ENHANCEMENTS.md) for full details

## Architecture

```
LifeBuddy/
├── app/
│   ├── api/
│   │   └── routes/
│   │       ├── agent_routes.py
│   │       ├── embedding_routes.py
│   │       └── retrieval_routes.py
│   ├── agent/
│   │   ├── agent.py
│   │   ├── schema.py
│   │   ├── streaming.py
│   │   └── nodes/
│   │       ├── answer_node.py
│   │       ├── embed_node.py
│   │       ├── image_to_text_node.py
│   │       ├── rerank_node.py
│   │       ├── retrieve_node.py
│   │       └── validate_node.py
│   ├── core/
│   │   └── config.py
│   ├── crud/
│   │   ├── embedding_crud.py
│   │   └── retrieval_crud.py
│   ├── database/
│   │   └── session_sql.py
│   ├── models/
│   │   ├── base.py
│   │   └── embedding_models.py
│   ├── schemas/
│   │   ├── embedding_schemas.py
│   │   └── retrieval_schemas.py
│   ├── services/
│   │   ├── embedding_service.py
│   │   └── retrieval_service.py
│   └── utils/
│       ├── exception_utils.py
│       ├── logger_utils.py
│       └── semantic_utils.py
├── main.py
├── requirements.txt
├── langgraph.json
└── README.md
```

## Setup

### Prerequisites

- Python 3.10+
- PostgreSQL with pgvector extension

### Installation

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Configure environment variables in `.env`:

```env
# Database
POSTGRES_USER=your_postgres_user
POSTGRES_PASSWORD=your_postgres_password
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=lifebuddy_db

# Project Info
PROJECT_NAME=LifeBuddy
API_STR=/api/v1
PROJECT_VERSION=0.1.0
PROJECT_DESCRIPTION="First Aid Assistant API"

# OpenAI
OPENAI_API_KEY=your_openai_key
OPENAI_API_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-3.5-turbo
OPENAI_TEMPERATURE=0.2
OPENAI_MAX_TOKENS=2048

# Groq
GROQ_API_KEY=your_groq_key
GROQ_MODEL=groq-model-name

# Embeddings
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DIMENSION=384
CHUNK_SIZE=600
CHUNK_OVERLAP=100
ENABLE_SEMANTIC_CHUNKING=true
SECTION_MARKERS=["Section","Chapter","Part"]

# Image Filtering
MIN_IMAGE_WIDTH=100
MIN_IMAGE_HEIGHT=100
MIN_OCR_TEXT_LENGTH=10
REQUIRE_IMAGE_CONTENT=true
MAX_IMAGE_SIZE_MB=5
IMAGE_SCORE_BOOST=1.2

# Table Normalization
ENABLE_TABLE_NORMALIZATION=true

# Search & Retrieval
TOP_K_RESULTS=10
SIMILARITY_THRESHOLD=0.25

# PDF & Audio
MAX_PDF_SIZE_MB=20
MAX_AUDIO_SIZE_MB=10

# LangSmith (optional)
LANGSMITH_TRACING=false
LANGSMITH_API_KEY=your_langsmith_key
LANGSMITH_PROJECT=lifebuddy
LANGSMITH_ENDPOINT=https://api.smith.langchain.com

# Streaming
STREAMING_ENABLED=true
```

3. Enable pgvector extension in PostgreSQL:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

4. Run the application:

```bash
uvicorn main:app --reload
```

## API Endpoints

> **Note:** The following endpoints are available for agent, embedding, and retrieval operations. Adjust the base path as needed (e.g., `/api/v1/agent/`, `/api/v1/embedding/`, `/api/v1/retrieval/`).

### Example Endpoints

- **POST /api/v1/embedding/upload**: Upload and process content for embedding
- **POST /api/v1/retrieval/search**: Search for relevant content using semantic search
- **GET /api/v1/embedding/documents**: List embedded documents
- **GET /api/v1/embedding/documents/{document_id}**: Get document details
- **DELETE /api/v1/embedding/documents/{document_id}**: Delete a document

Refer to the actual route files in `app/api/routes/` for the latest endpoints and request/response formats.

## Database Schema

### PostgreSQL Tables

- **embedding_models**: Stores vector embeddings (384-dimensional) with metadata, content type, and links to source document/page
- **retrieval_models**: Stores retrieval metadata and search results

> See `app/models/embedding_models.py` and related files for details.

## Content Processing

1. **Text Extraction**: Extracts text from content sources
2. **Table Extraction**: Identifies and extracts table data
3. **Image Detection**: Extracts image metadata (dimensions, format)
4. **Chunking**: Splits content into semantic chunks
5. **Embedding**: Generates embeddings using sentence-transformers/all-MiniLM-L6-v2
6. **Storage**: Stores embeddings with metadata in PostgreSQL

## Configuration

All configuration is managed via environment variables in the `.env` file. See above for the full list and defaults. Adjust these to match your deployment and API keys.

## Development

- Clean service layer separation
- Pydantic schemas for validation
- Async/await throughout
- Proper error handling and logging

---

For more details, see the code in the `app/` directory and the route, model, and service files.
