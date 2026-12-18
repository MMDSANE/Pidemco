# مدیریت دستورکار تولید

هر دستورکار به یک کارگاه تعلق دارد و می‌تواند چند والد داشته باشد. رابطهٔ والدها از نوع چندبه‌چند جهت‌دار است. هر رکورد Approval مرحله، کاربر و زمان تأیید را نگه می‌دارد. PostgreSQL برای هر دستورکار، تکرار مرحله یا تأییدکننده را ممنوع می‌کند.

## اجرای محلی

با Docker Compose و Make از ریشهٔ پروژه اجرا کنید. اگر فایل .env دارید، مقادیرش را با نمونه تطبیق دهید.

```sh
cp -n .env.example .env
make up
make seed
make admin
make test
# توقف با حفظ داده‌ها
make down
```

دستور up مایگریشن‌ها را هم اجرا می‌کند. seed برای محیط توسعه است و کاربرهای موجود را تغییر نمی‌دهد. رمز هر سه حساب آزمایشی `Demo-local-123!` است. برای مدیریت کاربران، گروه‌ها و کارگاه‌ها از حساب ساخته‌شده با make admin در [پنل مدیریت](http://127.0.0.1:8000/admin/) استفاده کنید. دستورکار و تاریخچه در پنل فقط خواندنی‌اند.

| حساب | گروه | دسترسی API |
|---|---|---|
| demo_admin | Administrator | مشاهده، ساخت، ویرایش و تأیید هر مرحله |
| demo_production | Production | مشاهده و تأیید تولید |
| demo_quality | Quality Control | مشاهده و تأیید کیفیت |

مدیر کل هم دسترسی مدیر را دارد. هیچ‌کس نمی‌تواند هر دو مرحلهٔ یک سفارش را تأیید کند.

## API

پیشوند همهٔ مسیرها `http://127.0.0.1:8000/api/` است. به‌جز ورود و تمدید، هدر `Authorization: Bearer <access>` لازم است.

| روش | مسیر | کاربرد |
|---|---|---|
| POST | token/ | دریافت access و refresh با username و password |
| POST | token/refresh/ | دریافت access با refresh |
| GET | work-orders/ | فهرست ۲۰تایی با page، search، status و workshop |
| POST | work-orders/ | ساخت با شناسهٔ کارگاه و آرایهٔ شناسهٔ والدها |
| GET | work-orders/{id}/ | جزئیات همراه approvals |
| PUT / PATCH | work-orders/{id}/ | ویرایش کامل یا جزئی، با parents برابر [] برای حذف وابستگی‌ها |
| POST | work-orders/{id}/production/ | تأیید تولید |
| POST | work-orders/{id}/quality/ | تأیید کیفیت |
| GET | work-orders/{id}/history/ | سوابق به ترتیب ثبت |

مثال با Bash و jq، با فرض اینکه شناسهٔ چاپ‌شده توسط seed برابر ۱ است

```bash
api=http://127.0.0.1:8000/api
login() {
  curl -sS "$api/token/" -d "username=demo_$1" -d 'password=Demo-local-123!' | jq -r .access
}
id=$(curl -sS "$api/work-orders/" -H "Authorization: Bearer $(login admin)" \
  -H 'Content-Type: application/json' -d '{"title":"Cut","workshop":1,"parents":[]}' | jq -r .id)
curl -X POST "$api/work-orders/$id/production/" -H "Authorization: Bearer $(login production)"
curl -X POST "$api/work-orders/$id/quality/" -H "Authorization: Bearer $(login quality)"
curl "$api/work-orders/$id/history/" -H "Authorization: Bearer $(login admin)"
```

## گردش کار و Postman

در Postman هر دو فایل JSON پوشهٔ postman را Import کنید. محیط Local را انتخاب و workshop_id را مطابق خروجی make seed تنظیم کنید. در Collection Runner کل WorkOrder را یک دور با ترتیب پیش‌فرض اجرا کنید. برای اجرای دستی، شمارهٔ ابتدای درخواست را در پوشه‌ها دنبال کنید. توکن‌ها و شناسه‌ها خودکار ذخیره می‌شوند. هر اجرا چند سفارش تازه می‌سازد.

سفارش مستقل در READY_FOR_PRODUCTION_APPROVAL شروع می‌شود. فرزند در WAITING_FOR_PREDECESSOR می‌ماند تا آخرین والد COMPLETED شود. تولید، وضعیت را به PRODUCTION_APPROVED می‌برد و ویرایش را می‌بندد. تأیید کیفیت توسط کاربر دیگر سفارش را COMPLETED می‌کند.

درخواست‌های خطای عمدی هم تست دارند. حلقه، تغییر مستقیم وضعیت، تأیید زودهنگام یا تکراری و ویرایش پس از تولید پاسخ ۴۰۰ می‌گیرند. توکن نامعتبر یا غایب ۴۰۱ و نقش نامجاز ۴۰۳ می‌گیرد.

کد دسترسی و مسیرها در views.py، تبدیل و اعتبارسنجی ورودی در serializers.py و تغییر وضعیت و کنترل وابستگی‌ها در services.py اپ orders قرار دارد.
