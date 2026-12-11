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

## შენიშვნები

- სესიები ინახება მეხსიერებაში — სერვერის გადატვირთვისას იშლება.
- უფასო Gemini API-ს აქვს მოთხოვნების ლიმიტი; შეცდომა `429` ნიშნავს, რომ ცოტა ხანი უნდა დაიცადოთ.
- კითხვების შედგენის წესები და კრიტერიუმები იცვლება `knowledge_base.txt`-ში.
