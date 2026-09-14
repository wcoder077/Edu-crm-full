# Edu CRM — backend

O'quv markazi boshqaruv tizimi. Django 5.2 LTS + DRF + PostgreSQL, JWT auth.
Frontend alohida loyiha (React + Vite), bu repo faqat API beradi.

## Struktura

```
edu-crm/
├── manage.py
├── pytest.ini
├── .env.example
├── requirements/{base,dev,prod}.txt
├── config/
│   ├── settings/{base,dev,prod,test}.py
│   ├── urls.py · api_urls.py · wsgi.py · asgi.py
├── apps/
│   ├── common/       # TimeStampedModel, permissions, mixins, dashboard
│   ├── users/        # custom User (telefon bilan login), JWT, parol tiklash
│   ├── courses/      # kurs katalogi
│   ├── groups/       # guruh + jadval + yozilish
│   ├── attendance/   # dars + davomat
│   ├── payments/     # hisob + to'lov
│   └── applications/ # saytdan kelgan arizalar
└── tests/            # 83 ta test
```

## Ishga tushirish

Python 3.12+ (3.14 ham bo'ladi — Django 5.2.8+ uni qo'llab-quvvatlaydi).

```bash
cd ~/OneDrive/Desktop/edu-crm
py -m venv ~/venvs/edu-crm
source ~/venvs/edu-crm/Scripts/activate      # Git Bash
pip install -r requirements/dev.txt

cp .env.example .env                          # keyin .env ni to'ldiring
python manage.py migrate
python manage.py seed                         # demo ma'lumot
python manage.py runserver
```

`SECRET_KEY` uchun: `python -c "import secrets; print(secrets.token_urlsafe(50))"`

PostgreSQL:
```sql
CREATE DATABASE edu_crm;
CREATE USER edu_crm WITH PASSWORD 'password';
GRANT ALL PRIVILEGES ON DATABASE edu_crm TO edu_crm;
```

| Manzil | Nima |
|---|---|
| `/api/v1/docs/` | Swagger UI — endpointlarni shu yerdan sinab ko'ring |
| `/api/v1/schema/` | OpenAPI YAML (frontend uchun tip generatsiyasi) |
| `/admin/` | Admin panel |
| `/api/v1/health/` | Liveness probe |

## API

Barcha yo'llar `/api/v1/` bilan boshlanadi.

### Auth

| Metod | Yo'l | Kirish | Izoh |
|---|---|---|---|
| POST | `auth/login/` | ochiq | `phone` + `password` → `access`, `refresh`, `user` |
| POST | `auth/refresh/` | ochiq | refresh rotatsiya + blacklist |
| POST | `auth/logout/` | kirgan | refresh tokenni blacklist qiladi |
| GET PATCH | `auth/me/` | kirgan | o'z profili (`role` o'zgarmaydi) |
| POST | `auth/change-password/` | kirgan | eski parol talab qilinadi |
| POST | `auth/password-reset/` | ochiq | SMS kod, doim `202` |
| POST | `auth/password-reset/confirm/` | ochiq | kod + yangi parol |

### Resurslar

| Yo'l | Admin | O'qituvchi | O'quvchi |
|---|---|---|---|
| `users/` | to'liq | — | — |
| `courses/` | to'liq | o'qish | o'qish |
| `groups/` | to'liq | o'z guruhlari (o'qish) | o'zi o'qiydiganlari (o'qish) |
| `enrollments/` | to'liq | o'z guruhlariniki (o'qish) | o'ziniki (o'qish) |
| `lessons/` | to'liq | o'z guruhlari (to'liq) | o'qish |
| `lessons/{id}/attendance/` | to'liq | o'z darslari | faqat o'z qatorini o'qish |
| `attendance/` | to'liq | o'z guruhlari (to'liq) | faqat o'ziniki (o'qish) |
| `invoices/` | to'liq | — | o'ziniki (o'qish) |
| `invoices/debtors/` | to'liq | — | o'ziniki |
| `payments/` | to'liq (o'chirish yo'q) | — | o'ziniki (o'qish) |
| `applications/` | to'liq | — | — |
| `applications/` (POST) | anonim ham | — | — |
| `dashboard/` | admin ko'rinishi | o'qituvchi ko'rinishi | o'quvchi ko'rinishi |

"—" = bo'sh queryset yoki `403`. Begona obyektga so'rov `404` qaytaradi, `403` emas.

Filtrlash: `?search=`, `?ordering=`, va har bir resursda `filterset_fields`
(masalan `groups/?course=1&status=active`). Sahifalash: `?page=2&page_size=50`,
maksimal 100.

## Buyruqlar

```bash
python manage.py seed [--flush]                      # demo ma'lumot (faqat DEBUG=True)
python manage.py generate_lessons --to 2026-12-31    # jadvaldan darslar yasaydi
python manage.py generate_invoices [--period 2026-10]# oylik hisoblar
python manage.py runbot                              # Telegram bot (long polling)
```

Ikkalasi ham **idempotent** — qayta ishga tushirsangiz dublikat yaratmaydi.
`generate_invoices` ni har oyning 1-sanasida Task Scheduler orqali ishga tushiring.

## Telegram bot

Parolni tiklash kodi va barcha eslatmalar Telegram orqali boradi — SMS
provayder, yuridik shaxs va xarajat kerak emas.

1. [@BotFather](https://t.me/BotFather) dan token oling
2. `.env` ga yozing:
   ```
   TELEGRAM_BOT_TOKEN=123456:AA...
   NOTIFICATION_BACKEND=apps.users.notifications.TelegramBackend
   ```
3. `python manage.py runbot` — alohida terminalda, `runserver` bilan yonma-yon

**Bog'lanish oqimi.** Foydalanuvchi botga `/start` yozadi → bot tugma orqali
telefon raqamini so'raydi → Telegram raqamni **o'zi tasdiqlaydi** → backend uni
bazadagi hisobga bog'laydi. Raqam qo'lda yozilmaydi, shuning uchun birovning
raqamini da'vo qilib bo'lmaydi.

**Xavfsizlik.** Bot `contact.user_id == from_user.id` ni tekshiradi — Telegram
boshqa odamning kontakt kartasini yuborishga ruxsat beradi, bu tekshiruvsiz
begona akkauntni egallash mumkin bo'lardi. Noma'lum raqamga javob ma'lum
raqamnikiga bir xil.

Kanal almashtiriladigan: SMS provayder paydo bo'lsa, `BaseNotificationBackend`
dan bitta klass yozib `NOTIFICATION_BACKEND` ni o'zgartirasiz — chaqiruv
joylari o'zgarmaydi.

## Testlar

```bash
pytest                 # 83 ta test, ~1 soniya
pytest --cov=apps      # qamrov bilan
```

`config/settings/test.py` MD5 hasher ishlatadi — faqat testlar uchun,
server hech qachon bu modulni yuklamaydi.

## Loyihaning asosiy qoidalari

1. **Narx muzlatiladi.** `Course.default_monthly_fee` → `StudyGroup.monthly_fee`
   → `Enrollment.monthly_fee` → `Invoice.amount`. Har bosqichda nusxalanadi.
   Katalog narxini ko'tarish eski qarzlarni o'zgartirmaydi.
2. **Qarz — yozib qo'yilgan fakt.** `Invoice` jadvali bor, "o'tgan oylar ×
   to'lov" degan hisob yo'q.
3. **Queryset — birinchi himoya.** Rolga ko'ra filtrlash `get_queryset()` da;
   permission klasslari ikkinchi qatlam.
4. **Pul yozuvlari o'chirilmaydi.** `PROTECT` + `DELETE` yo'q.
5. **Ochiq ro'yxatdan o'tish yo'q.** Tashqaridan yagona yo'l — `Application`.
6. **Xabar kanali almashtiriladigan.** `NOTIFICATION_BACKEND` — bitta sozlama,
   chaqiruv joylari hech qachon o'zgarmaydi.

## Holat

- [x] 1-bosqich — loyiha strukturasi va settings
- [x] 2-bosqich — models.py
- [x] 3-bosqich — auth (custom user, JWT, permissions)
- [x] 4-bosqich — serializers va views
- [x] 5-bosqich — URL'lar, endpoint ro'yxati, OpenAPI
- [x] 6-bosqich — admin panel va seed
- [ ] Frontend — React + Vite (Stitch dizayni tayyor)
