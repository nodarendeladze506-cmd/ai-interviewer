# AI გამსაუბრებელი (MVP)

ქართულენოვანი AI ინტერვიუერი — FastAPI + Google Gemini (უფასო API).
ატარებს გასაუბრებას Junior Python Backend Developer-ის ვაკანსიაზე: სვამს 5 კითხვას (ერთ ჯერზე ერთს),
საჭიროებისას — დამაზუსტებელს, ბოლოს კი წერს შეფასებას (ქულა 1–10, ძლიერი და სუსტი მხარეები).

## სტრუქტურა

```
main.py              # აპის შესასვლელი წერტილი (FastAPI + სტატიკური ფაილები)
app/
  config.py          # API key, მოდელები, ცოდნის ბაზის ჩატვირთვა
  prompts.py         # AI-ს სისტემური ინსტრუქცია (პრომპტი)
  gemini.py          # Gemini-სთან კავშირი
  interview.py       # სესიები და დიალოგის ლოგიკა
  schemas.py         # მოთხოვნის/პასუხის მოდელები
  routes.py          # API როუტები: /start, /chat
knowledge_base.txt   # ვაკანსია, კითხვები, შეფასების კრიტერიუმები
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
| `POST` | `/start` | — | `session_id`, `reply` |
| `POST` | `/chat`  | `session_id`, `message` | `reply`, `is_finished` |

## შენიშვნები

- სესიები ინახება მეხსიერებაში — სერვერის გადატვირთვისას იშლება.
- უფასო Gemini API-ს აქვს მოთხოვნების ლიმიტი; შეცდომა `429` ნიშნავს, რომ ცოტა ხანი უნდა დაიცადოთ.
- სხვა ვაკანსიისთვის საკმარისია `knowledge_base.txt`-ის შეცვლა.
