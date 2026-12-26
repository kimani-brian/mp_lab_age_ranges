from odoo import models


class PatientLabTest(models.Model):
    _inherit = 'patient.laboratory.test'

    def acs_get_normal_range(self, critearea_line, patient_age_days, gender):
        lines = critearea_line.range_line_ids
        usable = lines.filtered(lambda l: l.gender in ('both', gender)) or lines
        if not usable:
            return '0-0'

        containing = usable.filtered(lambda l: l.age_from_days <= patient_age_days <= l.age_to_days)
        if containing:
            # narrowest bracket first; at equal width a gender-specific line beats "Both"
            selected = containing.sorted(
                key=lambda l: (l.age_to_days - l.age_from_days, l.gender == 'both', l.id))[0]
        else:
            # no bracket contains the age: nearest one, the older bracket on a tie
            def distance(line):
                if patient_age_days < line.age_from_days:
                    return line.age_from_days - patient_age_days
                return patient_age_days - line.age_to_days
            selected = usable.sorted(key=lambda l: (distance(l), -l.age_to_days, l.id))[0]
        return selected.normal_range
