"""Move the subtype dropdown lists from data/types.json into DropdownOption.

SEED is a frozen copy of the lists in data/types.json at the time of this
migration, so the migration doesn't depend on that file. After seeding, any
subtype already saved on an instrument but missing from its list is added too
(e.g. options added with the + button on a running server, which were only
written to that container's copy of types.json).
"""
from django.db import migrations

SEED = {   'pipette_types': [   'Single Channel',
                         'Fixed Single Channel',
                         'Multi 6 Channel',
                         'Multi 8 Channel',
                         'Multi 12 Channel',
                         'Repeater',
                         'Electronic Single Channel',
                         'Multi 4 Channel',
                         'Multi 7 Channel',
                         'Multi 16 Channel',
                         'Multi Channel',
                         'Fixed Multi 8 Channel',
                         'Electronic Multi 8 Channel',
                         'Electronic Multi 12 Channel',
                         'Electronic Multi 16 Channel',
                         'Bottle Dispenser',
                         'Pipette Controller',
                         'Glass Pipette',
                         'Diluter',
                         'Unknown'],
    'rpm_types': [   'Centrifuge',
                     'Vortex Spinner',
                     'Mini-Centrifuge',
                     'Microcentrifuge',
                     'Microplate Centrifuge',
                     'Rocker',
                     'Rotator',
                     'Shaker',
                     'Stirrer',
                     'Homogenizer',
                     'Tachometer'],
    'temperature_types': [   'Digital Thermometer',
                             'Glass Thermometer',
                             'DTH',
                             'Surface Thermometer',
                             'Infrared Thermometer',
                             'Incubator',
                             'Water Bath',
                             'Dry Bath/Heat Block',
                             'Thermal Cycler',
                             'Hybridizer',
                             'Slide Warmer',
                             'Hot Plate',
                             'Oven',
                             'Evaporator'],
    'microscope_types': ['Compound', 'Stereo', 'Electron', 'Inverted', 'Unknown'],
    'timer_types': ['Digital', 'Single Line', '2 Line', '3 Line', '4 Line', 'Stopwatch'],
    'thermoRPM_types': [   'Refrigerated Centrifuge',
                           'Incubating Centrifuge',
                           'Thermomixer',
                           'Heated Shaker',
                           'Hot Plate Stirrer'],
    'balance_types': ['Balance', 'Analytical Balance', 'Top Loader Balance', 'Scale'],
    'airflow_types': [   'Biosafety Cabinet',
                         'Fume Hood',
                         'PCR Work Station',
                         'Grossing Station',
                         'Laminar Flow Cabinet',
                         'Exhaust Canopy',
                         'Exhaust System',
                         'Other'],
    'refrigeration_types': [   'Refrigerator',
                               'Freezer',
                               'Refrigerator/Freezer',
                               'Ultra Low Freezer',
                               'Walk-In Refrigerator'],
    'other_types': [   'Analyzer',
                       'Coverslipper',
                       'Embedding Center',
                       'Glassware',
                       'Imaging System',
                       'Inoculator',
                       'Microscope Light Source',
                       'Nucleic Acid Extractor',
                       'Power Adapter',
                       'Safety Shower/Eye Wash',
                       'Slide Processor',
                       'Slide Stainer',
                       'Slide/Cassette Printer',
                       'Tissue Processor',
                       'Ultrasonic Cleaner',
                       'Vacuum Pump',
                       'Wax Trimmer']}

# list_key -> (model, subtype field)
SUBTYPE_FIELDS = {
    "pipette_types": ("Pipette", "pipette_type"),
    "rpm_types": ("RPM", "rpm_type"),
    "temperature_types": ("Temperature", "temperature_type"),
    "microscope_types": ("Microscope", "microscope_type"),
    "timer_types": ("Timer", "timer_type"),
    "thermoRPM_types": ("ThermoRPM", "thermoRPM_type"),
    "balance_types": ("Balance", "balance_type"),
    "airflow_types": ("Airflow", "airflow_type"),
    "refrigeration_types": ("Refrigeration", "refrigeration_type"),
    "other_types": ("Other", "other_type"),
}


def seed_options(apps, schema_editor):
    DropdownOption = apps.get_model("vitec", "DropdownOption")
    rows = []
    for key, (model_name, field) in SUBTYPE_FIELDS.items():
        seen = set()
        values = list(SEED[key])
        in_use = apps.get_model("vitec", model_name).objects.values_list(field, flat=True).distinct()
        values += sorted(v for v in in_use if v and v.strip())
        for value in values:
            value = " ".join(value.split())[:100]
            if value and value.lower() not in seen:
                seen.add(value.lower())
                rows.append(DropdownOption(list_key=key, value=value))
    DropdownOption.objects.bulk_create(rows)


def unseed_options(apps, schema_editor):
    apps.get_model("vitec", "DropdownOption").objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("vitec", "0037_dropdownoption"),
    ]

    operations = [
        migrations.RunPython(seed_options, unseed_options),
    ]
