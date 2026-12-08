"""Load the cleaned legacy Excel data into the database.

    python manage.py import_legacy_data --dry-run      # validate everything, save nothing
    python manage.py import_legacy_data                # import for real

Reads the CSVs written by the db_cleaning pipeline (see db_cleaning/README.md):
    institutions.csv, instrument_institution_map.csv, instrument_fields.csv
Every subtype must already be a dropdown option (DropdownOption), unless
--add-missing-options is given, which adds the missing ones in the same transaction.

Behaviour:
  - Everything runs in one transaction: any error rolls back the whole import.
    --dry-run does the full import (so database constraints are checked too)
    and then rolls it back.
  - Institutions are matched on (name, contact). Ones already in the database
    are reused, not changed.
  - Instrument IDs already in the database stop the import before anything is
    written, unless --skip-existing is given (then those rows are skipped and
    the existing instruments are left untouched).
  - Each instrument is validated with full_clean() before it is saved.
"""
import csv
from collections import Counter
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from vitec.models import (INSTRUMENT_MODELS as CHILD_MODELS, INSTRUMENT_TYPES, SUBTYPE_LISTS,
                          Balance, DropdownOption, Institution, Instrument, Pipette)
INSTITUTION_FIELDS = ["name", "department", "contact", "address", "phone_number", "email"]


class DryRunRollback(Exception):
    pass


def read_csv(path):
    if not path.exists():
        raise CommandError(f"Missing {path}. Run the db_cleaning pipeline first.")
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


class Command(BaseCommand):
    help = "Import the cleaned legacy Excel data (institutions + instruments)."

    def add_arguments(self, parser):
        parser.add_argument("--data-dir", default=str(Path(settings.BASE_DIR) / "db_cleaning" / "cleaned_data"),
                            help="Folder with the pipeline's CSVs (default: db_cleaning/cleaned_data)")
        parser.add_argument("--dry-run", action="store_true",
                            help="Run the whole import, then roll it back.")
        parser.add_argument("--skip-existing", action="store_true",
                            help="Skip instruments whose ID is already in the database.")
        parser.add_argument("--add-missing-options", action="store_true",
                            help="Add subtypes that aren't dropdown options yet as new options "
                                 "(instead of stopping).")

    def handle(self, *args, data_dir, dry_run, skip_existing, add_missing_options, **options):
        data_dir = Path(data_dir)
        institutions = read_csv(data_dir / "institutions.csv")
        links = {r["instrument_id"]: r["institution_id"] for r in read_csv(data_dir / "instrument_institution_map.csv")}
        instruments = read_csv(data_dir / "instrument_fields.csv")

        connection.ensure_connection()
        info = connection.connection.info   # what we're actually connected to
        self.stdout.write(f"Database : {info.dbname} on {info.host}")
        self.stdout.write(f"Mode     : {'DRY RUN (nothing will be saved)' if dry_run else 'IMPORT'}")
        self.stdout.write(f"Before   : {Institution.objects.count()} institutions, {Instrument.objects.count()} instruments")

        missing_options = self.check_inputs(institutions, links, instruments, add_missing_options)

        existing = set(Instrument.objects.filter(id__in=[i["instrument_id"] for i in instruments])
                       .values_list("id", flat=True))
        if existing and not skip_existing:
            sample = ", ".join(sorted(existing)[:15])
            raise CommandError(f"{len(existing)} instrument IDs already exist in the database "
                               f"(e.g. {sample}). Nothing was imported. Use --skip-existing to skip them.")

        try:
            with transaction.atomic():
                if missing_options:
                    DropdownOption.objects.bulk_create(
                        DropdownOption(list_key=key, value=value) for key, value in missing_options)
                    self.stdout.write(f"Dropdown options added: {len(missing_options)}")
                    for key, value in missing_options:
                        self.stdout.write(f"    {key}: {value}")
                inst_by_pipeline_id, created, reused = self.import_institutions(institutions)
                per_type, skipped = self.import_instruments(instruments, links, inst_by_pipeline_id, existing)
                self.stdout.write(f"Institutions: {created} created, {reused} already existed")
                self.stdout.write(f"Instruments : {sum(per_type.values())} created, {skipped} skipped (ID already existed)")
                for itype, n in per_type.most_common():
                    self.stdout.write(f"    {n:5}  {itype}")
                self.stdout.write(f"After    : {Institution.objects.count()} institutions, {Instrument.objects.count()} instruments")
                if dry_run:
                    raise DryRunRollback
        except DryRunRollback:
            self.stdout.write(self.style.WARNING("Dry run: everything validated and was rolled back. Nothing saved."))
            return
        self.stdout.write(self.style.SUCCESS("Import complete."))

    def check_inputs(self, institutions, links, instruments, add_missing_options):
        """Fail before touching the database if the CSVs don't fit together.

        Returns the (list_key, value) dropdown options to create when
        add_missing_options is set.
        """
        problems = []
        pipeline_ids = {r["institution_id"] for r in institutions}
        pairs = Counter((r["name"], r["contact"]) for r in institutions)
        problems += [f"duplicate institution {p}" for p, n in pairs.items() if n > 1]
        ids = Counter(r["instrument_id"] for r in instruments)
        problems += [f"duplicate instrument ID {i!r}" for i, n in ids.items() if n > 1]
        options = {}  # list_key -> {lowercase value: stored value}
        for key, value in DropdownOption.objects.values_list("list_key", "value"):
            options.setdefault(key, {})[value.lower()] = value
        missing = {}
        for r in instruments:
            itype, subtype = r["instrument_type"], r["subtype"]
            if itype not in CHILD_MODELS or itype not in INSTRUMENT_TYPES:
                problems.append(f"{r['instrument_id']}: unknown instrument type {itype!r}")
                continue
            if itype not in SUBTYPE_LISTS:
                continue
            key = SUBTYPE_LISTS[itype][0]
            stored = options.get(key, {}).get(subtype.lower())
            if stored == subtype:
                continue
            if stored is not None:
                problems.append(f"{r['instrument_id']}: subtype {subtype!r} differs only in capitalization "
                                f"from the {key} option {stored!r}")
            elif not subtype.strip() or len(subtype) > 100:
                problems.append(f"{r['instrument_id']}: subtype {subtype!r} can't be a dropdown option")
            elif add_missing_options:
                missing.setdefault((key, subtype.lower()), (key, subtype))
            else:
                problems.append(f"{r['instrument_id']}: subtype {subtype!r} is not a {key} option "
                                f"(add it in the app, or rerun with --add-missing-options)")
            if links.get(r["instrument_id"]) not in pipeline_ids:
                problems.append(f"{r['instrument_id']}: no institution link")
        if problems:
            shown = "\n  ".join(problems[:25])
            raise CommandError(f"{len(problems)} problem(s) in the input files, nothing imported:\n  {shown}")
        return sorted(missing.values())

    def import_institutions(self, rows):
        by_pipeline_id, created, reused = {}, 0, 0
        for r in rows:
            values = {f: r[f] for f in INSTITUTION_FIELDS}
            inst = Institution.objects.filter(name=values["name"], contact=values["contact"]).first()
            if inst:
                reused += 1
            else:
                inst = Institution(**values)
                self.validate(inst, f"institution {values['name']!r} / {values['contact']!r}",
                              validate_unique=False)
                inst.save()
                created += 1
            by_pipeline_id[r["institution_id"]] = inst
        return by_pipeline_id, created, reused

    def import_instruments(self, rows, links, inst_by_pipeline_id, existing):
        per_type, skipped = Counter(), 0
        for r in rows:
            if r["instrument_id"] in existing:
                skipped += 1
                continue
            model = CHILD_MODELS[r["instrument_type"]]
            values = {"id": r["instrument_id"], "instrument_type": r["instrument_type"],
                      "make": r["make"], "notes": r["notes"],
                      "institution": inst_by_pipeline_id[links[r["instrument_id"]]]}
            if r["subtype_field"]:
                values[r["subtype_field"]] = r["subtype"]
            if r["model_field"]:
                values[r["model_field"]] = r["model"] or "N/A"
            if model is Pipette:
                values["volume"] = r["volume"]
            if model is Balance:
                values["unit_type"] = r["unit_type"]
            obj = model(**values)
            self.validate(obj, f"instrument {r['instrument_id']!r}", exclude=["institution", "instrument_ptr"],
                          validate_unique=False)
            # Insert both the instrument row and its child row without a
            # pre-check UPDATE (IDs were checked above).
            obj.save(force_insert=(Instrument,))
            per_type[r["instrument_type"]] += 1
        return per_type, skipped

    @staticmethod
    def validate(obj, label, **kwargs):
        try:
            obj.full_clean(**kwargs)
        except ValidationError as exc:
            raise CommandError(f"Invalid {label}: {exc.message_dict}. Nothing was imported.") from exc
