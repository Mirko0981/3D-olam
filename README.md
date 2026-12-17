# BSB — Qishki Geometriya Akademiyasi

## Render Web Service
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`

## Ma'lumotlar va reyting
- MongoDB ishlatilmaydi.
- O‘quvchi faqat ism va familiyasini kiritadi; login/parol so‘ralmaydi.
- O‘quvchi profili, turnirlar soni va turnir ballari SQLite bazasida saqlanadi.
- Umumiy reyting turnirda qatnashgan barcha ro‘yxatdan o‘tgan o‘quvchilarni ballari bo‘yicha saralaydi.
- Reytingdagi ball har bir duelda to‘g‘ri javoblar uchun 10 balldan va g‘olibga qo‘shimcha 10 balldan yig‘iladi.

SQLite bazasi Render'ning lokal diskida turadi. Deploylar orasida ham ma'lumotlar saqlanishi uchun Render Persistent Disk kerak bo‘lishi mumkin:
- Mount Path: `/var/data`
- Environment Variable: `DB_PATH=/var/data/bsb.sqlite3`

Persistent Disk ulanmasa, Render qayta deploy qilganda SQLite ma'lumotlari yo‘qolishi mumkin. Mongo URI yoki boshqa Mongo ENV kerak emas.

## Musiqa
O‘yinlarda yuqoridagi `Musiqa` tugmasi orqali original, sokin sintezator kuyini yoqish/o‘chirish mumkin. Telefon brauzeri audio boshlanishi uchun foydalanuvchi tugmani bosishini talab qiladi.

## Boshqa
- 3D laboratoriya va geometrik shakllar
- Formulalar, o‘yinlar, profil va medallar
- Random turnir va umumiy reyting
- Three.js CDN orqali yuklanadi, internet kerak.
