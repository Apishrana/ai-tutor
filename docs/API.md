# HTTP API

Start the server using the [setup guide](../README.md#run-locally). Explore the schema at [Swagger UI](http://127.0.0.1:8000/docs). These examples use a POSIX shell with Python and curl from the repository root.

## Upload a chapter

```sh
base=http://127.0.0.1:8000
topic=$(curl -fsS -F 'file=@Sound.pdf' "$base/upload" | python -c 'import json,sys; print(json.load(sys.stdin)["topicId"])')
echo "$topic"
```

`POST /upload` takes a multipart field named `file`. Each successful request creates a new topic and returns its 32-character hexadecimal ID, filename, page and chunk counts, a sound vocabulary flag and an exact sample match flag. The server saves extracted passages, metadata and vectors under `data/<topicId>/`. Keep the ID to reuse the chapter across restarts.

## Ask a question

```sh
curl -sS "$base/chat" -H 'Content-Type: application/json' \
  -d "{\"topicId\":\"$topic\",\"question\":\"What is an echo?\"}" | python -m json.tool
```

`POST /chat` accepts one question of 2 to 500 characters after trimming. Each request is independent.

| Response field | Meaning |
| --- | --- |
| `answer` | Generated explanation, preview passage or refusal |
| `mode` | `groq` or `preview` |
| `grounded` | Whether an answer has supporting sources. This is not a factual accuracy score. |
| `sources` | Cited excerpts with page numbers or a separately labeled diagram caption |
| `image` | One matching diagram with a relative URL, or null |
| `debug.top_score` | Best cosine similarity before exact-word reranking |

A refusal returns HTTP 200 with `grounded=false`, empty sources and no image.

## List diagrams

```sh
curl -sS "$base/images/$topic" | python -m json.tool
```

`GET /images/{topicId}` returns an array of diagram metadata for sound-related topics and an empty array otherwise. Resolve each URL against the server origin. The browser uses `GET /`, `POST /study` and `POST /ask` for HTML.

## HTTP errors

| Code | Meaning |
| --- | --- |
| 400 | Malformed topic ID or invalid PDF |
| 404 | Unknown topic |
| 413 | More than 20 MB, 100 pages or 800 passages |
| 422 | Missing or invalid fields, locked PDF or no extractable text |
| 429 | Groq temporarily rate-limited the request |
| 502 | Groq rejected the key, was unreachable or returned an invalid answer |

The local API has no authentication. Keep it bound to loopback. Anyone with access to the service and a topic ID can query the corresponding text.
