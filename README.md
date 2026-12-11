# Vitec Calibrations Admin

Internal web app for managing Vitec Calibrations' customers, their instruments and
calibration service orders. Staff can record institutions and instruments, build service
orders, enter measured values, and generate service order PDFs and labels.

**Stack:** Django 5.2 LTS · PostgreSQL · Bootstrap · WeasyPrint (PDFs) · Google Cloud Run + Cloud SQL

## Contents

- [Project layout](#project-layout)
- [Local development](#local-development)
- [Login and lockout](#login-and-lockout)
- [Deploying to Google Cloud](#deploying-to-google-cloud)
  - [Custom domain](#custom-domain)
- [Secrets](#secrets)
- [Label printing](#label-printing)
- [Importing legacy Excel data](#importing-legacy-excel-data)
- [Developer guide](#developer-guide)
  - [Dropdown options](#dropdown-options)
  - [Adding an instrument type](#adding-an-instrument-type)
  - [Adding fields to an instrument type](#adding-fields-to-an-instrument-type)

## Project layout

| Path | Contents |
|---|---|
| `viteccalibrations/` | Django project: `urls.py` and settings (`base`, `development`, `production`) |
| `accounts/` | Login and logout |
| `vitec/` | The main app: models, forms, views, templates, PDF generation |
| `vitec/management/commands/` | `import_legacy_data` command |
| `label_listener/` | Windows program that feeds ZebraDesigner (built and installed separately) |
| `static/` | CSS, JavaScript, Bootstrap, images |
| `db_cleaning/` | Legacy Excel cleaning pipeline. **Local only, gitignored** (contains customer data) |

Instruments use Django multi-table inheritance: `Instrument` holds the shared fields, and each
type (`Pipette`, `RPM`, `Temperature`, `Microscope`, `Timer`, `ThermoRPM`, `Balance`, `PHMeter`,
`Airflow`, `Refrigeration`, `Other`) is a child model with its own fields.

## Local development

### Prerequisites

- Python 3.13 (the version the production image uses)
- PostgreSQL running locally (for example `brew install postgresql@17`)

### First-time setup

```bash
python3.13 -m venv venv.nosync
ln -s venv.nosync venv
source venv/bin/activate
pip install -r requirements.txt
```

If the project folder syncs to iCloud (for example on the Desktop), a venv named
`*.nosync` keeps iCloud from syncing it. Otherwise iCloud can make conflicting copies of
installed files such as `0001_initial 2.py`, which break Django. The `venv` link keeps the
usual commands working. Outside iCloud, a plain `python3.13 -m venv venv` is fine.

Create these three files in the project root. All are gitignored; never commit them.

**`.env`**
```
DJANGO_SETTINGS_MODULE=viteccalibrations.settings.development
SECRET_KEY=<any long random string>
PGSERVICEFILE=.pg_service.conf
PGPASSFILE=.vitec_pgpass
```

**`.pg_service.conf`**
```
[vitec_service]
host=localhost
user=<your-postgres-user>
dbname=vitec_calibrations
port=5432
```

**`.vitec_pgpass`** (then run `chmod 600 .vitec_pgpass`)
```
localhost:5432:vitec_calibrations:<your-postgres-user>:<your-postgres-password>
```

Create the database and tables, plus a login:

```bash
createdb vitec_calibrations
python manage.py migrate
python manage.py createsuperuser
```

### Running the app

```bash
source venv/bin/activate
python manage.py runserver
```

Open <http://127.0.0.1:8000/login/>. After signing in, the app lives under `/vitec/`.

### Database migrations

After changing a model:

```bash
python manage.py makemigrations
python manage.py migrate
```

Commit the generated migration files. Production needs them applied too (see
[Running migrations](#running-migrations)).

## Login and lockout

- **Every page requires login.** Django's `LoginRequiredMiddleware` (in
  `settings/base.py`) sends logged-out visitors to `/login/` and returns them to the page
  they asked for after signing in. New views are protected automatically, with no check
  needed in the view. To make a view public, decorate it with
  `@login_not_required` (from `django.contrib.auth.decorators`). Only the login, logout
  and `label_data` views do this. `label_data` is called by the Zebra label listener with a
  label token (see [Label printing](#label-printing)) and returns a JSON 401, not a redirect,
  when neither a login nor a valid token is present.
- **Lockout.** [django-axes](https://django-axes.readthedocs.io/) locks a username for
  10 minutes after 10 failed attempts. A successful login resets the count. To unlock
  someone early, connect to the database (see
  [Importing legacy Excel data](#importing-legacy-excel-data), steps 3 and 4) and run:
  ```bash
  python manage.py axes_reset_username <username>
  ```

## Deploying to Google Cloud

The app runs on **Cloud Run** (service `vitec-app`) and uses the **Cloud SQL** Postgres
instance `vitec-admin-database`, in project `vitec-calibrations-admin`, region `us-central1`.
Before the first deploy from a machine, complete [Secrets](#secrets).

### Deploying a new version

```bash
gcloud auth login
gcloud config set project vitec-calibrations-admin

gcloud builds submit --tag gcr.io/vitec-calibrations-admin/vitec-app

gcloud run deploy vitec-app \
  --image gcr.io/vitec-calibrations-admin/vitec-app \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --add-cloudsql-instances vitec-calibrations-admin:us-central1:vitec-admin-database \
  --update-env-vars DJANGO_SETTINGS_MODULE=viteccalibrations.settings.production \
  --update-secrets DB_PASSWORD=vitec-db-password:latest,SECRET_KEY=vitec-django-secret-key:latest
```

`.gcloudignore` keeps everything in `.gitignore` (secrets, `venv/`, `db_cleaning/`) out of the
uploaded build. Use `--update-env-vars`, not `--set-env-vars`: `--set-env-vars` deletes every
other variable on the service, including `SECRET_KEY`.

### Custom domain

The site answers on `admin.viteccalibrations.com` and on its `run.app` address. The
hostnames come from the `ALLOWED_HOSTS` setting in `production.py`; to change them
without a code change, set an `ALLOWED_HOSTS` env var (comma-separated) on the service.

The domain was set up in December 2026 with the steps below. They don't need to be
repeated; they're here for adding another subdomain or moving DNS hosts. The two DNS
records (the `google-site-verification` TXT on the root domain and the `admin` CNAME)
must stay in place: Google rechecks the TXT record, and the CNAME is what routes the
traffic.

**Label printing:** the label listener accepts requests from both addresses from version
2.0 on (see [Label printing](#label-printing)). PCs still running version 1.0 only accept
the `run.app` address, so print from there until they're upgraded.

1. Verify the domain with Google: `gcloud domains verify viteccalibrations.com`. This opens
   Search Console. Add the TXT record it shows in the domain's DNS (Hostinger), then click Verify.
2. Map the subdomain to the service:
   ```bash
   gcloud beta run domain-mappings create --service vitec-app \
     --domain admin.viteccalibrations.com --region us-central1
   ```
3. In Hostinger DNS, add a `CNAME` record: name `admin`, target `ghs.googlehosted.com`.
   Google issues the HTTPS certificate automatically. This can take up to about an hour,
   and you can check on it with:
   ```bash
   gcloud beta run domain-mappings describe --domain admin.viteccalibrations.com --region us-central1
   ```

### Running migrations

Migrations run as the Cloud Run job `vitec-migrate`. After each deploy that includes new
migration files, point the job at the new image and run it:

```bash
gcloud run jobs update vitec-migrate \
  --image gcr.io/vitec-calibrations-admin/vitec-app \
  --region us-central1 \
  --update-secrets DB_PASSWORD=vitec-db-password:latest,SECRET_KEY=vitec-django-secret-key:latest

gcloud beta run jobs execute vitec-migrate --region us-central1 --wait
```

<details>
<summary>Creating the migrate job (one-time, already done)</summary>

```bash
gcloud beta run jobs create vitec-migrate \
  --image gcr.io/vitec-calibrations-admin/vitec-app \
  --region us-central1 \
  --command "python" \
  --args "manage.py","migrate" \
  --set-cloudsql-instances vitec-calibrations-admin:us-central1:vitec-admin-database \
  --set-env-vars DJANGO_SETTINGS_MODULE=viteccalibrations.settings.production \
  --set-secrets DB_PASSWORD=vitec-db-password:latest,SECRET_KEY=vitec-django-secret-key:latest
```
</details>

## Secrets

No credentials are stored in this repository.

| Secret | Local development | Production |
|---|---|---|
| Django `SECRET_KEY` | `.env` | Secret Manager secret `vitec-django-secret-key`, passed to the app as `SECRET_KEY` |
| Database password | `.vitec_pgpass` | Secret Manager secret `vitec-db-password`, passed to the app as `DB_PASSWORD` |
| `postgres` superuser password | n/a | Secret Manager secret `vitec-postgres-password` (not used by the app) |

The production database user is set in `viteccalibrations/settings/production.py`. The
settings refuse to start if `DB_PASSWORD` is missing.

The database has no authorized networks and only accepts encrypted connections. Connect
only through Cloud Run's built-in connection or `cloud-sql-proxy`, which signs in with
your Google account. See [Importing legacy Excel data](#importing-legacy-excel-data),
step 3.

Both secrets can be read by the two service accounts that need them:
`cloud-run-sql-access@vitec-calibrations-admin.iam.gserviceaccount.com` (the `vitec-app`
service) and `366708568649-compute@developer.gserviceaccount.com` (the `vitec-migrate` job).
A new secret needs the same access:

```bash
gcloud secrets add-iam-policy-binding <SECRET> --project=vitec-calibrations-admin \
  --member=serviceAccount:<SERVICE_ACCOUNT> --role=roles/secretmanager.secretAccessor
```

### Changing the database password

The running revision reads the secret only when it starts. Between steps 2 and 3 the live
site keeps the old password and cannot connect, so run these together:

```bash
# 1. Store the new password (type it, press Enter, then Ctrl+D)
gcloud secrets versions add vitec-db-password --data-file=- --project=vitec-calibrations-admin

# 2. Set the same password on the database user named in production.py
gcloud sql users set-password <DB_USER> --instance=vitec-admin-database \
  --project=vitec-calibrations-admin \
  --password="$(gcloud secrets versions access latest --secret=vitec-db-password --project=vitec-calibrations-admin)"

# 3. Start new revisions so they read the new secret version (no rebuild needed)
gcloud run services update vitec-app --region us-central1 \
  --update-secrets DB_PASSWORD=vitec-db-password:latest
```

Migrate job executions read the latest version automatically.

To change `SECRET_KEY` (this logs everyone out), add a new version to
`vitec-django-secret-key` and run step 3 again.

## Label printing

**Send Printer Data** on a service order works with the **label listener**, a small
Windows program on the PC with the Zebra printer:
1. The page sends the service order number to the listener.
2. The listener fetches the instruments from `/vitec/label-data/<so>/`, using that PC's
   **label token**.
3. It writes the CSV that the ZebraDesigner template prints from.

Create tokens in `/admin/` under **Label tokens**: one per PC, shown once, and revoked by
unticking Active. How it works, installing it on Windows, building it, and troubleshooting
are covered in [label_listener/README.md](label_listener/README.md).

## Importing legacy Excel data

The old single-sheet Excel database is cleaned by the pipeline in `db_cleaning/` (local only;
see `db_cleaning/README.md`) and loaded by a management command:

```bash
python manage.py import_legacy_data --dry-run   # validates everything, saves nothing
python manage.py import_legacy_data             # imports in one transaction (all or nothing)
```

- **Existing institutions:** matched on name and contact, and reused.
- **Instrument IDs already in the database:** the import stops before saving anything.
  Use `--skip-existing` to import only the new IDs.

### Local

```bash
venv/bin/python db_cleaning/scripts/run_pipeline.py   # only if the Excel file or decisions changed
python manage.py migrate
python manage.py import_legacy_data --dry-run
python manage.py import_legacy_data
```

### Production

1. **Deploy and migrate.** Follow [Deploying a new version](#deploying-a-new-version) and
   [Running migrations](#running-migrations).
2. **Back up the database.**
   ```bash
   gcloud sql backups create --instance=vitec-admin-database --project=vitec-calibrations-admin
   ```
3. **Connect from your machine.** Run this in a separate terminal and leave it running:
   ```bash
   gcloud auth application-default login
   sudo mkdir -p /cloudsql && sudo chown $USER /cloudsql
   cloud-sql-proxy --unix-socket /cloudsql vitec-calibrations-admin:us-central1:vitec-admin-database
   ```
4. **Import with production settings.** Do a dry run first, and check the `Database :` line
   it prints:
   ```bash
   export DJANGO_SETTINGS_MODULE=viteccalibrations.settings.production
   export DB_PASSWORD="$(gcloud secrets versions access latest --secret=vitec-db-password --project=vitec-calibrations-admin)"
   python manage.py import_legacy_data --dry-run
   python manage.py import_legacy_data
   unset DB_PASSWORD DJANGO_SETTINGS_MODULE
   ```
5. **Stop the proxy** with Ctrl+C. To undo the import, restore the backup:
   ```bash
   gcloud sql backups list --instance=vitec-admin-database --project=vitec-calibrations-admin
   gcloud sql backups restore <BACKUP_ID> --restore-instance=vitec-admin-database --project=vitec-calibrations-admin
   ```

## Developer guide

### Dropdown options

| Dropdown | Where it lives | Who can change it |
|---|---|---|
| Instrument Type, Unit Type, PASS/FAIL | `INSTRUMENT_TYPES`, `UNIT_TYPES`, `EVALUATION_TYPES` in `vitec/models.py` | Developers (they are tied to code) |
| Subtypes (Pipette Type, RPM Type, ...) | Database table `DropdownOption` | Anyone logged in, with the **+** button next to the dropdown |

- **Storing subtypes.** They're stored in the database, so they survive deploys and every
  Cloud Run instance sees the same list. The view `add_dropdown_option_view` only accepts
  the subtype lists, trims spaces, and refuses an option that's already in that list
  (whatever its capitalization). It also records who added each option.
- **Fixing or removing an option.** Use `/admin/` → **Dropdown options**. An option that
  instruments already use can't be renamed or deleted there, because those instruments
  would lose their value in the dropdown. Each option shows how many instruments use it.
- **Where the lists came from.** Migration `0038_seed_dropdown_options` copied the lists
  from the old `data/types.json` file, plus any subtype already saved on an instrument.

### Adding an instrument type

Spell the instrument type string (for example `"Other"`) exactly the same everywhere.
`Other` is a minimal example of a type with no measured values.

**Every new type**

| File | Change |
|---|---|
| `vitec/models.py` | Add a model that inherits from `Instrument` (e.g. `class Other(Instrument)`), with a `<name>_type` field for the subtype dropdown |
| Migrations | Run `makemigrations` and `migrate` locally. Production needs the migrate job after deploying (see [Running migrations](#running-migrations)) |
| `vitec/admin.py` | Register the model |
| `vitec/models.py` (dropdowns) | Add the type to `INSTRUMENT_TYPES` and `INSTRUMENT_MODELS`. If it has a subtype dropdown, add a `<name>_types` entry to `DropdownOption.ListKey` and the type to `SUBTYPE_LISTS`, then run `makemigrations`. Add the starting options with the **+** button or in the admin |
| `vitec/forms.py` | Add a form class for the type |
| `vitec/views.py` | Add the form to the context in `add_instrument` and `add_instrument_service_order`. Add a branch in `service_order` that casts instruments to the new model |
| `vitec/helper.py` | Add a branch for the type in `find_instrument_type`, `edit_instrument_post` and `edit_instrument_get` |
| `vitec/templates/instrument-type-fields.html` | Add `<div id="<name>-fields" class="fields">` with the type's inputs. The dropdown's `data-dropdown-key` and `{% for %}` loop use the `ListKey` value (e.g. `other_types`) |
| `static/js/customAddInstrument.js` | Add `'<Type>': '<name>-fields'` to `typeFieldIds` |
| `vitec/so_pdf_generation.py` | Add a list for the type and the code that builds its table |

**If the type has measured values**

| File | Change |
|---|---|
| `vitec/forms.py` | Add a `<Name>ValueForm` class |
| `vitec/views.py` | Add a branch in `update_instrument_values`. Types without one get an error response |
| `vitec/templates/service-order.html` | Add the value fields to the modal |
| `static/js/customAddServiceOrder.js` | Add the field handling and an entry in `instrumentHandlers` (array fields) |

**If the type has no measured values**

| File | Change |
|---|---|
| `vitec/templates/service-order.html` | Add the type to the `{% if %}` that hides the OPEN (values) button, next to `"Pipette"`, `"Microscope"` and `"Other"` |

### Adding fields to an instrument type

| File | Change |
|---|---|
| `vitec/models.py` | Add the field to the model, then create and apply a migration |
| `vitec/forms.py` | Add the field to the type's form class |
| `vitec/templates/instrument-type-fields.html` | Add the input to the type's fields `div` |

**Array fields** (several values stored in one field)

| File | Change |
|---|---|
| `static/js/customAddInstrument.js` | Add the inputs and the code that combines them |
| `vitec/helper.py` | Call the parser in `find_instrument_type`. Add the array to the context in `edit_instrument_post` and `edit_instrument_get` |

**Value fields** (filled in on a service order)

| File | Change |
|---|---|
| `vitec/forms.py` | Add the field to the type's `ValueForm` |
| `vitec/templates/service-order.html` | Add the input to the modal |
| `static/js/customAddServiceOrder.js` | For array fields, add the combining code and the toggle button |
