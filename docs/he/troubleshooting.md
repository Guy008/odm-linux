<div dir="rtl">

# פתרון תקלות

[לתוכן העניינים](index.md) · [English](../en/troubleshooting.md)

## המצלמה לא נמצאת

1. האם המחשב מגיע אליה? ‏`ping 192.168.0.50`.
2. ‏multicast חסום לעיתים קרובות (מצלמות Wi-Fi, רשתות אורחים, VLAN, חומות אש).
   בדקו את הרשת ישירות: `odm discover --sweep 192.168.0.0/24`, או הוסיפו אותה
   תחת **Settings** באפליקציה.
3. ייתכן ש-ONVIF כבוי במצלמה. יצרנים רבים שולחים אותו כבוי: הפעילו אותו בממשק
   הווב של המצלמה או באפליקציית היצרן, וצרו שם משתמש ONVIF.
4. הוסיפו את המצלמה לפי כתובת: `odm info IP:PORT`, או **Add...** באפליקציה.
   פורטים נפוצים ל-ONVIF: ‏80, ‏8000, ‏8080, ‏8899, ‏2020, ‏5000, ‏6688, ‏10000.
5. חומת אש מקומית במחשב עלולה לחסום את תשובות הגילוי (UDP). אפשרו UDP נכנס מרשת
   המצלמות, או הוסיפו מצלמות לפי כתובת.
6. המחשב לא מגיע לרשת המצלמות בכלל? השתמשו ב-[odm-server](server.md).
7. ‏Windows: "כל הרשתות המקומיות" מניח ‎/24; רשמו את הרשת האמיתית ב-Settings.

## ‏NotAuthorized / ההתחברות נדחית

- משתמש או סיסמה שגויים. במצלמות רבות יש חשבון ONVIF נפרד, שאינו זהה להתחברות
  לאפליקציה או לממשק הווב.
- שעון המצלמה רחוק מהאמת. ‏ODM Linux מתקן את ההפרש, אבל יש מצלמות שעדיין דוחות;
  כוונו את השעה (`odm time HOST --sync`) ונסו שוב.
- כמה ניסיונות כושלים עלולים לנעול את החשבון לכמה דקות.
- ‏`odm` יוצא במקרה הזה עם קוד 2; באפליקציה כרטיס המכשיר נצבע באדום.

## אין וידאו חי באפליקציה

- ‏`odm stream-uri HOST` מציג את כתובת ה-RTSP. נסו אותה ב-VLC או ב-`ffplay`
  (‏`--with-credentials` מוסיף את פרטי ההתחברות – התייחסו לפלט כסוד).
- אם שורת המצב אומרת *snapshot mode*, נגן ה-RTSP נכשל או חסר: האפליקציה צריכה
  ‏Qt Multimedia עם רכיב FFmpeg. בהתקנת deb ודאו ש-`python3-pyside6.qtmultimedia`
  ו-`python3-pyside6.qtmultimediawidgets` מותקנים; ב-AppImage וב-Windows הוא כלול.
- יש מצלמות שמאפשרות רק מעט זרמים בו-זמנית; סגרו צופים אחרים או השתמשו בפרופיל
  הזרם המשני.
- דרך odm-server: וידאו דורש restream מוגדר (`streams`), אחרת מוצגות רק תמונות.

## ‏PTZ מתנהג מוזר

מצלמות זולות רבות מצהירות על `AbsoluteMove` אבל מדווחות מיקום `0,0`, או ממשיכות
לזוז עד `stop`. השתמשו בתנועות קצרות (`odm ptz HOST left --seconds 0.3`) ובדקו
עם `odm ptz HOST position`. נקודות שמורות במצלמה הן הדרך האמינה ביותר לחזור למיקום.

## האפליקציה לא עולה

- *"odm-gui needs Qt for Python (PySide6...)"*: התקינו PySide6 כמו שההודעה אומרת
  (‏Debian 13+/Ubuntu 25.04+: חבילות `python3-pyside6.*`; ‏Fedora: ‏`python3-pyside6`;
  ‏Arch: ‏`pyside6`), או השתמשו ב-AppImage / ‏pipx ב-Debian 12 וב-Ubuntu 22.04/24.04.
- ‏AppImage: ‏*"could not load Qt"*: התקינו את ספריות OpenGL/EGL ו-xkbcommon
  (‏Debian/Ubuntu: ‏`libgl1 libegl1 libxkbcommon0`).
- ה-AppImage לא רץ בכלל: הוא צריך FUSE (‏`libfuse2` בהפצות רבות), או הריצו אותו עם
  ‏`--appimage-extract-and-run`. גרסת glibc חייבת להיות 2.35 ומעלה.
- ‏Qt ‏*"could not load the platform plugin xcb"*: התקינו `libxcb-cursor0`
  (‏Debian/Ubuntu) או `xcb-util-cursor` (‏Fedora/Arch).

## ‏odm-server

- האפליקציה אומרת *"this computer is not on the server's client list"*: הוסיפו את
  כתובת המחשב ל-`clients` ב-`server.json` והפעילו את השרת מחדש.
- *"server rejected the access token"*: העתיקו שוב עם `odm-server token`.
- *"changes are switched off on the server (allow_writes)"*: צפוי – השרת לקריאה
  בלבד כברירת מחדל.
- *"... is not available through the server"*: קריאה חסומה, ראו [server.md](server.md).
- ‏`'bind' must be one explicit address`: השתמשו בכתובת של המחשב ברשת, לא ב-`0.0.0.0`.

## דיווח על בעיה

פתחו issue בכתובת https://github.com/Guy008/odm-linux/issues וצרפו: גרסת ODM Linux
(‏`odm --version`), ההפצה ודרך ההתקנה, יצרן/דגם/קושחה של המצלמה (מתוך `odm info`),
הפקודה שהרצתם והשגיאה. **הסירו קודם סיסמאות, טוקנים, כתובות IP ציבוריות ומספרים סידוריים.**

</div>
