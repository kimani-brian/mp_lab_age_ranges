import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

UNIT_DAYS = {'day': 1.0, 'month': 30.4375, 'year': 365.25}
NO_UPPER_LIMIT_DAYS = 10 ** 9

RANGE_RE = re.compile(r'^\s*(\d+)\s*[-\u2013\u2014]\s*(\d+)\s*$')
OPEN_RE = re.compile(r'^\s*(\d+)\s*\+\s*$')
SINGLE_RE = re.compile(r'^\s*(\d+)\s*$')


def parse_age_range(text):
    """Return (age_from, age_to, open_ended) for '1-14', '65+' or '5'; raise ValidationError otherwise."""
    text = text or ''
    match = RANGE_RE.match(text)
    if match:
        return int(match.group(1)), int(match.group(2)), False
    match = OPEN_RE.match(text)
    if match:
        age_from = int(match.group(1))
        return age_from, max(age_from, 1), True
    match = SINGLE_RE.match(text)
    if match:
        return 0, int(match.group(1)), False
    raise ValidationError(_(
        "'%s' is not a valid age. Enter a range such as 1-14, an age and over such as 65+, "
        "or a single number for up to that age.", text.strip()))


class LabTestRangeLine(models.Model):
    _inherit = 'lab.test.range.line'

    age_from = fields.Integer(string='Age From', default=0)
    age_open_ended = fields.Boolean(string='No Upper Age Limit')
    age_range = fields.Char(
        string='Age', compute='_compute_age_range', inverse='_inverse_age_range',
        help="Age bracket in the unit of Age Type: 1-14 (1 up to 14), 65+ (65 and over), "
             "or a single number N for up to N.")
    age_from_days = fields.Integer(compute='_compute_age_bounds_days', store=True)
    age_to_days = fields.Integer(compute='_compute_age_bounds_days', store=True)

    @api.depends('age_from', 'age', 'age_open_ended')
    def _compute_age_range(self):
        for line in self:
            if line.age_open_ended:
                line.age_range = '%s+' % (line.age_from or 0)
            else:
                line.age_range = '%s-%s' % (line.age_from or 0, line.age or 0)

    def _inverse_age_range(self):
        for line in self:
            age_from, age_to, open_ended = parse_age_range(line.age_range)
            if not open_ended and age_from > age_to:
                raise ValidationError(_(
                    "The first age cannot be greater than the second age in '%s'.", line.age_range.strip()))
            line.write({'age_from': age_from, 'age': age_to, 'age_open_ended': open_ended})
        # show the normalised text (e.g. 5 -> 0-5) instead of what was typed
        self.invalidate_recordset(['age_range'])

    @api.depends('age_from', 'age', 'age_type', 'age_open_ended')
    def _compute_age_bounds_days(self):
        for line in self:
            unit = UNIT_DAYS.get(line.age_type or 'year', 365.25)
            line.age_from_days = int((line.age_from or 0) * unit)
            if line.age_open_ended:
                line.age_to_days = NO_UPPER_LIMIT_DAYS
            else:
                # the upper age includes the whole unit: 1-14 years runs to the day before the 15th birthday
                line.age_to_days = int(((line.age or 0) + 1) * unit) - 1

    @api.constrains('age_from', 'age', 'age_open_ended')
    def _check_age_bracket(self):
        for line in self:
            if (line.age_from or 0) < 0:
                raise ValidationError(_("The age cannot be negative."))
            if not line.age_open_ended and (line.age_from or 0) > (line.age or 0):
                raise ValidationError(_(
                    "The first age (%(first)s) cannot be greater than the second age (%(second)s).",
                    first=line.age_from, second=line.age))
