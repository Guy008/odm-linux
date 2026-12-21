<div dir="rtl">

# התחלה מהירה

[לתוכן העניינים](index.md) · [English](../en/quickstart.md)

לפני שמתחילים: ONVIF צריך להיות מופעל במצלמה. יצרנים רבים שולחים את המצלמה
כשהוא כבוי, או עם משתמש ONVIF נפרד – בדקו קודם בממשק הווב של המצלמה או
באפליקציית היצרן.

## עם האפליקציה הגרפית

1. פתחו את **ODM Linux** מתפריט היישומים (או הריצו `odm-gui`).
2. למעלה משמאל: הקלידו שם משתמש וסיסמה של המצלמה ולחצו **Log in**.
   ההתחברות הזו משמשת לכל המצלמות, אלא אם מגדירים התחברות נפרדת למכשיר מסוים.
3. לחצו **Refresh**. מצלמות שעונות לגילוי ONVIF יופיעו ברשימה.
4. חסרות מצלמות? לחצו **Settings**, רשמו את רשת המצלמות (למשל `192.168.0.0/24`
   או `192.168.0.100-120`), ‏**OK**, ושוב **Refresh**. אפשר גם ללחוץ **Add...**
   ולהקליד `IP` או `IP:port`.
5. בחרו מצלמה. הכרטיס שלה מופיע באמצע; פתחו את **Live video**.

## עם שורת הפקודה

```bash
odm discover                                   # multicast discovery
odm discover --sweep 192.168.0.0/24 --save     # also probe this network, and remember it
odm account set admin                          # store the login (asks for the password)
odm info 192.168.0.50:8000                     # model, firmware, services, profiles
odm snapshot 192.168.0.50:8000 -o cam.jpg      # save a picture
odm stream-uri 192.168.0.50:8000               # RTSP address (without the password)
```

הפורט הוא פורט ה-ONVIF של המצלמה (לעיתים קרובות 80, ‏8000, ‏8080, ‏8899, ‏2020,
‏6688 או 10000); ‏`odm discover` מציג אותו בעמודה XADDR.

## ומכאן

- [האפליקציה הגרפית](gui.md) ו[שורת הפקודה](cli.md) בפירוט.
- המחשב לא מגיע למצלמות? [odm-server](server.md).
- משהו לא עובד? [פתרון תקלות](troubleshooting.md).

</div>
