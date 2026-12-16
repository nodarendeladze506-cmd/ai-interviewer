# 🗺️ AI გამსაუბრებელი: განვითარების რუკა

**ახლა რა არის:** FastAPI + Gemini, ნებისმიერი ვაკანსია + CV, ტექნიკური/გაცნობითი გასაუბრება,
ხმოვანი რეჟიმი (STT → LLM → TTS), Chroma ვექტორული ბაზა, Render-ზე გაშვებული.

**სად მივდივართ:** მონაცემები აღარ იკარგება (PostgreSQL), ხარისხი და სიჩქარე ციფრებით იზომება
(მეტრიკები), AI ცოცხლად საუბრობს (streaming + LiveKit).

```
ეტაპი 0 → 1 მეტრიკები → 2 დაცვა → 3 Streaming → 4 LiveKit → 5 PostgreSQL+pgvector → 6 დასრულება
           ~1-2 დღე      ~2 სთ     ~1 დღე        ~3-4 დღე     ~2 დღე                  ~1 დღე
```

---

## ✅ ეტაპი 0: მომზადება (30 წთ)
- [ ] 🔑 Gemini API key შეცვალე: AI Studio-ში ძველი წაშალე, ახალი ჩასვი `.env`-ში და Render-ზე
- [ ] პარალელურად ნელ-ნელა გაიარე PostgreSQL PDF (ეტაპ 5-ისთვის დაგჭირდება)

---

## 📏 ეტაპი 1: მეტრიკები („სანამ“ ციფრები) ✅ კოდი მზადაა
**მიზანი:** ზუსტად ვიცოდეთ, რამდენად კარგად და სწრაფად მუშაობს. ეს ციფრები LiveKit-ის შემდეგ შესადარებლად გამოგვადგება.

| მეტრიკა | როგორ ვზომავთ | სად |
|---|---|---|
| **ASR Latency** | `/transcribe`-ის დრო | `voice.py` |
| **TTFT** | LLM-ის პირველ პასუხამდე დრო (ეტაპ 3-მდე, streaming-მდე = სრული დრო) | `gemini.py` |
| **TTS Latency** | `/speak`-ის დრო | `voice.py` |
| **E2E Latency** | ⏹-ზე დაჭერიდან AI-ს ხმის დაწყებამდე (`performance.now()`) | `index.html` → `POST /metrics/e2e` |
| **WER** | 10 ქართული წინადადება მეტრიკების გვერდზე: 🎤 წაკითხვა → შედარება | `static/metrics.html` → `POST /metrics/wer` |
| **P50 / P95 / P99** | `statistics.quantiles` (ეტაპ 5-ში `percentile_cont`) | 🆕 `app/metrics.py`, `GET /metrics` |

**PostgreSQL-მდე** გაზომვები ინახება მეხსიერებაში და ფაილში `metrics.jsonl` (თითო ხაზზე ერთი გაზომვა).
P50/P95/P99 Python-ში ითვლება (`statistics.quantiles`). ⚠️ Render-ის გადატვირთვისას ფაილი იშლება,
ამიტომ გაზომვის შემდეგ ციფრები მაშინვე ჩაწერე README-ში. ეტაპ 5-ში ეს გადავა PostgreSQL-ის ცხრილში:

```sql
-- ეტაპი 5 (PostgreSQL):
CREATE TABLE metrics (
  id BIGSERIAL PRIMARY KEY,
  created_at TIMESTAMPTZ DEFAULT now(),
  stage TEXT,      -- asr / llm / tts / e2e
  ms    INTEGER,
  model TEXT
);
-- P50/P95/P99:
SELECT stage,
  percentile_cont(0.50) WITHIN GROUP (ORDER BY ms) AS p50,
  percentile_cont(0.95) WITHIN GROUP (ORDER BY ms) AS p95,
  percentile_cont(0.99) WITHIN GROUP (ORDER BY ms) AS p99
FROM metrics GROUP BY stage;
```

- [ ] ჩაატარე 3-5 ხმოვანი გასაუბრება + WER ტესტი (10 წინადადება)
- [ ] ციფრები ჩაწერე ქვემოთ „შედეგების ცხრილში“

**დასრულებულია, როცა:** README-ში წერია ცხრილი „Baseline (კასკადი, streaming-ის გარეშე)“, რეალური ციფრებით ✅

---

## 🔒 ეტაპი 2: ადმინის დაცვა (~2 სთ, PostgreSQL არ სჭირდება) ✅ კოდი მზადაა
**მიზანი:** სხვისი CV-ები და შეფასებები მხოლოდ HR-მა ნახოს.
- [ ] `ADMIN_PASSWORD` → `.env` და Render
- [ ] `/candidates` და `/candidates/search` მხოლოდ პაროლით (FastAPI `Depends`)
- [ ] `index.html`-ში ძებნის ღილაკზე დაჭერისას პაროლის ველი

**დასრულებულია, როცა:** პაროლის გარეშე `/candidates` აბრუნებს **401**-ს ✅

---

## ⚡ ეტაპი 3: Streaming (TTFT-ის შემცირება)
**მიზანი:** AI პასუხს დასრულებამდე იწყებს.
- [ ] `generateContent` → `streamGenerateContent?alt=sse` (`gemini.py`)
- [ ] `/chat` → ნაწილ-ნაწილ პასუხი (SSE, `StreamingResponse`)
- [ ] TTS **წინადადება-წინადადება**: პირველი წინადადება ხმოვანდება, სანამ დანარჩენი იწერება
- [ ] `index.html`: ტექსტი თანდათან გამოჩნდეს

**დასრულებულია, როცა:** მეტრიკებში TTFT და E2E შემცირებულია. ციფრები README-ში ✅

---

## 🎙️ ეტაპი 4: LiveKit (ცოცხალი საუბარი) ✅ კოდი მზადაა
**მიზანი:** ღილაკების გარეშე, ტელეფონივით საუბარი. AI თავად ხვდება, როცა დაასრულე, და შეწყვეტინებაც შეიძლება.

| რა | სად |
|---|---|
| LiveKit Cloud ანგარიში (უფასო ლიმიტი), `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | `.env` |
| `livekit-api` (ტოკენი) | `requirements.txt` |
| `livekit-agents` + Google/Silero პლაგინები (Python 3.12–3.14) | 🆕 `requirements-agent.txt` |
| ტოკენი + აგენტის საიდუმლო გასაღების შემოწმება | 🆕 `app/live.py` |
| აგენტი: Silero VAD + turn detection + STT → Gemini (streaming) → TTS | 🆕 `agent.py` |
| აგენტში იგივე `build_instruction()` + ზარის წესები | `app/prompts.py` (უცვლელი), `app/live.py` |
| `/live/start`, `/live/agent/session`, `/live/agent/finish`, `/live/agent/metrics` | `app/routes.py` |
| `livekit-client` JS: „📞 ცოცხალი ზარი“ ღილაკი | `static/index.html` |
| დასრულებისას შეფასება + ჩაწერა ვექტორულ ბაზაში (Chroma) | `app/interview.py` → `app/vector_store.py` |
| LiveKit მეტრიკები: EOU, ASR, TTFT, TTS, E2E | `app/metrics.py` |
| აგენტის ჰოსტინგი (მუდმივი worker) | ჯერ ლოკალურად; მერე Render worker / LiveKit Cloud Agents |

**დასრულებულია, როცა:** გასაუბრება მთლიანად ხმით, ღილაკების გარეშე ტარდება. მეტრიკებში არის ცხრილი „კასკადი vs LiveKit“ ✅

---|---|
| LiveKit Cloud ანგარიში (უფასო ლიმიტი), `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | `.env` |
| `livekit-agents` + Google/Silero პლაგინები | `requirements.txt` |
| აგენტი: VAD + turn detection + STT → Gemini → TTS | 🆕 `agent.py` |
| აგენტში იგივე `build_instruction()` (ვაკანსია + CV + ტიპი) | `app/prompts.py` (უცვლელი) |
| `POST /token`: ოთახში შესვლის ნებართვა | `app/routes.py` |
| `livekit-client` JS, მიკროფონის ღილაკების ნაცვლად | `static/index.html` |
| დასრულებისას შეფასება + ჩაწერა ვექტორულ ბაზაში (ჯერ Chroma) | `agent.py` → `app/vector_store.py` |
| აგენტის ჰოსტინგი (მუდმივი worker) | Render worker / LiveKit Cloud Agents |

**დასრულებულია, როცა:** გასაუბრება მთლიანად ხმით, ღილაკების გარეშე ტარდება. მეტრიკებში არის ცხრილი „კასკადი vs LiveKit“ ✅

---

## 🐘 ეტაპი 5: PostgreSQL + pgvector (Chroma-ს ნაცვლად) ✅ კოდი მზადაა
**წინაპირობა:** გავლილი PostgreSQL PDF (განსაკუთრებით თავები 9–11) და Supabase/Neon ანგარიში.

**მიზანი:** Render-ის გადატვირთვისას მონაცემები აღარ იშლება. ჩვეულებრივი მონაცემებიც და ვექტორებიც ერთ ბაზაშია.

| რა | სად |
|---|---|
| `DATABASE_URL` → `.env` და Render Environment | `.env`, Render |
| `psycopg[binary]`, `pgvector` → `requirements.txt` (`chromadb` ამოიღე) | `requirements.txt` |
| ბაზასთან კავშირი | 🆕 `app/db.py` |
| ცხრილი `interviews` (ქვემოთ) | `app/db.py` |
| ძებნა `ORDER BY embedding <=> %s LIMIT k` | `app/vector_store.py` |

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE interviews (
  id          UUID PRIMARY KEY,
  created_at  TIMESTAMPTZ DEFAULT now(),
  position    TEXT,
  mode        TEXT,              -- technical / intro
  vacancy     TEXT,
  cv_text     TEXT,
  transcript  JSONB,             -- მთელი საუბარი
  evaluation  TEXT,
  score       NUMERIC(3,1),
  embedding   VECTOR(768)        -- Gemini embedding
);
CREATE INDEX ON interviews USING hnsw (embedding vector_cosine_ops);
```

- [ ] `metrics.jsonl` → ცხრილი `metrics` (SQL ეტაპ 1-შია)

**დასრულებულია, როცა:** Render-ზე ხელახალი deploy-ის შემდეგ ძველი კანდიდატები ისევ მოიძებნება ✅

---

## 🏁 ეტაპი 6: დასრულება და პრეზენტაცია
- [ ] ტესტები (`pytest`): `/start`, `/chat`, CV-ის წაკითხვა, ძებნა
- [ ] README: არქიტექტურის სქემა + მეტრიკების ცხრილი (სანამ / შემდეგ)
- [ ] CV-ში: Python, FastAPI, PostgreSQL + pgvector, RAG, LiveKit, მეტრიკები (WER, P95)
- [ ] Irina-ს დემო: ცოცხალი საუბარი + ციფრები

---

### 📊 შედეგების ცხრილი (შეავსე თითოეული ეტაპის შემდეგ)

| მეტრიკა | Baseline (ეტ. 1) | Streaming (ეტ. 3) | LiveKit (ეტ. 4) |
|---|---|---|---|
| WER | | | |
| ASR Latency P50 / P95 | | | |
| TTFT P50 / P95 | | | |
| TTS Latency P50 / P95 | | | |
| **E2E Latency P50 / P95 / P99** | | | |
