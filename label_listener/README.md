# Label Listener

A small Windows program that lets **Send Printer Data** on a service order page feed
ZebraDesigner. It runs in the background on the PC with the Zebra printer.

## How it works

```
Service order page ──POST so_number──▶ Label Listener ──GET + token──▶ Vitec app
(browser, this PC)                     127.0.0.1:5000                  /vitec/label-data/<so>/
                                             │
                                             ▼
                          %USERPROFILE%\ZebraData\label_printing_data.csv
                                             │
                                             ▼
                          ZebraDesigner template (CSV as data source) ──▶ printer
```

1. **Send Printer Data** (in `static/js/customAddServiceOrder.js`) sends the service order
   number to `http://127.0.0.1:5000/download-label`. That's the listener on the same PC.
   The listener only listens on `127.0.0.1`, so other computers can't reach it.
2. **The listener only accepts requests from the Vitec app's pages** (CORS). Those are the
   configured app address, the old `run.app` address and local development; any other
   website is refused. It also answers the browser's check before a website may call a
   program on this computer (Private Network Access).
3. **It asks the Vitec app for the service order's instruments,** using this PC's label
   token (`Authorization: Bearer <token>`). No user password is involved, so it can't lock
   anyone out.
4. **It writes the instruments (ID, Make, Type) to the CSV,** in the service order's order,
   replacing the previous file. ZebraDesigner prints one label per row.
5. **The page shows the result** at the top: the number of instruments sent, or the reason
   it failed.

### Label tokens

- **One per PC.** Each PC gets its own token, created in the app's admin under
  **Label tokens**.
- **Shown once.** The app stores only a hash of it, so copy it when it's displayed.
- **Revoking.** Untick **Active** on a token (for example, for a lost laptop). The admin
  list also shows when each token was last used.

## Installing on a Windows PC

Before you start, you need the installer (`LabelListenerInstaller-2.0.exe`, see
[Building](#building-the-installer)) and administrator rights on the PC.

1. **Create a token.** In the Vitec app, go to **Admin → Label tokens → Add**, enter a name
   for the PC (for example "Front desk laptop"), click **Save**, and copy the token from
   the yellow message.
2. **Run the installer.**
   - If Windows SmartScreen says "Windows protected your PC", click **More info → Run
     anyway**. The installer isn't code-signed.
   - When asked, keep the address `https://admin.viteccalibrations.com` and paste the token.
   - Leave **Start the Label Listener now** ticked.
3. **Check that it's running.** Open <http://127.0.0.1:5000/health> (there's also a "Label
   Listener status" shortcut in the Start menu). You should see `"status": "ok"` and
   `"token_configured": true`.
4. **Print a test.** Open a service order in the app and click **Send Printer Data**.
   - **First time only:** if Chrome or Edge asks whether the site may access devices on
     your local network, click **Allow**.
   - Then print from ZebraDesigner as usual.

The listener starts automatically at every Windows sign-in, for every user of the PC.

### Upgrading from version 1.0

Run the 2.0 installer over it, using the same steps. It replaces the old program in the same
folder, stops the old one, and removes its old startup entry. The ZebraDesigner template
needs no changes: the CSV file name, location and columns are the same.

Version 1.0 had a user password built into the program. Once every PC runs 2.0:
- Delete the old `label_listener.exe` and `LabelListenerInstaller.exe` (the
  `label data server` folder).
- Consider changing that account's password.

### Settings

The installer writes `C:\Program Files\LabelListener\config.ini`; see `config.example.ini`
for every option. To change the address or token later, run the installer again, or edit
the file as administrator and restart the listener (sign out and back in).

## Troubleshooting

| What you see | What to do |
|---|---|
| "Make sure the Zebra listener is running" | Open <http://127.0.0.1:5000/health>. If it doesn't load, start **Label Listener** from the Start menu's Startup folder, or reinstall. If it loads, the browser blocked the request: in the site's settings (padlock icon), allow **Local network access** |
| "Rejected this computer's label token" | The token was revoked or mistyped. Create a new one and run the installer again |
| "Couldn't reach https://…" | No internet, or the app address in `config.ini` is wrong |
| "Couldn't write …label_printing_data.csv" | The file is open in Excel or another program. Close it and try again |
| Wrong characters on labels | Set `encoding` in `config.ini` to match the ZebraDesigner data source (for example `utf-8`) |
| Anything else | Check the log: `%APPDATA%\LabelListener\listener.log` |

## Building the installer

Do this on a Windows PC, only when the listener code changes.

1. Copy this `label_listener` folder to the PC and double-click **`build.bat`**. It:
   1. installs **Python 3.13** and **Inno Setup** with `winget` if they're missing.
      Windows may ask for permission (UAC) during these installs. If `winget` isn't
      available, install them by hand from python.org and jrsoftware.org, then run
      `build.bat` again. Python doesn't need to be on PATH.
   2. creates a virtual environment and installs `requirements.txt`
   3. builds `dist\label_listener.exe` with PyInstaller (one file, no console window)
   4. builds the installer: `Output\LabelListenerInstaller-2.0.exe`

   The window stays open at the end so you can read the result.

To release a new version, change `VERSION` in `label_listener.py` and `AppVersion` in
`label_listener.iss`.

Some antivirus programs flag new PyInstaller executables. If that happens, allow
`label_listener.exe`, or report the false positive to the antivirus vendor.

### Running from source, for testing

```bat
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy config.example.ini config.ini   & rem then add the token
python label_listener.py
```

`LABEL_LISTENER_CONFIG` (path to a config file) and `LABEL_LISTENER_PORT` override the
defaults for testing. The service order page always calls port 5000.
