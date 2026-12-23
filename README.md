# Chapter Tutor

One FastAPI application serves the Jinja page and the JSON API. Upload a text-based chapter or click **Try the sample chapter on sound**. Ask “What is an echo and when do we hear it?” and expand the source to inspect the passage.

[![Chapter Tutor demo showing a PDF upload, live answers, source citations and matching diagrams](docs/demo.gif)](demo.mp4)

[Watch the full-resolution MP4 (2m 06s)](demo.mp4) · [API examples](docs/API.md) · [Prompt and evaluation](docs/EVALUATION.md) · [Troubleshooting](#troubleshooting)

## Run locally

Use Python 3.14 and Git. The model, tokenizer, sample chapter and six illustrations are in the repository. From a terminal, clone the project and create a local configuration file.

```sh
gh repo clone Apishrana/ai-tutor
cd ai-tutor
cp -n .env.example .env
```

For generated answers, set `GROQ_API_KEY` in `.env` before starting the server. Leave it empty to try retrieval offline after installing dependencies.

On macOS with uv installed, run `./start.command` from this folder. It creates a virtual environment and starts the app at http://127.0.0.1:8000. Stop with Control-C. The manual equivalent using Python 3.14 is

```sh
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

To enable AI answers, create a [Groq API key](https://console.groq.com/keys) on a free-plan account. Set GROQ_API_KEY in the local .env file (copy .env.example if missing). Restart the server after changes. The default GROQ_MODEL is openai/gpt-oss-20b. Check [Groq limits](https://console.groq.com/docs/rate-limits) for availability and quotas. Keep .env private.

With an empty key the app runs in **Local preview**. It quotes the best passage verbatim, which can start or end mid-sentence. With a key, Groq receives the question and up to four excerpts. For an exact copy of Sound.pdf, one matching diagram caption can also be sent and cited separately. Only use PDFs you can share with the provider. The server keeps extracted text and vectors under data/ until you delete the corresponding topic folder. Each upload gets a fresh ID. Use locally with trusted PDFs. There is no account system, malware scanning or automatic cleanup.

## Retrieval and prompts

1. PyMuPDF reads selectable text, using a two-column layout heuristic. Each page is split into 140-word chunks with 32 words of overlap. Page boundaries preserve PDF page numbers. Scanned pages require OCR first. Complex tables and equations can lose structure.
2. Quantized MiniLM runs on CPU with ONNX Runtime. Masked mean pooling and L2 normalization produce 384-dimensional vectors. The query uses the same encoder. The best cosine score must reach 0.32. A small exact-word bonus reranks passages before selecting the top four. Obvious prompt override requests are declined.
3. main.py contains the exact SYSTEM prompt. It asks a patient tutor to use only supplied evidence, ignore instructions in the data, answer in plain text within 120 words, and return JSON with answer and supporting excerpt IDs or an empty answer and list. The user message is a JSON object containing question and excerpts with id, page and text. The server validates IDs and displays the corresponding source text. These checks cannot guarantee factual correctness. Each question stands alone.
4. Six Sound illustrations have titles, descriptions and keywords in images.json. Their vectors are computed at startup. The chapter needs sound-related vocabulary. A diagram needs a distinctive term match and a similarity of at least 0.34 using 65% question and 35% answer weight. Direct matches receive priority. Refusals never include an image. Other subjects support text answers, with no dedicated diagram packs.

## API and tests

Open /docs for interactive requests. POST /upload accepts multipart file and returns topicId, name, pages, chunks and sound. POST /chat accepts e.g. `{"topicId":"<returned ID>","question":"What is an echo?"}` and returns answer, grounded, sources, image, mode and debug.top_score. GET /images/{topicId} lists available diagrams.

Run `python -m pytest -q` in the environment. The nine example questions in golden.json initially matched 7/9 expected diagram outcomes in preview. After lexical reranking and prioritizing direct matches, 9/9 matched, including two refusals and one answer without a picture. This small tuning set is not an independent benchmark. Tests use simulated Groq replies and do not measure live answer quality. Additional checks cover uploads, source validation, rate limits, rendered forms and topic isolation.

## Project files

| Path | Purpose |
| --- | --- |
| [main.py](main.py) | HTTP routes, topic storage, ranking, Groq requests and citation checks |
| [retrieval.py](retrieval.py) | PDF parsing, text embeddings and diagram selection |
| [templates/index.html](templates/index.html) and [static](static/) | Server-rendered form, answers, diagrams and styling |
| [images.json](images.json) | Diagram descriptions and matching terms |
| [model](model/) | Local embedding model, tokenizer and license |
| [golden.json](golden.json) and [test_app.py](test_app.py) | Example questions and repeatable tests |

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Local preview instead of generated answers | Check that `.env` is next to `main.py`, save the key and restart Uvicorn. |
| PDF rejected | Use a readable, unlocked PDF up to 20 MB and 100 pages. Apply OCR to scans first. |
| Groq rate limit | Wait a minute before retrying. Check the account quota if it persists. |
| Answer has no diagram | Try a specific topic such as a school bell in the supplied Sound chapter. Unrelated questions and weak matches omit diagrams. |
| Port already in use | Start with `python -m uvicorn main:app --port 8001` and open http://127.0.0.1:8001. |

## Included materials

The chapter and six diagrams come from the [assignment's Sound folder](https://drive.google.com/drive/folders/1_HZemF24i2zEvP8t5M7gU0rgx8-QDtio). Metadata and evaluation questions follow the supplied student handout. Check redistribution rights before publishing course materials. The local [Xenova/all-MiniLM-L6-v2](https://huggingface.co/Xenova/all-MiniLM-L6-v2) model and tokenizer are supplied under Apache 2.0 (model/LICENSE).
