# نشر MINORA على Railway

1. أنشئ حساب Railway ثم مشروعًا جديدًا من GitHub أو برفع هذا المشروع.
2. أنشئ خدمة Web من هذا الكود؛ سيستخدم `Dockerfile` و`railway.json` تلقائيًا.
3. أضف Volume للخدمة واجعله على المسار `/data` حتى لا تضيع قاعدة البيانات.
4. من Variables أضف:
   - `BOT_TOKEN` = توكن @MinoraCoinBot من BotFather (لا ترسله في أي محادثة)
   - `ADMIN_IDS` = رقمك الرقمي في تلجرام
   - `BOT_USERNAME=MinoraCoinBot`
   - `DB_PATH=/data/minora.db`
   - `DEMO_MODE=0`
   - `WEBAPP_URL` = رابط Railway العام HTTPS بعد توليده
5. من Settings > Networking اختر Generate Domain للحصول على رابط HTTPS.
6. أنشئ خدمة ثانية من نفس الكود للبوت المرافق، بأمر بدء `python3 bot.py` ونفس المتغيرات (بدون Volume).
7. في BotFather: `/newapp` ثم اختر @MinoraCoinBot وضع رابط `WEBAPP_URL`، أو `/setmenubutton`.
8. افتح البوت واضغط /start ثم افتح التطبيق وتأكد من ظهور لوحة المشرف في «حسابي».
