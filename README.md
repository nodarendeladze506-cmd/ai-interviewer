# AI გამსაუბრებელი (MVP)

ქართულენოვანი AI ინტერვიუერი — FastAPI + Google Gemini (უფასო API).
ატარებს გასაუბრებას **ნებისმიერ ვაკანსიაზე**: მომხმარებელი ჩასვამს ვაკანსიის ტექსტს და ირჩევს ტიპს —
**ტექნიკური** ან **გაცნობითი (HR)**, სურვილისამებრ ტვირთავს **CV-ს** (PDF, DOCX, TXT, ფოტო). AI ვაკანსიაზე მორგებულ 5 კითხვას სვამს (ერთ ჯერზე ერთს),
საჭიროებისას — დამაზუსტებელს, ბოლოს კი წერს შეფასებას (ქულა 1–10, კრიტერიუმები, ძლიერი და სუსტი მხარეები).

## სტრუქტურა

```
main.py              # აპის შესასვლელი წერტილი (FastAPI + სტატიკური ფაილები)
app/
  config.py          # API key, მოდელები, ცოდნის ბაზისა და მაგალითის ჩატვირთვა
  prompts.py         # AI-ს ინსტრუქცია (პრომპტი), იქმნება ვაკანსიისა და ტიპის მიხედვით
  gemini.py          # Gemini-სთან კავშირი
  interview.py       # სესიები და დიალოგის ლოგიკა
  schemas.py         # მოთხოვნის/პასუხის მოდელები
  cv.py              # CV-ს წაკითხვა: DOCX/TXT — ლოკალურად, PDF/ფოტო — Gemini-ით
  voice.py           # ხმა: მეტყველება → ტექსტი (STT) და ტექსტი → მეტყველება (TTS)
  routes.py          # API როუტები: /start, /chat, /transcribe, /speak
knowledge_base.txt   # მეთოდოლოგია: როგორ შედგეს კითხვები, შეფასების კრიტერიუმები (ორივე ტიპი)
sample_vacancy.txt   # ვაკანსიის მაგალითი („მაგალითის ჩასმა“ ღილაკისთვის)
static/index.html    # ჩატის ინტერფეისი
```

## გაშვება

**1. ბიბლიოთეკების დაყენება** (საჭიროა Python 3.10+):

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**2. API გასაღები.** უფასო გასაღები აიღეთ აქ: https://aistudio.google.com/apikey
შემდეგ `.env.example` დააკოპირეთ `.env`-ად და ჩასვით გასაღები:

```
GEMINI_API_KEY=თქვენი_გასაღები
```

**3. სერვერის გაშვება:**

```bash
uvicorn main:app --reload
```

გახსენით ბრაუზერში: http://127.0.0.1:8000

## API

| მეთოდი | მისამართი | შემავალი | გამომავალი |
|---|---|---|---|
| `GET`  | `/sample-vacancy` | — | `text` |
| `POST` | `/start` | `vacancy`, `mode` (`technical` / `intro`), `cv` (არასავალდებულო: `name`, `data` base64) | `session_id`, `reply` |
| `POST` | `/chat`  | `session_id`, `message` | `reply`, `is_finished` |
| `POST` | `/transcribe` | `session_id`, `audio` (base64 WAV), `mime_type` | `text` |
| `POST` | `/speak` | `session_id`, `text` | WAV აუდიო |

## ხმოვანი რეჟიმი

კასკადური სქემა: **STT → LLM → TTS**.
1. ბრაუზერი მიკროფონიდან იწერს WAV-ს და აგზავნის `/transcribe`-ზე. Gemini აუდიოს ტექსტად აქცევს.
2. ტექსტი მიდის `/chat`-ზე, როგორც ჩვეულებრივი პასუხი (LLM).
3. AI-ს პასუხი მიდის `/speak`-ზე. Gemini TTS ტექსტს აქცევს ხმად და ბრაუზერი უკრავს.

მიკროფონი მუშაობს მხოლოდ HTTPS-ზე ან `localhost`-ზე. TTS მოდელები და ხმა იცვლება `app/config.py`-ში (`TTS_MODELS`, `TTS_VOICE`).

## 🔒 HR-ის დაცვა (Supabase Auth)

კანდიდატების სია, ძებნა (`/candidates`, `/candidates/search`), ხმის შემოწმება (`/metrics/voice`) და WER ტესტი (`/metrics/wer`)
მხოლოდ HR-ისთვისაა. HR შედის ელფოსტით და პაროლით Supabase Auth-ში; ბრაუზერი იღებს JWT-ს და აგზავნის header-ში
`Authorization: Bearer ...`. სერვერი ტოკენს ამოწმებს Supabase-ის საჯარო გასაღებით (JWKS): ხელმოწერა, ვადა, `aud`, `iss`
და როლი `app_metadata.role = "hr"`. ტოკენის გარეშე `401`, სხვა როლით `403`.

`.env`-ში (და Render-ის Environment-ში):

```
SUPABASE_URL=https://<project>.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
```

HR-ის ანგარიში იქმნება Supabase-ში (Authentication → Users → Add user), როლი კი SQL-ით:

```sql
update auth.users set raw_app_meta_data = raw_app_meta_data || '{"role":"hr"}'::jsonb where email = 'hr@example.com';
```

## 📞 ცოცხალი ზარი (LiveKit)

ღილაკების გარეშე, ტელეფონივით საუბარი: AI თავად ხვდება, როცა დაასრულეთ ლაპარაკი, და შეგიძლიათ შეაწყვეტინოთ.

```
ბრაუზერი (livekit-client) ⇄ LiveKit Cloud ⇄ agent.py
                                              VAD (Silero) → STT (/transcribe) → Gemini LLM → TTS (/speak)
FastAPI: /live/start (ოთახი + ტოკენი), /live/agent/... (ინსტრუქცია, შეფასება, მეტრიკები)
```

**1.** https://cloud.livekit.io → ახალი პროექტი → Settings → API Keys. `.env`-ში ჩაწერეთ:

```
LIVEKIT_URL=wss://თქვენი-პროექტი.livekit.cloud
LIVEKIT_API_KEY=...
LIVEKIT_API_SECRET=...
```

**2.** აგენტს სჭირდება Python 3.12–3.14 (3.15-ისთვის `onnxruntime` ჯერ არ არსებობს). ცალკე გარემო:

```bash
py -3.12 -m venv .venv-agent
.venv-agent\Scripts\activate
pip install -r requirements-agent.txt
```

**3.** ორი ტერმინალი: პირველში `uvicorn main:app --reload`, მეორეში (`.venv-agent`) `python agent.py dev`.
ბრაუზერში გამოჩნდება მწვანე ღილაკი „📞 ცოცხალი ზარი (LiveKit)“.

| API | აღწერა |
|---|---|
| `GET /live/status` | LiveKit დაყენებულია თუ არა |
| `POST /live/start` | სესია + LiveKit ტოკენი (ოთახის სახელი = session_id) |
| `GET /live/agent/session/{id}` | აგენტისთვის: ინსტრუქცია (`X-Agent-Secret`) |
| `POST /live/agent/reply` | აგენტისთვის: AI-ს შემდეგი პასუხი |
| `POST /live/agent/finish` | აგენტისთვის: ჩანაწერი → შეფასება → Chroma |
| `POST /live/agent/metrics` | აგენტისთვის: LiveKit-ის მეტრიკები |

LLM ნაგულისხმევად მიდის `POST /live/agent/reply`-ით (იგივე Gemini გამოძახება, რაც ჩატში).
`.env`-ში `LIVE_LLM=google` ჩართავს LiveKit-ის Google პლაგინს (streaming, ნაკლები TTFT).

`/live/agent/...` მისამართებს იცავს `LIVEKIT_API_SECRET` (`X-Agent-Secret` სათაურში).
ძველი რეჟიმი (🎤 ღილაკით) უცვლელად მუშაობს.

## 🐘 PostgreSQL + pgvector (ვექტორული ბაზა)

დასრულებული გასაუბრებები (CV, საუბარი, შეფასება და Gemini embedding, 768 რიცხვი) ინახება PostgreSQL-ის ცხრილში `interviews`.
HR-ის ძებნა („რომელი კანდიდატი შეესაბამება ვაკანსიას“) მუშაობს pgvector-ით: `ORDER BY embedding <=> ვაკანსიის_ვექტორი` (cosine distance), შემდეგ Gemini ხსნის შედეგს (RAG).

1. შექმენით უფასო ბაზა [Neon](https://neon.tech)-ზე და დააკოპირეთ connection string.
2. ჩაწერეთ `.env`-ში (და Render → Environment-ში): `DATABASE_URL=postgresql://...`
3. გაუშვით საიტი. ცხრილი, `vector` extension და HNSW ინდექსი თავად შეიქმნება (`app/db.py`).

`DATABASE_URL`-ის გარეშე პროგრამა ძველებურად ლოკალურ Chroma-ს (`chroma_db/`) იყენებს. რომელი ბაზაა ჩართული, ჩანს `GET /candidates`-ის პასუხში (`storage`).

## 📊 მეტრიკები

გვერდი: `/static/metrics.html` (ჩატში ზემოთ 📊 ღილაკი).

| მეტრიკა | რას ზომავს |
|---|---|
| ASR Latency | ხმა → ტექსტი (Gemini STT) |
| TTFT / LLM | AI-ს პასუხის დრო (streaming-მდე სრული დრო) |
| TTS Latency | ტექსტი → ხმა (Gemini TTS) |
| E2E — ⏹ → AI-ს ტექსტი | ⏹-ზე დაჭერიდან პასუხის ეკრანზე გამოჩენამდე |
| E2E Latency | ⏹-ზე დაჭერიდან AI-ს ხმის დაწყებამდე |
| WER | ამოცნობის შეცდომა: (შეცვლილი + გამოტოვებული + ზედმეტი) ÷ ნათქვამი სიტყვები |
| LiveKit: EOU | გაჩუმებიდან „კანდიდატმა დაასრულა“ გადაწყვეტილებამდე |
| LiveKit: ASR | ხმა → ტექსტი ზარში |
| LiveKit: TTFT | LLM-ის პირველი სიტყვა (streaming) |
| LiveKit: TTS | პირველი ხმის ნაწილი (TTFB) |
| LiveKit: E2E | კანდიდატის გაჩუმებიდან AI-ს ხმის დაწყებამდე |

თითოეულზე ითვლება P50 / P95 / P99. გაზომვები ინახება `metrics.jsonl`-ში (GitHub-ზე არ იტვირთება;
Render-ის გადატვირთვისას იშლება). თავიდან დასაწყებად წაშალეთ `metrics.jsonl`.

| API | აღწერა |
|---|---|
| `GET /metrics` | ყველა მეტრიკა: P50 / P95 / P99, WER |
| `POST /metrics/e2e` | ბრაუზერიდან E2E დროის ჩაწერა |
| `POST /metrics/wer` | WER ტესტი: ზუსტი ტექსტი + ჩანაწერი |

## შენიშვნები

- სესიები ინახება მეხსიერებაში — სერვერის გადატვირთვისას იშლება.
- უფასო Gemini API-ს აქვს მოთხოვნების ლიმიტი; შეცდომა `429` ნიშნავს, რომ ცოტა ხანი უნდა დაიცადოთ.
- კითხვების შედგენის წესები და კრიტერიუმები იცვლება `knowledge_base.txt`-ში.
