# Small-Business FAQ Chatbot (RAG + Claude)

A ready-to-deploy customer-support chatbot for small businesses (shops, clinics,
bakeries, tuition centres). It answers customer questions **only from the
business's own knowledge base**, so it does not make up prices or policies, and it
captures customer leads automatically.

**Zero dependencies:** it runs on plain Python 3.10+ with no `pip install` needed.

## Features
- **Retrieval-Augmented Generation (RAG):** a TF-IDF search engine finds the right
  section of the knowledge base, and Claude writes a short, friendly answer from it
- **No-hallucination prompt:** if the answer isn't in the knowledge base, the bot
  says so and sends the customer to the shop
- **Offline mode:** works without an API key (returns the matching section), so a
  client can try a demo for free
- **Graceful fallback:** if the API is down, the bot still answers from the knowledge base
- **Lead capture automation:** customer name, email and request are saved to `leads.csv`,
  ready for Google Sheets, a CRM, Zapier or n8n
- **Embeddable chat widget:** one HTML file, mobile friendly, with quick-question chips
- **Input validation and size limits** on every endpoint
- **Tests:** retrieval accuracy, offline answers, HTTP endpoints and lead saving

## Quick start
```bash
git clone https://github.com/<your-username>/smallbiz-faq-bot.git
cd smallbiz-faq-bot
python app.py                       # offline mode
# open http://localhost:8000
```

Enable Claude answers:
```bash
export ANTHROPIC_API_KEY=your_key_here      # Windows: set ANTHROPIC_API_KEY=...
python app.py
```

## Use it for a new client
1. Replace `data/faq.md` with the client's information (one `## Heading` per topic)
2. Set `BUSINESS_NAME="Client Name"`
3. Change the colours and text in `static/index.html`
4. Deploy (Render, Railway, a VPS, or any host that runs Python)

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | – | Turns on Claude answers |
| `CLAUDE_MODEL` | `claude-haiku-4-5` | Model to use |
| `KB_PATH` | `data/faq.md` | Knowledge base file |
| `BUSINESS_NAME` | `Sunrise Bakery` | Name used in the prompt |
| `PORT` | `8000` | Server port |

## API
| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/health` | – | `{status, sections}` |
| POST | `/chat` | `{"message": "Do you deliver?"}` | `{answer, mode, sources}` |
| POST | `/lead` | `{"name", "email", "message"}` | `{ok: true}` |

## Project structure
```
app.py          HTTP server, endpoints, lead capture
rag.py          Knowledge-base loader + TF-IDF retriever
llm.py          Claude API call, grounding prompt, fallbacks
data/faq.md     Sample knowledge base (fictional bakery)
static/         Chat widget
tests/          pytest tests
```

## Run tests
```bash
python -m pytest -q
```

## How it works
```
Customer question → tokenize → TF-IDF cosine search over KB sections
      → top 2 sections → Claude (answer ONLY from context) → reply + source
```

---
Built by Sampathkumar Ramasamy · sampathkumarramasamy71@gmail.com
