<div dir="rtl">

# ODM Linux

[English](README.md) · **עברית**

**מנהל מכשירי ONVIF מקורי ללינוקס.** מוצאים את מצלמות ה-IP ברשת, צופים בהן בשידור
חי ומשנים את ההגדרות שלהן – שעה, רשת, משתמשים, מקודד וידאו, הגדרות תמונה, PTZ,
אירועים – בלי Windows ובלי Wine.

‏ODM Linux כולל אפליקציה גרפית מבוססת Qt ‏(`odm-gui`), כלי שורת פקודה (`odm`),
שער רשת אופציונלי (`odm-server`) וספריית Python קטנה. תוכנה חופשית בקוד פתוח (MIT).

<!-- ![ODM Linux main window](docs/screenshot.png) -->

## יכולות

- **גילוי שמוצא יותר מצלמות**: ‏multicast של ONVIF, ועוד בדיקה ישירה של רשתות
  שתבחרו – בשביל מצלמות Wi-Fi, ‏VLAN וחומות אש שחוסמות multicast.
- **צפייה חיה**: ‏RTSP דרך Qt Multimedia, עם מעבר אוטומטי לתמונות כשצריך.
- **16 מסכי ניהול**: זיהוי, שעה/NTP, תחזוקה (הפעלה מחדש, איפוס יצרן, גיבוי/שחזור,
  העלאת קושחה), רשת, משתמשים, יומן מערכת, ממסרים, ממשק ווב, אירועים, מקודד וידאו,
  הגדרות תמונה, פרופילים, PTZ עם נקודות שמורות, אנליטיקה (קריאה בלבד).
- **‏ONVIF explorer** ו-`odm call`: שליחת *כל* פעולת ONVIF לכל שירות.
- **שורת פקודה לסקריפטים** עם פלט JSON, וממשק Python.
- **‏odm-server**: שימוש באפליקציה ממחשב שלא מגיע למצלמות, בלי שהמחשב הזה יחזיק
  אי פעם את סיסמאות המצלמות. קריאה בלבד כברירת מחדל.
- **זהירות עם סודות**: קובץ ההגדרות פרטי (הרשאה 600), סיסמאות לא מודפסות לעולם,
  כתובות זרם מוצגות בלי פרטי התחברות.

## הורדה

מ[דף ה-Releases](https://github.com/Guy008/odm-linux/releases):

| מערכת | קובץ |
|---|---|
| ‏Debian, ‏Ubuntu, ‏Linux Mint | `odm-linux_<ver>_all.deb` |
| ‏Fedora, דמויות RHEL, ‏openSUSE | `odm-linux-<ver>-1.noarch.rpm` |
| ‏Arch, ‏Manjaro | ‏AUR ‏`odm-linux`, או `odm-linux-<ver>-1-any.pkg.tar.zst` |
| כל לינוקס x86_64 ‏(glibc 2.35+) | `ODM_Linux-<ver>-x86_64.AppImage` |
| ‏Windows 10/11 ‏x64 (ניסיוני) | `ODM_Linux-<ver>-windows-x64-setup.exe` |

## התקנה מהירה

```bash
# Debian / Ubuntu / Mint
sudo apt install ./odm-linux_<ver>_all.deb
# Fedora
sudo dnf install ./odm-linux-<ver>-1.noarch.rpm
# Arch / Manjaro
yay -S odm-linux                      # or: sudo pacman -U odm-linux-<ver>-1-any.pkg.tar.zst
sudo pacman -S pyside6                # for the GUI
# Any distribution
chmod +x ODM_Linux-<ver>-x86_64.AppImage && ./ODM_Linux-<ver>-x86_64.AppImage
# From source, per user, no sudo
git clone https://github.com/Guy008/odm-linux.git && cd odm-linux && ./install.sh
```

הממשק הגרפי בחבילת ה-deb משתמש ב-PySide6 של ההפצה, שקיים ב-Debian 13 ומעלה
וב-Ubuntu 25.04 ומעלה. ב-Debian 12 וב-Ubuntu 22.04/24.04 חבילת ה-deb נותנת את
שורת הפקודה ואת השרת; לממשק הגרפי השתמשו ב-AppImage או ב-`install.sh`.
פרטים: [התקנה](docs/he/install.md).

```bash
odm discover --sweep 192.168.0.0/24    # find cameras
odm account set admin                  # store the camera login
odm info 192.168.0.50:8000
odm-gui                                # or "ODM Linux" in the application menu
```

## המדריך

[מדריך בעברית](docs/he/index.md) · [English manual](docs/en/index.md)

[התקנה](docs/he/install.md) · [התחלה מהירה](docs/he/quickstart.md) ·
[האפליקציה](docs/he/gui.md) · [שורת הפקודה](docs/he/cli.md) ·
[odm-server](docs/he/server.md) · [תאימות](docs/he/compatibility.md) ·
[אבטחה](docs/he/security.md) · [פתרון תקלות](docs/he/troubleshooting.md) ·
[שאלות נפוצות](docs/he/faq.md) · [ספריית Python](docs/he/library.md)

## מה נתמך ומה לא

**נתמך:** ליבת ONVIF Profile S – ‏WS-Discovery ובדיקת unicast, ניהול מכשיר,
פרופילים ומקודד של Media1, צפייה חיה ב-RTSP ותמונות, PTZ, הגדרות תמונה, אירועי
PullPoint, משתמשים, רשת, שעה/NTP, הפעלה מחדש/איפוס, גיבוי/שחזור, העלאת קושחה,
ממסרים. כל פעולה אחרת דרך ה-explorer או `odm call`. נבדק עם קומץ מצלמות אמיתיות.

**לא נתמך:** הקלטה / NVR וניגון Profile G, שמע וערוץ שמע חוזר, עריכת חוקי
אנליטיקה, דחיפת אירועים (רק PullPoint), ניהול תעודות / HTTPS, מסכי הגדרת IPv6,
אפליקציות ענן / P2P של יצרנים. הטבלה המלאה: [תאימות](docs/he/compatibility.md).

**מערכות:** לינוקס x86_64 (החבילות נבדקו ב-Debian 12/13, ‏Ubuntu 22.04/24.04,
‏Fedora 41, ‏Arch). ‏Windows: חדש וניסיוני, נבדק רק ב-CI.

## מצב הפרויקט

בטא. קריאת נתונים נבדקה היטב על מצלמות אמיתיות; שינויי הגדרות מומשו בכל המסכים
אבל נוסו על פחות דגמים. **שינוי הגדרות רשת, משתמשים או מקודד הווידאו עלול לנתק
מקליטים שמשתמשים במצלמה** – האפליקציה מבקשת אישור לפני שינויים כאלה.

## אבטחה

ההתחברויות נשמרות כטקסט גלוי בקובץ בהרשאה 600; ‏`odm-server` עובד ב-HTTP רגיל
(השתמשו בו ברשת מקומית מהימנה או דרך VPN / מנהרת SSH). ראו [אבטחה](docs/he/security.md).
דיווח על חולשות – באופן פרטי: [SECURITY.md](SECURITY.md).

## תמיכה ותרומה

- שאלות ובאגים: [GitHub Issues](https://github.com/Guy008/odm-linux/issues).
  קראו קודם את [פתרון התקלות](docs/he/troubleshooting.md), ו**לעולם אל תדביקו
  סיסמאות או כתובות זרם עם פרטי התחברות**.
- תרומה לפרויקט: [CONTRIBUTING.md](CONTRIBUTING.md).

## איך זה נבנה

מימוש חדש ועצמאי ב-Python. ההתנהגות של ONVIF Device Manager ל-Windows (המסכים
שלו, ואילו פעולות ONVIF כל מסך משמש) נלמדה כדי לשחזר את אותו סט יכולות; אין בו
קוד מהתוכנה המקורית. הבקשות נבנות ממילוני Python פשוטים, בלי קובצי WSDL.

הפרויקט אינו קשור לארגון ONVIF או למחברי ONVIF Device Manager ל-Windows.
‏"ONVIF" הוא סימן מסחרי של ONVIF Inc.

## רישיון

‏MIT – ראו [LICENSE](LICENSE).

</div>
