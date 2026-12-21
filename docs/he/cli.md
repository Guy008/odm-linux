<div dir="rtl">

# שורת הפקודה (`odm`)

[לתוכן העניינים](index.md) · [English](../en/cli.md)

```
odm [-u USER] [-p PASSWORD] [-t TIMEOUT] COMMAND ...
odm -V | --version
odm COMMAND --help
```

ב-AppImage: ‏`./ODM_Linux-<ver>-x86_64.AppImage --cli COMMAND ...`.
בהתקנה מחבילה יש גם דף man: ‏`man odm`.

## אפשרויות כלליות

| אפשרות | משמעות |
|---|---|
| `-u USER`, `--user USER` | שם המשתמש במצלמה; אם לא ניתן `-p`, הסיסמה תיתבקש |
| `-p PASSWORD`, `--password PASSWORD` | סיסמת המצלמה. עדיף להימנע: היא גלויה ברשימת התהליכים ובהיסטוריית המעטפת. עדיף `$ODM_PASSWORD` או `odm account set` |
| `-t SECONDS`, `--timeout SECONDS` | זמן המתנה לכל בקשה ברשת (ברירת מחדל 10) |

**HOST** הוא `IP`, ‏`IP:port` או כתובת מלאה של שירות המכשיר
(`http://IP:port/onvif/device_service`). אם אין פורט, מניחים 80.

**איזו התחברות נבחרת:** ‏`-u`/`-p`, אחר כך `$ODM_USER` / `$ODM_PASSWORD`, אחר כך
החשבון השמור עבור `IP:port`, אחר כך עבור `IP`, ולבסוף חשבון ברירת המחדל.

## קודי יציאה

‏`0` הצלחה, ‏`1` שגיאה, ‏`2` המצלמה דחתה את ההתחברות (NotAuthorized).

---

## ‏discover

מציאת מכשירי ONVIF: ‏WS-Discovery ב-multicast, ועוד בדיקה ישירה (unicast) של רשתות שתבחרו.

| אפשרות | משמעות |
|---|---|
| `-w SECONDS`, `--wait SECONDS` | כמה זמן להמתין לתשובות (ברירת מחדל 3) |
| `--sweep [NET ...]` | לבדוק גם את הרשתות האלה (CIDR כמו `a.b.c.d/nn`, טווח `a.b.c.d-e`, או כתובת אחת). בלי ערך: כל הרשתות המקומיות |
| `--no-sweep` | ‏multicast בלבד (כמו ODM של Windows) |
| `--save` | לשמור את רשתות `--sweep` כברירת מחדל להרצות הבאות ולאפליקציה |
| `--json` | פלט JSON |

בלי `--sweep` ובלי `--no-sweep` נבדקות הרשתות השמורות בהגדרות (`sweep_networks`,
וכל הרשתות המקומיות אם `sweep_local_subnets` הוא true). כתובות שב-`sweep_exclude`
לא נבדקות לעולם. רשתות של יותר מ-4096 כתובות נדחות.

```bash
odm discover
odm discover --sweep 192.168.0.0/24
odm discover --sweep 192.168.0.100-120 --save
odm discover --sweep            # all local subnets
odm discover --no-sweep --json
```

עמודות הפלט: ADDRESS, ‏NAME, ‏HARDWARE, ‏LOCATION, ‏XADDR. בדקו רק רשתות שבבעלותכם:
ברשתות עם מערכת לגילוי חדירות, בדיקה של כתובות רבות עלולה להפעיל התראות.

## ‏info

```bash
odm info HOST
```

‏JSON עם כתובת שירות המכשיר, הפרש השעון, פרטי המכשיר, שם ומיקום, כתובות
השירותים, ממשקי הרשת וסיכום של כל פרופיל. חלק שהמצלמה מסרבת לו מוצג כ-
`{"error": ...}` במקום לעצור הכול.

## ‏profiles

```bash
odm profiles HOST
```

טבלה: TOKEN, ‏NAME, ‏CODEC, ‏RESOLUTION, ‏FPS, ‏KBPS, ‏PTZ.

## ‏stream-uri

```bash
odm stream-uri HOST [--profile TOKEN] [--protocol RTSP|UDP|TCP|HTTP] [--with-credentials]
```

מדפיס את כתובת הזרם של פרופיל (ברירת מחדל: הראשון). הכתובת מודפסת **בלי**
הסיסמה, אלא אם נותנים `--with-credentials` – ואז יש להתייחס לפלט כסוד.

## ‏snapshot

```bash
odm snapshot HOST [--profile TOKEN] [-o FILE]     # default file: snapshot.jpg
```

## ‏events

```bash
odm events HOST [--filter TOPIC] [--duration SECONDS] [--json]
odm events HOST                              # until Ctrl-C
odm events HOST --duration 60 --json         # one JSON object per line
odm events HOST --filter 'tns1:RuleEngine//.'
```

משתמש במנוי PullPoint של ONVIF.

## ‏time

```bash
odm time HOST                                # show the clock, offset and NTP settings
odm time HOST --sync                         # set the camera clock from this computer
odm time HOST --ntp pool.ntp.org 10.1.2.1    # switch to NTP with these servers
odm time HOST --sync --tz CET-1CEST,M3.5.0,M10.5.0/3
```

‏`--tz` מקבל מחרוזת POSIX TZ, והוא מוחל יחד עם `--sync` או `--ntp`.

## ‏name

```bash
odm name HOST                                     # show
odm name HOST --name "Front door" --location "Outside"
```

## ‏users

```bash
odm users HOST            # USERNAME, LEVEL (passwords are never shown)
```

## ‏ptz

```bash
odm ptz HOST ACTION [VALUE] [--profile TOKEN] [--speed S] [--seconds T]
```

| פעולה | |
|---|---|
| `status`, `position`, `support` | מצב PTZ, המיקום הנוכחי, ובמה המצלמה תומכת |
| `left`, `right`, `up`, `down`, `zoomin`, `zoomout` | תנועה רציפה למשך `--seconds` (ברירת מחדל 0.5) במהירות `--speed` (ברירת מחדל 0.5), ואז עצירה |
| `stop`, `home` | עצירה; מעבר למיקום הבית |
| `moveto PAN,TILT[,ZOOM]` | תנועה למיקום מוחלט (אם נתמך), ממתין עד שהתנועה נגמרת; `--speed` רשות |
| `presets`, `goto TOKEN`, `save NAME`, `remove TOKEN` | רשימה / מעבר / שמירה / מחיקה של נקודות שמורות |

```bash
odm ptz HOST left --seconds 0.3
odm ptz HOST moveto 0.1,-0.3,0
odm ptz HOST save "Door"
```

מצלמות זולות רבות מקבלות `AbsoluteMove` אבל לא מדווחות מיקום אמיתי, או ממשיכות
לזוז עד `stop`. בדקו עם `position` לפני התנועה ואחריה.

## ‏reboot

```bash
odm reboot HOST          # asks first
odm reboot HOST -y       # no question
```

## ‏call – כל פעולת ONVIF

```bash
odm call HOST SERVICE OPERATION ['JSON-PARAMS'] [--xml]
odm call HOST media GetProfiles
odm call HOST ptz GetPresets '{"ProfileToken":"PROFILE_000"}'
odm call HOST device GetNetworkInterfaces --xml     # raw XML answer
```

שירותים: `analytics`, ‏`device`, ‏`deviceio`, ‏`events`, ‏`imaging`, ‏`media`,
‏`media2`, ‏`ptz`, ‏`receiver`, ‏`recording`, ‏`replay`, ‏`search`.
תחביר הפרמטרים: [library.md](library.md). ‏`call` לא מבקש אישור – זהירות עם
‏`Set*`, ‏`Create*`, ‏`Delete*`.

## ‏account – התחברויות שמורות

```bash
odm account set admin                          # default login (asks for the password)
odm account set viewer --device 192.168.0.51   # login for one camera (host or host:port)
odm account list                               # DEVICE, USERNAME - never passwords
odm account remove --device 192.168.0.51
```

‏`account set` קורא את הסיסמה מ-`$ODM_PASSWORD` אם הוא מוגדר, אחרת שואל.

## ‏desktop – קיצור בתפריט (לינוקס)

```bash
odm desktop             # add "ODM Linux" to the application menu (for pipx installs)
odm desktop --remove
```

לא נחוץ עם חבילות deb/rpm/Arch, שמתקינות את הקיצור בעצמן.

## משתני סביבה

| משתנה | |
|---|---|
| `ODM_USER`, `ODM_PASSWORD` | ההתחברות שמשמשת כשלא ניתנו `-u`/`-p` |
| `ODM_CONFIG_DIR` | תיקיית הגדרות במקום `~/.config/odm-linux` |

</div>
