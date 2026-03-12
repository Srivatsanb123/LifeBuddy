# LifeBuddy Agent

LangGraph-based agent for processing queries with retrieval-augmented generation (RAG).

## Architecture

The agent implements the following flow:

```
Input → Image→Text → Embed → Retrieve → Rerank (LLM) → Answer (LLM) → Validate → Output
```

### Nodes

1. **Image to Text** (`image_to_text_node.py`)
   - Processes images (if provided) using BLIP for captioning and Tesseract for OCR
   - Combines image descriptions with the query text
   - Skips if no images are provided

2. **Embed** (`embed_node.py`)
   - Creates embeddings from the processed query
   - Uses HuggingFace sentence transformers
   - Async execution with thread pool

3. **Retrieve** (`retrieve_node.py`)
   - Retrieves similar chunks from the database using vector similarity
   - Uses pgvector for efficient similarity search
   - Returns top-k results based on similarity threshold

4. **Rerank** (`rerank_node.py`)
   - Uses LLM to rerank retrieved chunks by relevance
   - Assigns relevance scores and provides reasoning
   - Selects top contexts for answer generation

5. **Answer** (`answer_node.py`)
   - Generates comprehensive answer using LLM
   - Based strictly on retrieved context
   - Follows guidelines for accuracy and clarity

6. **Validate** (`validate_node.py`)
   - Validates and refines the generated answer
   - Checks for accuracy, completeness, and clarity
   - Returns final polished answer

## Features

- **Fully Async**: All nodes support async/await for non-blocking execution
- **In-Memory Checkpointer**: Uses LangGraph's MemorySaver for session management
- **Streaming Support**: Can stream intermediate results and final response
- **LangSmith Integration**: Optional tracing for debugging and monitoring
- **Error Handling**: Graceful degradation with comprehensive error logging

## Usage

### Streaming Query Processing

The agent supports **streaming-only** execution for real-time progress updates:

```python
from app.agent import LifeBuddyAgent

agent = LifeBuddyAgent()

# Stream query processing
async for event in agent.stream_query(
    query="What should I do for a minor burn?",
):
    if event["event"] == "node_complete":
        print(f"✓ Completed: {event['node']}")
    elif event["event"] == "complete":
        print(f"Answer: {event['answer']}")
```

### Streaming with Images

```python
from app.agent.schema import ImageData

# Process query with images (streaming)
with open("burn_image.jpg", "rb") as f:
    image_data = ImageData(
        image_bytes=f.read(),
        filename="burn_image.jpg",
        mime_type="image/jpeg"
    )

async for event in agent.stream_query(
    query="What type of burn is this?",
    images=[image_data]
):
    if event["event"] == "complete":
        print(f"Answer: {event['answer']}")
```

### Event Types

Streaming events include:

- `node_complete`: Fired after each node finishes
- `complete`: Final response with answer
- `error`: Error information if processing fails

## Configuration

Required environment variables in `.env`:

```env
# LLM Settings
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_API_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini

# Optional LangSmith
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_PROJECT=lifebuddy
```

## LangGraph Studio

The agent can be visualized and tested using LangGraph Studio:

```bash
# Install langgraph-cli
pip install langgraph-cli

# Run LangGraph Studio
langgraph dev
```

The `langgraph.json` configuration defines the graph export.

## Development

### Adding New Nodes

1. Create a new node file in `app/agent/nodes/`
2. Implement the node class with a `process` method
3. Add the node to the graph in `agent.py`
4. Update the workflow edges as needed

### Adding Prompts

1. Create a markdown file in `app/agent/prompts/`
2. Add a loader function in `prompts/__init__.py`
3. Use the prompt in the corresponding node

## Testing

```python
# Run a simple test
import asyncio
from app.agent import agent

async def test():
    result = await agent.process_query("Test query")
    print(result)

asyncio.run(test())
```
