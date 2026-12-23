<div dir="rtl">

# התקנה

[לתוכן העניינים](index.md) · [English](../en/install.md)

את הקבצים מורידים מ[דף ה-Releases](https://github.com/Guy008/odm-linux/releases).
בכל גרסה יש גם קובץ `SHA256SUMS`; כך בודקים הורדה:
`sha256sum -c SHA256SUMS --ignore-missing`.

בהמשך, `<ver>` הוא מספר הגרסה, למשל `0.2.0`.

## באיזו דרך להתקין?

| המערכת שלך | שורת פקודה ושרת | אפליקציה גרפית |
|---|---|---|
| ‏Debian 13 ומעלה, Ubuntu 25.04 ומעלה, Mint שמבוסס עליהן | `.deb` | `.deb` (עם PySide6 של ההפצה) |
| ‏Debian 12, ‏Ubuntu 22.04 / 24.04, ‏Mint 21/22 | `.deb` | ‏AppImage, או pipx / `install.sh` |
| ‏Fedora, הפצות דמויות RHEL, ‏openSUSE | `.rpm` | `.rpm` (ב-Fedora יש PySide6) |
| ‏Arch, ‏Manjaro | ‏AUR / `.pkg.tar.zst` | אותו דבר, ועוד `pacman -S pyside6` |
| כל לינוקס x86_64 אחר (glibc 2.35 ומעלה) | ‏AppImage (`--cli`, `--server`) | ‏AppImage |
| ‏Windows 10 / 11 ‏x64 (ניסיוני) | מתקין | מתקין |

## ‏Debian, ‏Ubuntu, ‏Linux Mint ‏(deb)

```bash
sudo apt install ./odm-linux_<ver>_all.deb
```

החבילה תלויה רק ב-`python3` וב-`python3-requests`. האפליקציה הגרפית משתמשת
בחבילות PySide6 של ההפצה (`python3-pyside6.qtwidgets`,
`python3-pyside6.qtmultimedia`, `python3-pyside6.qtmultimediawidgets`,
`python3-pyside6.qtsvg`), ו-apt מתקין אותן אוטומטית כ-Recommends במקום שבו הן
קיימות: **Debian 13 ומעלה, Ubuntu 25.04 ומעלה**.

ב-Debian 12 וב-Ubuntu 22.04 / 24.04 אין חבילות PySide6. שם חבילת ה-deb נותנת
`odm` ו-`odm-server` עובדים, ולאפליקציה הגרפית משתמשים ב-AppImage או ב-pipx
(ראו בהמשך). הרצת `odm-gui` בלי PySide6 מדפיסה בדיוק את ההוראות האלה.

החבילה מתקינה את `/usr/bin/odm`, ‏`/usr/bin/odm-gui`, ‏`/usr/bin/odm-server`,
קיצור בתפריט היישומים, דפי man ‏(`man odm`, ‏`man odm-gui`, ‏`man odm-server`)
ויחידת systemd למשתמש עבור השרת (`/usr/lib/systemd/user/odm-server.service`).

הסרה: `sudo apt remove odm-linux`.

## ‏Fedora, הפצות דמויות RHEL, ‏openSUSE ‏(rpm)

```bash
sudo dnf install ./odm-linux-<ver>-1.noarch.rpm
# openSUSE:
sudo zypper install ./odm-linux-<ver>-1.noarch.rpm
```

‏`python3-pyside6` הוא תלות "רכה" (מותקן אם הוא זמין; ב-Fedora הוא קיים).
אם בהפצה שלך אין PySide6, השתמשו ב-AppImage לאפליקציה הגרפית.

הסרה: `sudo dnf remove odm-linux`.

## ‏Arch Linux, ‏Manjaro

מה-AUR (החבילה `odm-linux`), בעזרת כלי ה-AUR שלכם:

```bash
yay -S odm-linux
```

או מקובץ החבילה שבדף הגרסה:

```bash
sudo pacman -U odm-linux-<ver>-1-any.pkg.tar.zst
sudo pacman -S pyside6        # רשות: נדרש לאפליקציה הגרפית
```

הסרה: `sudo pacman -R odm-linux`.

## ‏AppImage (כל הפצת x86_64)

קובץ אחד שכולל בתוכו Python ו-Qt. דורש glibc 2.35 ומעלה (Ubuntu 22.04,
‏Debian 12, ‏Fedora 36 ואילך) ואת ספריות שולחן העבודה הרגילות (libGL, ‏libEGL,
‏libxkbcommon) שקיימות בכל התקנה עם שולחן עבודה.

```bash
chmod +x ODM_Linux-<ver>-x86_64.AppImage
./ODM_Linux-<ver>-x86_64.AppImage                       # the desktop app
./ODM_Linux-<ver>-x86_64.AppImage --cli discover        # = odm discover
./ODM_Linux-<ver>-x86_64.AppImage --server run          # = odm-server run
```

טיפ: עם alias שורת הפקודה מרגישה טבעית:

```bash
alias odm='~/Apps/ODM_Linux-<ver>-x86_64.AppImage --cli'
```

ה-AppImage לא מוסיף קיצור לתפריט בעצמו; אם רוצים קיצור, משתמשים בכלי
שילוב AppImage. הסרה: פשוט מוחקים את הקובץ.

## ‏pipx או install.sh (מקוד המקור, למשתמש בלבד)

לא צריך הרשאות root; הכול מותקן בתיקיית הבית. דרוש Python 3.10 ומעלה.

```bash
git clone https://github.com/Guy008/odm-linux.git
cd odm-linux
./install.sh              # app + command line + menu entry
./install.sh --no-gui     # command line and server only
```

- אם [pipx](https://pipx.pypa.io) מותקן, הסקריפט משתמש בו; אחרת הוא יוצר
  סביבה וירטואלית פרטית ב-`~/.local/share/odm-linux/venv` ומקשר את `odm`,
  ‏`odm-gui` ו-`odm-server` לתוך `~/.local/bin`.
- הגרסה עם הממשק הגרפי מורידה את PySide6 מ-PyPI (כ-150MB). עם `--no-gui` ההתקנה
  קטנה בהרבה.
- הרצה חוזרת משדרגת (`git pull && ./install.sh`). ההגדרות נשמרות.
- אם חסר `venv`: ‏`sudo apt install python3-venv` ‏(Debian/Ubuntu).
- אם מתקבל `odm: command not found`, הוסיפו את `~/.local/bin` ל-`PATH`.

הסרה:

```bash
./uninstall.sh            # keeps your settings in ~/.config/odm-linux
./uninstall.sh --purge    # deletes them too
```

‏`uninstall.sh` גם מכבה שירות `odm-server` פעיל ומוחק את היחידה שלו מ-`~/.config/systemd/user`.

‏pipx בלי לשכפל את המאגר:

```bash
pipx install "odm-linux[gui] @ git+https://github.com/Guy008/odm-linux.git"
odm desktop               # add the menu entry
# remove: odm desktop --remove && pipx uninstall odm-linux
```

לשורת פקודה בלבד, מורידים את `[gui]`.

## ‏Windows 10 / 11 ‏(x64) – ניסיוני

> התמיכה ב-Windows חדשה, ו**נבדקה רק במערכת ה-CI** (בנייה ובדיקת עשן). נשמח
> לשמוע מה עובד ומה לא.

מריצים את `ODM_Linux-<ver>-windows-x64-setup.exe`. ההתקנה נכנסת ל-
`C:\Program Files\ODM Linux`, מוסיפה את **ODM Linux** לתפריט התחל, ומציעה שתי
אפשרויות: סמל על שולחן העבודה, והוספת `odm` ו-`odm-server` ל-PATH. הקבצים
`odm.exe` ו-`odm-server.exe` נמצאים בתיקיית ההתקנה.

הבדלים לעומת לינוקס:

- ההגדרות נשמרות ב-`%APPDATA%\odm-linux\config.json` (וגם `server.json`).
- בלי הפקודה `ip` של לינוקס, סריקת "כל הרשתות המקומיות" מניחה רשת ‎/24 סביב כל
  כתובת מקומית. אם רשת המצלמות גדולה או קטנה מזה, רשמו אותה במפורש.
- ‏`odm desktop` קיים רק בלינוקס (המתקין יוצר את הקיצור בתפריט התחל).
- ל-`odm-server` אין שילוב כשירות: מריצים אותו בחלון מסוף, או יוצרים משימה
  ב-Task Scheduler שמריצה `odm-server.exe run` בכניסה למערכת.
- הרשאת קובץ פרטי (600) היא מושג של יוניקס; ב-Windows הקובץ מוגן בהרשאות
  הרגילות של פרופיל המשתמש.

הסרה: הגדרות > אפליקציות > ODM Linux > הסר התקנה.

## מה נבדק בפועל

- החבילות מותקנות ורצות בקונטיינרים של Debian 12 ו-13, ‏Ubuntu 22.04 ו-24.04,
  ‏Fedora 41 ו-Arch Linux.
- האפליקציה הגרפית מתוך ה-AppImage עולה ב-Debian 12 וב-Fedora 41.
- ‏Windows: בנייה ובדיקת עשן ב-CI בלבד.

## איפה הכול נמצא

| מה | לינוקס | Windows |
|---|---|---|
| התחברויות, רשתות שמורות, מכשירים שהוספו ידנית, חיבור לשרת | `~/.config/odm-linux/config.json` (הרשאה 600) | `%APPDATA%\odm-linux\config.json` |
| הגדרות השרת והטוקן | `~/.config/odm-linux/server.json` (הרשאה 600) | `%APPDATA%\odm-linux\server.json` |
| קיצור בתפריט (pipx / install.sh) | `~/.local/share/applications/odm-linux.desktop` | תפריט התחל |

משתנה הסביבה `ODM_CONFIG_DIR` מחליף את תיקיית ההגדרות (גם `XDG_CONFIG_HOME` נלקח בחשבון).

</div>
