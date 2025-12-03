# 🤖 RAG Git Knowledge Assistant

A production-grade Retrieval-Augmented Generation (RAG) system that indexes GitHub repository documentation and provides intelligent Q&A with source citations. Built entirely with local models for zero-cost deployment.

## 🎯 Project Overview

This project demonstrates a complete RAG implementation suitable for technical portfolios and interviews, showcasing:

- **System Design**: 6-layer architecture with clear separation of concerns
- **RAG Implementation**: Semantic search + LLM generation with source citations
- **API Development**: RESTful FastAPI backend with authentication and webhooks
- **Real-time Updates**: GitHub webhook integration for automatic re-indexing
- **Observability**: Structured logging, Prometheus metrics, and Grafana dashboards
- **Production Ready**: Docker deployment, error handling, and testing

### Key Features

✅ **Zero Cost** - Fully local deployment with no API fees  
✅ **Low Resource** - Runs on 8GB RAM laptops  
✅ **No Git Cloning** - Uses GitHub API for efficient doc fetching  
✅ **Fast Search** - FAISS vector store for sub-100ms searches  
✅ **Auto Updates** - Webhook-triggered re-indexing on doc changes  
✅ **Source Citations** - All answers include referenced documents  
✅ **Optional Auth** - API keys optional for development  
✅ **Rate Limiting** - Built-in request throttling  
✅ **Repo Management** - Add/delete/refresh repos via UI or API  
✅ **CloudFormation Support** - Handles AWS YAML templates with special tags  

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         User Interfaces                         │
│  ┌─────────────────┐              ┌─────────────────────────┐  │
│  │  Streamlit UI   │              │    Swagger/ReDoc API    │  │
│  └────────┬────────┘              └───────────┬─────────────┘  │
└───────────┼────────────────────────────────────┼────────────────┘
            │                                    │
            └──────────────┬─────────────────────┘
                          │
┌─────────────────────────▼────────────────────────────────────────┐
│                      API Layer (FastAPI)                         │
│  ┌──────────────┐  ┌───────────────┐  ┌─────────────────────┐  │
│  │   /ask       │  │   /search     │  │  /repos/refresh     │  │
│  │   /repos     │  │   /stats      │  │  /webhooks/github   │  │
│  └──────┬───────┘  └───────┬───────┘  └──────────┬──────────┘  │
└─────────┼──────────────────┼─────────────────────┼──────────────┘
          │                  │                     │
┌─────────▼──────────────────▼─────────────────────▼──────────────┐
│                    RAG Pipeline Layer                            │
│  ┌────────────────────┐           ┌──────────────────────┐      │
│  │   QAPipeline       │◄──────────┤    Retriever         │      │
│  │  (GPT4All LLM)     │           │  (Semantic Search)   │      │
│  └────────────────────┘           └──────────┬───────────┘      │
└────────────────────────────────────────────────┼──────────────────┘
                                                │
┌───────────────────────────────────────────────▼──────────────────┐
│                Embeddings & Vector Store Layer                   │
│  ┌─────────────────────┐         ┌─────────────────────┐        │
│  │     Embedder        │         │   VectorStore       │        │
│  │  (all-mpnet-base)   │────────►│    (FAISS)          │        │
│  └─────────────────────┘         └─────────────────────┘        │
└──────────────────────────────────────────────────────────────────┘
                                                │
┌───────────────────────────────────────────────▼──────────────────┐
│                    Ingestion Layer                               │
│  ┌─────────────┐  ┌─────────────┐  ┌──────────────────┐        │
│  │ RepoFetcher │─►│ DocParser   │─►│    Chunker       │        │
│  │ (PyGithub)  │  │ (MD/RST)    │  │  (LangChain)     │        │
│  └─────────────┘  └─────────────┘  └──────────────────┘        │
└──────────────────────────────────────────────────────────────────┘
                                                │
┌───────────────────────────────────────────────▼──────────────────┐
│                    Observability Layer                           │
│  ┌──────────────┐  ┌────────────────┐  ┌─────────────────┐     │
│  │   Logger     │  │   Prometheus   │  │    Grafana      │     │
│  │   (JSON)     │  │   (Metrics)    │  │  (Dashboards)   │     │
│  └──────────────┘  └────────────────┘  └─────────────────┘     │
└──────────────────────────────────────────────────────────────────┘
```

## 🛠️ Technology Stack

| Component | Technology | Reason |
|-----------|-----------|---------|
| **Embeddings** | sentence-transformers/all-mpnet-base-v2 | Best quality-to-size ratio (768 dim, ~420 MB) |
| **LLM** | GPT4All Mistral-7B (Q4) | Local inference, ~4 GB RAM |
| **Vector Store** | FAISS (IndexFlatL2) | Fast exact search, local storage |
| **Backend** | FastAPI | Async support, auto-docs, webhooks |
| **UI** | Streamlit | Rapid prototyping, chat interface |
| **Orchestration** | LangChain | Document chunking |
| **Observability** | Prometheus + Grafana | Production-grade metrics |
| **GitHub** | PyGithub (REST API) | No cloning overhead |
| **Deployment** | Docker Compose | Easy local/cloud deployment |

### Resource Usage

- **Embedding Model**: ~420 MB RAM
- **LLM Model**: ~4 GB RAM
- **FAISS Index**: ~3 MB per 1000 documents
- **Total**: ~5.6 GB RAM (leaves 2.4 GB free on 8GB laptop)

## 📋 Prerequisites

- Python 3.10+
- Docker & Docker Compose (for containerized deployment)
- GitHub Personal Access Token (for repo access)
- 8GB+ RAM recommended

## 🚀 Quick Start

### 1. Clone and Setup

```bash
git clone <your-repo-url>
cd RAG_git_knowledge

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment

Copy `.env.example` to `.env` and fill in:

```bash
# GitHub Configuration
GITHUB_TOKEN=ghp_your_token_here

# API Configuration (Optional - leave empty for development)
# API_KEYS=your-secret-api-key-1,your-secret-api-key-2
API_HOST=0.0.0.0
API_PORT=8000

# Webhook Configuration (optional)
WEBHOOK_SECRET=your-webhook-secret

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json
```

**Get GitHub Token**: Go to GitHub Settings → Developer settings → Personal access tokens → Generate new token (needs `repo` scope for private repos, no scopes needed for public repos)

### 3. Configure Repositories

Edit `config.yaml` to specify repositories to index:

```yaml
repositories:
  - owner/repo1
  - owner/repo2
```

### 4. Run Locally (Development)

```bash
# Start FastAPI backend
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

# In another terminal, start Streamlit UI
streamlit run ui/Home.py
```

Visit:
- API Docs: http://localhost:8000/docs
- Streamlit UI: http://localhost:8501

### 5. Run with Docker (Production)

```bash
# Build and start all services
docker-compose up -d

# With monitoring (Prometheus + Grafana)
docker-compose --profile monitoring up -d

# View logs
docker-compose logs -f api
docker-compose logs -f ui
```

Access:
- API: http://localhost:8000
- UI: http://localhost:8501
- Prometheus: http://localhost:9090 (with monitoring profile)
- Grafana: http://localhost:3000 (with monitoring profile)

## 📖 Usage Guide

### Managing Repositories

**Via Streamlit UI (Recommended):**
1. Go to "📦 Manage Repos" page
2. Add new repository:
   - Enter GitHub URL (e.g., `https://github.com/microsoft/vscode`)
   - Select branch (default: `main`)
   - Click "Add & Index Repository"
3. Manage existing repositories:
   - View stats (files, chunks)
   - Refresh to get latest updates
   - Delete to remove completely

**Via API:**

Add a new repository:
```bash
curl -X POST "http://localhost:8000/api/v1/repos" \
  -H "Content-Type: application/json" \
  -d '{
    "repo_url": "https://github.com/microsoft/vscode",
    "branch": "main",
    "enabled": true
  }'
```

Delete a repository:
```bash
curl -X DELETE "http://localhost:8000/api/v1/repos/microsoft/vscode"
```

### Initial Indexing (Legacy Method)

Refresh/re-index an existing repository via API:

```bash
curl -X POST "http://localhost:8000/api/v1/repos/refresh" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "repo": "microsoft/vscode",
    "force": false
  }'
```

Or use the Streamlit UI:
1. Go to "📚 Repos" page
2. Enter repository name (e.g., `microsoft/vscode`)
3. Click "🔄 Refresh"

### Asking Questions

**Via Streamlit UI:**
1. Open http://localhost:8501
2. Enter your API key in the sidebar
3. Type your question in the chat input
4. View answer with source citations

**Via API:**

```bash
curl -X POST "http://localhost:8000/api/v1/ask" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How do I configure authentication?",
    "top_k": 5,
    "repo_filter": "microsoft/vscode"
  }'
```

Response:
```json
{
  "answer": "To configure authentication in VSCode...",
  "sources": [
    {
      "file": "docs/authentication.md",
      "repo": "microsoft/vscode",
      "url": "https://github.com/microsoft/vscode/blob/main/docs/authentication.md",
      "score": 0.92,
      "content": "# Authentication\n\n..."
    }
  ],
  "latency_ms": 1234.56,
  "model": "mistral-7b-openorca.Q4_0.gguf"
}
```

### Setting Up Webhooks (Automatic Updates)

1. **Expose your server** (if running locally):
   ```bash
   # Using ngrok
   ngrok http 8000
   ```

2. **Configure GitHub Webhook**:
   - Go to repo → Settings → Webhooks → Add webhook
   - Payload URL: `https://your-domain.com/api/v1/webhooks/github`
   - Content type: `application/json`
   - Secret: Your `WEBHOOK_SECRET` from `.env`
   - Events: Select "Just the push event"
   - Active: ✓

3. **Test it**:
   - Make a change to a `.md` file in your repo
   - Push to GitHub
   - Check logs: `docker-compose logs -f api`
   - Repository will automatically re-index

## 🧪 Testing

Run unit tests:

```bash
pytest tests/ -v --cov=src
```

Test coverage report:

```bash
pytest tests/ --cov=src --cov-report=html
open htmlcov/index.html
```

## 📊 Monitoring

### Prometheus Metrics

Available at: http://localhost:8000/metrics

Key metrics:
- `rag_queries_total` - Total questions asked
- `rag_query_latency_seconds` - Query latency histogram
- `rag_embeddings_total` - Total embeddings generated
- `rag_cache_hits_total` / `rag_cache_misses_total` - Cache performance

### Grafana Dashboards

1. Access Grafana: http://localhost:3000
2. Default credentials: `admin` / `admin` (change in `.env`)
3. Add Prometheus data source: `http://prometheus:9090`
4. Import dashboards from `observability/grafana/dashboards/`

## 🐛 Troubleshooting

### Models not downloading

**Issue**: GPT4All model not found

**Solution**:
```bash
# Manually download model
mkdir -p data/models
cd data/models
wget https://gpt4all.io/models/gguf/mistral-7b-openorca.Q4_0.gguf
```

### Out of Memory

**Issue**: Docker container crashes with OOM

**Solution**: Increase Docker memory limit
```yaml
# docker-compose.yml
services:
  api:
    deploy:
      resources:
        limits:
          memory: 6G
```

### Rate Limit Errors

**Issue**: GitHub API rate limit exceeded

**Solution**: Use GitHub token for higher limits (5000 req/hr vs 60 req/hr)

### Webhook signature verification fails

**Issue**: "Invalid signature" error

**Solution**: Ensure `WEBHOOK_SECRET` in `.env` matches GitHub webhook secret exactly

## 📚 API Reference

### Endpoints

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| GET | `/` | API information | No |
| GET | `/api/v1/health` | Health check | No |
| POST | `/api/v1/ask` | Ask a question | Optional |
| POST | `/api/v1/search` | Search documents | Optional |
| GET | `/api/v1/repos` | List repositories | No |
| POST | `/api/v1/repos` | Add new repository | Optional |
| DELETE | `/api/v1/repos/{owner}/{repo}` | Delete repository | Optional |
| POST | `/api/v1/repos/refresh` | Refresh repository | Optional |
| POST | `/api/v1/index` | Index all configured repos | Optional |
| GET | `/api/v1/stats` | System statistics | No |
| POST | `/api/v1/webhooks/github` | GitHub webhook | No (HMAC verified) |
| GET | `/metrics` | Prometheus metrics | No |

Full API documentation: http://localhost:8000/docs

## 🎓 Interview Talking Points

When presenting this project in interviews:

### 1. **System Design**
- "I designed a 6-layer architecture with clear separation between ingestion, embeddings, retrieval, and API layers"
- "Chose local models to eliminate API costs and latency concerns"
- "Implemented caching strategy with 24-hour TTL to reduce GitHub API calls"

### 2. **RAG Implementation**
- "Used all-mpnet-base-v2 for embeddings because it offers the best quality-to-size ratio"
- "Implemented full file re-chunking on updates instead of partial updates for correctness"
- "Added metadata filtering to allow users to search specific repositories"

### 3. **Production Features**
- "Built webhook integration for real-time updates when documentation changes"
- "Made API authentication optional for easier development and demos"
- "Added comprehensive observability with structured logging and Prometheus metrics"
- "Used ThreadPoolExecutor to run blocking ML operations without blocking the async event loop"

### 4. **Optimization Decisions**
- "Avoided git cloning by using GitHub's REST API to fetch only documentation files"
- "Chose FAISS for vector search because it's fast, local, and handles <1M vectors efficiently"
- "Used GPT4All for local LLM inference to keep costs at zero"

### 5. **Trade-offs**
- "Accuracy vs Speed: Chose exact search (FAISS IndexFlatL2) over approximate search for better quality"
- "Model Size vs Quality: Selected Mistral-7B Q4 quantized for good responses within 4GB RAM"
- "Complexity vs Correctness: Implemented full re-chunking despite being slower because partial updates are error-prone"

## 🔮 Future Enhancements

- [x] Add support for CloudFormation YAML templates
- [ ] Add support for more file types (PDF, DOCX, HTML)
- [ ] Implement conversation history for follow-up questions
- [ ] Add document relevance feedback loop
- [ ] Integrate with Slack/Discord bots
- [ ] Support for private GitHub Enterprise
- [ ] Multi-language documentation support
- [ ] Implement A/B testing for different prompts
- [ ] Add vector store backup/restore
- [ ] Implement incremental indexing (partial updates)
- [ ] Add support for multiple LLM backends

## 📄 License

MIT License - see LICENSE file for details

## 🤝 Contributing

This is a portfolio project, but feedback and suggestions are welcome! Open an issue or submit a PR.

## 📧 Contact

For questions or discussions, reach out via:
- GitHub Issues: [your-repo-issues]
- Email: [your-email]
- LinkedIn: [your-linkedin]

---

**Built with ❤️ for technical interviews and portfolio demonstrations**
