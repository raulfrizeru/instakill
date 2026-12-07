# API contract

## Search posts

**Endpoint:** `GET /search?q=<non-empty query>&limit=<1..20>`

The endpoint searches the seeded posts using an in-memory encoded index.

### Request

Query parameters:

- `q` — required, non-empty search text. Whitespace-only values are rejected.
- `limit` — optional result count from `1` through `20`; defaults to `10`.

### Successful response

**Status:** `200 OK`

```json
{
  "query": "cosine search",
  "results": [
    {
      "post_id": 3,
      "user_id": 2,
      "content": "just shipped a cosine similarity search, feels great",
      "score": 0.5773502691896258
    }
  ]
}
```

Results contain at most `limit` posts and are ordered by descending
`score`. Equal scores are ordered by ascending `post_id`.

### Validation and error cases

- `422 Unprocessable Entity`: `q` is missing or empty after trimming.
- `422 Unprocessable Entity`: `limit` is less than `1`, greater than `20`, or
  is not an integer.

## Feed

**Endpoint:** `GET /feed?user_id=<int>&limit=<1..50>&strategy=for_you|chronological|learned`

The feed considers posts by authors followed by `user_id`, excluding the user's
own posts and posts already liked by that user. A user who follows nobody gets
an empty list.

### Request

- `user_id` — required integer identifying an existing user.
- `limit` — optional integer from `1` through `50`; defaults to `20`.
- `strategy` — optional `for_you` or `chronological`; defaults to `for_you`.
  `learned` uses the exported Week 5 NumPy MLP scorer.

### Successful response

**Status:** `200 OK`

```json
{
  "user_id": 1,
  "strategy": "for_you",
  "posts": [
    {
      "post_id": 8,
      "user_id": 3,
      "content": "sharing a practical SQLite testing tip today",
      "created_at": "2026-10-26T17:00:00",
      "score": 1.742
    }
  ]
}
```

`for_you` combines normalized freshness, follow affinity, and popularity with
weights `0.7`, `1.3`, and `0.8`, respectively. Results are ordered by
descending score and then ascending `post_id`. `chronological` omits `score` and orders by descending `created_at` and then
ascending `post_id`. `learned` returns the MLP's predicted like probability as
`score`, with the same deterministic `post_id` tie-breaker.

### Validation and error cases

- `404 Not Found`: `user_id` does not identify an existing user.
- `422 Unprocessable Entity`: `user_id` is missing, `limit` is outside `1..50`,
  or `strategy` is unknown.

## Create and edit posts

`POST /posts` creates a post. `PATCH /posts/{post_id}` updates only its content
and re-runs the configured spam filter. Both return the persisted `spam_status`.

### Request

```json
{
  "user_id": 1,
  "content": "hello world"
}
```

Both fields are required. `user_id` must be a positive integer. `content` must
be a non-blank string; surrounding whitespace is ignored by the application
service.

### Successful response

**Status:** `201 Created`

```json
{
  "id": 1,
  "user_id": 1,
  "content": "hello world",
  "created_at": "2026-10-19T20:32:16Z",
  "spam_status": "ok"
}
```

`spam_status` is `ok`, `spam`, or `unchecked`. A flagged post is still saved
and returned. If the configured filter is disabled or fails, the status is
`unchecked`. Seeded posts start as `unchecked`.

The patch body is `{"content": "updated text"}` and its response is the updated
post with HTTP `200 OK`; it re-checks and replaces `spam_status`.

### Validation and error cases

- `422 Unprocessable Entity`: request body is missing, malformed, or has
  invalid field types.
- `422 Unprocessable Entity`: `user_id` is zero or negative.
- `422 Unprocessable Entity`: `content` is blank after trimming whitespace.
- `404 Not Found`: the referenced user does not exist.
- `404 Not Found`: `PATCH` references an unknown post.

## Make it funnier

**Endpoint:** `POST /funnyfy`

### Request

```json
{"text": "My code worked on the first try."}
```

`text` must contain 1–500 non-whitespace characters.

### Successful response

**Status:** `200 OK`

```json
{
  "original": "My code worked on the first try.",
  "rewritten": "My code worked on the first try; I suspect it is gathering evidence.",
  "style": "sarcasm",
  "model": "configured-local-model"
}
```

This is only a suggestion; the endpoint does not save or publish it. The model
must call `propose_rewrite` with a 1–500 character rewrite and style `pun`,
`sarcasm`, or `absurd`.

### Errors

- `422 Unprocessable Entity`: missing, blank, or out-of-range text.
- `503 Service Unavailable`: the configured local LLM is unreachable or times
  out.
- `502 Bad Gateway`: after one retry, the model has not returned a valid tool
  call.

## Compare spam filters

**Endpoint:** `POST /moderation/check`

Request body is `{"text": "<non-empty text>"}`. The response has
`classifier` and `llm` objects, each with a `verdict` (`spam`, `ok`, or `null`)
and `latency_ms`. The LLM result also includes `category` and `reason`. A failed
filter returns a null verdict without suppressing the other result. This
endpoint saves nothing.
