{
    'name': 'MP Lab Age Ranges',
    'version': '19.0.1.0.0',
    'category': 'Medical',
    'summary': 'Configurable age range brackets (e.g. 1-14) for laboratory test reference ranges',
    'description': """
Lab Test Age Ranges
===================
On a lab test parameter (Laboratory > Configuration > Lab Tests > Parameters),
the Age column of the Test Details lines now takes an age bracket instead of a
single whole number:

* ``1-14``  from age 1 up to and including age 14
* ``65+``   age 65 and over, with no upper limit
* ``5``     a single number keeps its old meaning: up to age 5 (same as ``0-5``)

The unit is the line's Age Type (day, month or year), and the upper age includes
that whole unit, so ``1-14`` years covers a patient who is 14 years 11 months.

When a result is created, the line whose bracket contains the patient's age is
used. If brackets overlap, the narrowest wins and a gender-specific line beats a
"Both" line. If no bracket contains the age, the nearest bracket is used.
Existing single-number lines keep working unchanged.
""",
    'author': 'MobiPine Limited',
    'website': 'https://mobipine.com',
    'depends': ['acs_laboratory'],
    'data': [
        'views/laboratory_test_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
