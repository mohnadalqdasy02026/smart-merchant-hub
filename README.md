# نُقطة (NUQTA) — منصة الدفع الموحّد للمحلات
Backend + Admin + Public API

لوحة إدارة لصاحب المحل + API عام تستهلكه صفحة العميل المنشورة على Netlify.

## التشغيل محلياً
```bash
pip install -r requirements.txt
python app.py
```
- لوحة الإدارة: `http://localhost:5000/admin`
- كلمة المرور الافتراضية: `Musabi@2026` (تُغيّر عبر `ADMIN_PASSWORD`)
- API عام: `http://localhost:5000/api/public/merchants/al-musabi`

## النشر على Render
يُرفع المستودع كـ Web Service (Python) مع:
- Build: `pip install -r requirements.txt`
- Start: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2`
- Health Check: `/health`
- Env: `ADMIN_PASSWORD`، `NETLIFY_CUSTOMER_URL=https://courageous-salamander-a4f02e.netlify.app`

## نقاط النهاية
| المسار | الاستخدام |
|---|---|
| `GET /api/public/merchants/<slug>` | بيانات المحل والمحافظ المفعّلة للعميل (CORS `*`) |
| `GET /api/public/merchants/default` | أول محل |
| `GET /api/public/merchants` | قائمة المحلات |
| `GET /api/public/merchants/<slug>/qr` | تحميل QR لصفحة العميل |
| `/admin` | لوحة صاحب المحل (تسجيل + CRUD للمحافظ) |
| `/health` | فحص الحالة |

> ملاحظة: خطة Render المجانية تستخدم قرصاً مؤقتاً؛ قاعدة SQLite تُعاد تهيئتها ببيانات بقالة المصعبي عند إعادة تشغيل الخدمة. للدائم، اربط قاعدة Postgres/خطة مدفوعة أو فعّل Disk Persistency.
