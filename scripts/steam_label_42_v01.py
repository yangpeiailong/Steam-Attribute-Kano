"""Label a review sample with the frozen 42-label prompt and export review-level labels.

Same DeepSeek endpoint, prompt file, and response validation as the Paper A run, so
the resulting rates are comparable with the published full-codebook estimates. The
difference is output shape: one row per review, with all 42 binary labels plus the
metadata needed for review-level models.

Resumable: predictions are cached in predictions.sqlite keyed by review id.
"""

import argparse
import csv
import json
import os
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent
LABELS = [f"A{i:02d}:{p}" for i in range(1, 15) for p in ("POS", "NEG", "NEU")]
LABEL_SET = set(LABELS)
PROMPT = (ROOT / "deepseek_prompt_42.txt").read_text(encoding="utf-8")

ATTRIBUTES = {f"A{i:02d}" for i in range(1, 15)}
POLARITIES = {"POS", "NEG", "NEU"}


def normalize_labels(labels):
    """Coerce the two observed off-schema shapes back to a list of label strings.

    On very short reviews the model occasionally returns
        {"labels": [{"A05:POS": "evidence span"}]}
    or  {"labels": [{"A05": "POS"}]}
    instead of {"labels": ["A05:POS"]}. Both carry a resolvable label, so recover the
    code rather than discarding the row; anything genuinely unrecognisable is left
    untouched and still fails validation.
    """
    if not isinstance(labels, list):
        return labels
    recovered = []
    for item in labels:
        if isinstance(item, str):
            recovered.append(item)
        elif isinstance(item, dict):
            for key, value in item.items():
                if isinstance(key, str) and key in LABEL_SET:
                    recovered.append(key)
                elif (isinstance(key, str) and key in ATTRIBUTES
                        and isinstance(value, str) and value.upper() in POLARITIES):
                    recovered.append(f"{key}:{value.upper()}")
    # 模型偶发把同一标签重复输出（9/100,000 条，2026-12-21）。标签是集合语义，
    # 重复不改变含义，去重以免被判成 schema 失败而整条丢弃。
    return list(dict.fromkeys(recovered))


class DeepSeekRedirect(HTTPRedirectHandler):
    """Allow only HTTPS redirects within the official DeepSeek API origin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if (code not in (307, 308) or target.scheme != "https"
                or target.netloc.lower() not in ("api.deepseek.com", "api.deepseek.com:443")):
            raise HTTPError(req.full_url, code, "Redirect refused", headers, fp)
        return Request(newurl, data=req.data, headers=dict(req.header_items()), method="POST")


def request_labels(body, model, api_key):
    payload = {
        "model": model, "thinking": {"type": "disabled"}, "temperature": 0,
        "max_tokens": 768, "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": PROMPT},
                     {"role": "user", "content": json.dumps({"review": body}, ensure_ascii=False)}],
    }
    opener = build_opener(DeepSeekRedirect())
    errors = []
    format_retry = False
    for attempt in range(3):
        request = Request("https://api.deepseek.com/chat/completions",
                          data=json.dumps(payload).encode(),
                          headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
        delay = 2 ** attempt
        try:
            with opener.open(request, timeout=75) as reply:
                try:
                    response = json.load(reply)
                except (ValueError, UnicodeError):
                    raise ValueError("Invalid API response JSON") from None
            try:
                choice = response["choices"][0]
                finish = choice["finish_reason"]
                content = choice["message"]["content"]
            except (KeyError, TypeError, IndexError):
                raise ValueError("Missing completion fields") from None
            if finish != "stop":
                reason = finish if finish in ("length", "content_filter", "tool_calls",
                                              "insufficient_system_resource") else "other"
                raise ValueError(f"Completion finish_reason={reason}")
            try:
                prediction = json.loads(content)
            except (ValueError, TypeError):
                raise ValueError("Invalid completion JSON") from None
            labels = prediction.get("labels") if isinstance(prediction, dict) else None
            labels = normalize_labels(labels)
            if (not isinstance(prediction, dict) or set(prediction) != {"labels"}
                    or not isinstance(labels, list)
                    or not all(isinstance(label, str) and label in LABEL_SET for label in labels)
                    or len(labels) != len(set(labels))):
                format_retry = True
                payload["messages"][0]["content"] = PROMPT + (
                    "\nOutput exactly one key named labels, with an array of unique strings. "
                    "Use only the attribute and polarity pairs defined above. "
                    'For no applicable labels return {"labels":[]}.'
                )
                raise ValueError("Invalid labels schema")
            return json.dumps(sorted(labels)), "", format_retry
        except HTTPError as error:
            errors.append(f"HTTP {error.code}")
            if error.code not in (429, 500, 502, 503, 504):
                break
            retry_after = error.headers.get("Retry-After", "")
            if retry_after.isascii() and retry_after.isdigit():
                delay = max(delay, min(int(retry_after), 60))
        except URLError as error:
            errors.append(f"Connection error ({type(error.reason).__name__})")
        except OSError as error:
            errors.append(f"Transport error ({type(error).__name__})")
        except HTTPException as error:
            # Dropped keep-alive connections surface as IncompleteRead /
            # RemoteDisconnected, which are neither URLError nor OSError. They used
            # to escape and kill the whole run at ~1,000 reviews (2026-12-21).
            errors.append(f"HTTP protocol error ({type(error).__name__})")
        except ValueError as error:
            errors.append(str(error))
        if attempt < 2:
            time.sleep(delay)
    return None, " | ".join(errors), False


def read_sample(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, required=True,
                        help="sample_unstratified.csv produced by the sampler.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", default="deepseek-flash")
    parser.add_argument("--prompt", type=Path, default=ROOT / "deepseek_prompt_42.txt",
                        help="prompt file; the few-shot Chinese variant lives next to it.")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--limit", type=int, help="Only run the first N pending reviews (pilot mode).")
    parser.add_argument("--run", action="store_true", help="Actually call the API.")
    args = parser.parse_args()

    global PROMPT
    PROMPT = args.prompt.read_text(encoding="utf-8")

    api_key = os.getenv("DEEPSEEK_API_KEY")
    if args.run and not api_key:
        raise SystemExit("Set DEEPSEEK_API_KEY before using --run.")

    rows = read_sample(args.sample)
    args.out.mkdir(parents=True, exist_ok=True)
    cache = args.out / "predictions.sqlite"
    db = sqlite3.connect(cache)
    db.execute("CREATE TABLE IF NOT EXISTS predictions "
               "(review_id TEXT PRIMARY KEY, labels TEXT NOT NULL, format_retry INTEGER NOT NULL)")
    db.commit()

    cached = dict(db.execute("SELECT review_id, labels FROM predictions"))
    pending = [row for row in rows if row["review_id"] not in cached]
    print(f"Sample rows: {len(rows):,} | cached: {len(cached):,} | pending: {len(pending):,}")
    if args.limit:
        pending = pending[:args.limit]
        print(f"Pilot mode: processing {len(pending)} rows")

    if not args.run:
        print("Dry run. Add --run to call the API.")
        return
    if not pending:
        print("Nothing pending.")
    else:
        failures = []
        done = 0
        started = time.time()

        def work(row):
            return row["review_id"], request_labels(row["review_text"], args.model, api_key)

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for review_id, (labels, error, retried) in pool.map(work, pending):
                if labels is None:
                    failures.append({"review_id": review_id, "error": error})
                else:
                    db.execute("INSERT OR REPLACE INTO predictions VALUES (?,?,?)",
                               (review_id, labels, int(retried)))
                    cached[review_id] = labels
                done += 1
                if done % 200 == 0:
                    db.commit()
                    rate = done / max(time.time() - started, 1e-9)
                    print(f"{done:,}/{len(pending):,} | {rate:.1f} reviews/s | "
                          f"failures={len(failures)}", flush=True)
        db.commit()
        if failures:
            (args.out / "failures.json").write_text(
                json.dumps(failures, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"Failures: {len(failures)} (see failures.json; rerun to retry them)")

    # Export review-level labels.
    fieldnames = (["sample_id", "review_id", "app_id", "game", "period", "voted_up",
                   "text_length", "playtime_forever", "author_num_reviews",
                   "votes_up", "comments", "n_labels"] + LABELS)
    exported = 0
    with (args.out / "review_labels_42.csv").open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            labels = cached.get(row["review_id"])
            if labels is None:
                continue
            present = set(json.loads(labels))
            record = {key: row.get(key, "") for key in fieldnames if key in row}
            record["comments"] = row.get("comment_count", "")
            record["n_labels"] = len(present)
            for label in LABELS:
                record[label] = int(label in present)
            writer.writerow(record)
            exported += 1

    summary = {
        "model": args.model, "sample_rows": len(rows), "cached": len(cached),
        "exported": exported, "missing": len(rows) - exported,
        "prompt_chars": len(PROMPT),
    }
    (args.out / "run_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if exported != len(rows):
        print("WARNING: some rows still lack predictions. Rerun to resume.")
        raise SystemExit(2)


if __name__ == "__main__":
    main()