from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import html2plaintext

YEAR = 365.25


def days(years=0, months=0, extra_days=0):
    return int(years * 365.25 + months * 30.4375 + extra_days)


@tagged('post_install', '-at_install')
class TestLabAgeRanges(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        service = cls.env['product.product'].create({'name': 'AR Service', 'type': 'service'})
        cls.test = cls.env['acs.lab.test'].create({'name': 'AR Test', 'product_id': service.id})
        # no test_id: the base module insists a parameter of a test has a detail line at creation
        cls.criteria = cls.env['lab.test.critearea'].create({
            'name': 'AR Parameter', 'result_value_type': 'quantitative',
        })

    def _line(self, age_range=None, age_type='year', gender='both', normal_range='1-2', criteria=None, **extra):
        vals = dict(test_critearea_id=(criteria or self.criteria).id, age_type=age_type,
                    gender=gender, normal_range=normal_range, **extra)
        if age_range is not None:
            vals['age_range'] = age_range
        return self.env['lab.test.range.line'].create(vals)

    def _new_criteria(self, name='AR Extra'):
        return self.env['lab.test.critearea'].create({
            'name': name, 'result_value_type': 'quantitative'})

    def _range(self, criteria, age_days, gender='male'):
        # normal_range is an HTML field in this system (mp_hms_laboratory_enhancements)
        result = self.env['patient.laboratory.test'].acs_get_normal_range(criteria, age_days, gender)
        return html2plaintext(str(result)).strip()

    # ---- entering a range ------------------------------------------------

    def test_range_is_saved_and_read_back(self):
        line = self._line('1-14')
        self.assertEqual((line.age_from, line.age, line.age_open_ended), (1, 14, False))
        line.invalidate_recordset()
        self.assertEqual(line.age_range, '1-14')

    def test_range_entry_variants(self):
        for text, expected in (
            (' 1 - 14 ', (1, 14, False)),
            ('2\u201318', (2, 18, False)),
            ('0-28', (0, 28, False)),
            ('65+', (65, 65, True)),
            (' 18 + ', (18, 18, True)),
            ('5', (0, 5, False)),
        ):
            line = self._line(text)
            self.assertEqual((line.age_from, line.age, line.age_open_ended), expected, text)

    def test_readback_formats(self):
        self.assertEqual(self._line('65+').age_range, '65+')
        self.assertEqual(self._line('5').age_range, '0-5')

    def test_default_line_still_works(self):
        line = self.env['lab.test.range.line'].create({
            'test_critearea_id': self.criteria.id, 'normal_range': '1-2'})
        self.assertEqual((line.age_from, line.age, line.age_type), (0, 1, 'year'))
        self.assertEqual(line.age_range, '0-1')

    def test_invalid_entries_are_refused(self):
        for text in ('abc', '14-1', '-5', '1-2-3', '', '1.5-3', '5-', '+5'):
            with self.assertRaises(ValidationError, msg=repr(text)):
                self._line(text)

    def test_error_message_explains_the_format(self):
        with self.assertRaises(ValidationError) as cm:
            self._line('abc')
        self.assertIn('1-14', str(cm.exception))

    def test_saving_through_the_parameter_record(self):
        criteria = self.env['lab.test.critearea'].create({
            'name': 'Through Parent', 'test_id': self.test.id, 'result_value_type': 'quantitative',
            'range_line_ids': [(0, 0, {'age_range': '1-14', 'age_type': 'year', 'normal_range': '5-10'})],
        })
        self.assertEqual(criteria.range_line_ids.age_range, '1-14')
        criteria.write({'range_line_ids': [(0, 0, {'age_range': '15-120', 'age_type': 'year', 'normal_range': '4-9'})]})
        self.assertEqual(sorted(criteria.range_line_ids.mapped('age_range')), ['1-14', '15-120'])

    def test_editing_an_existing_range(self):
        line = self._line('1-14')
        line.age_range = '2-18'
        self.assertEqual((line.age_from, line.age), (2, 18))

    def test_base_age_validation_is_kept(self):
        criteria = self._new_criteria('Zero Age')
        with self.assertRaises(UserError):
            criteria.write({'range_line_ids': [(0, 0, {'age': 0, 'normal_range': '1-2'})]})

    def test_constraint_on_direct_values(self):
        with self.assertRaises(ValidationError):
            self._line(age_from=20, age=10)

    # ---- choosing the range for a patient --------------------------------

    def test_bracket_selection(self):
        criteria = self._new_criteria('Brackets')
        self._line('0-1', criteria=criteria, normal_range='infant')
        self._line('2-14', criteria=criteria, normal_range='child')
        self._line('15+', criteria=criteria, normal_range='adult')
        for age_days, expected in (
            (10, 'infant'),
            (days(1, 6), 'infant'),          # 1 year 6 months is still within "0-1" years
            (days(2), 'child'),
            (days(5), 'child'),
            (days(14, 11), 'child'),         # whole 14th year is included
            (days(15), 'adult'),
            (days(80), 'adult'),
        ):
            self.assertEqual(self._range(criteria, age_days), expected, age_days)

    def test_bracket_boundaries_between_adjacent_years(self):
        criteria = self._new_criteria('Edges')
        self._line('1-14', criteria=criteria, normal_range='child')
        self._line('15-18', criteria=criteria, normal_range='teen')
        self.assertEqual(self._range(criteria, days(14, 11, 28)), 'child')
        self.assertEqual(self._range(criteria, days(15, 0, 2)), 'teen')

    def test_gender_specific_line_beats_both(self):
        criteria = self._new_criteria('Gender')
        self._line('15-60', criteria=criteria, gender='both', normal_range='both')
        self._line('15-60', criteria=criteria, gender='male', normal_range='male')
        self._line('15-60', criteria=criteria, gender='female', normal_range='female')
        self.assertEqual(self._range(criteria, days(30), 'male'), 'male')
        self.assertEqual(self._range(criteria, days(30), 'female'), 'female')

    def test_narrowest_bracket_wins_when_overlapping(self):
        criteria = self._new_criteria('Overlap')
        self._line('0-100', criteria=criteria, normal_range='wide')
        self._line('20-30', criteria=criteria, normal_range='narrow')
        self.assertEqual(self._range(criteria, days(25)), 'narrow')
        self.assertEqual(self._range(criteria, days(50)), 'wide')

    def test_age_in_a_gap_uses_the_nearest_bracket(self):
        criteria = self._new_criteria('Gap')
        self._line('1-14', criteria=criteria, normal_range='child')
        self._line('40-60', criteria=criteria, normal_range='older')
        self.assertEqual(self._range(criteria, days(20)), 'child')
        self.assertEqual(self._range(criteria, days(35)), 'older')
        self.assertEqual(self._range(criteria, days(90)), 'older')
        self.assertEqual(self._range(criteria, 30), 'child')

    def test_mixed_units(self):
        criteria = self._new_criteria('Units')
        self._line('0-28', age_type='day', criteria=criteria, normal_range='neonate')
        self._line('1-11', age_type='month', criteria=criteria, normal_range='infant')
        self._line('1-17', age_type='year', criteria=criteria, normal_range='child')
        self.assertEqual(self._range(criteria, 10), 'neonate')
        self.assertEqual(self._range(criteria, 100), 'infant')
        self.assertEqual(self._range(criteria, days(5)), 'child')

    def test_existing_single_number_lines_behave_as_before(self):
        # old data: only "age" and "age_type", no lower bound
        criteria = self._new_criteria('Legacy')
        self.env['lab.test.range.line'].create([
            {'test_critearea_id': criteria.id, 'age': 28, 'age_type': 'day', 'normal_range': 'neonate'},
            {'test_critearea_id': criteria.id, 'age': 12, 'age_type': 'month', 'normal_range': 'infant'},
            {'test_critearea_id': criteria.id, 'age': 18, 'age_type': 'year', 'normal_range': 'young'},
        ])
        self.assertEqual(self._range(criteria, 10), 'neonate')
        self.assertEqual(self._range(criteria, 100), 'infant')
        self.assertEqual(self._range(criteria, days(10)), 'young')
        self.assertEqual(self._range(criteria, days(30)), 'young')

    def test_single_legacy_line_applies_to_every_age(self):
        criteria = self._new_criteria('Single')
        self.env['lab.test.range.line'].create({
            'test_critearea_id': criteria.id, 'age': 1, 'age_type': 'year', 'normal_range': '0-21'})
        for age_days in (0, days(1), days(40), days(95)):
            self.assertEqual(self._range(criteria, age_days), '0-21')

    def test_no_lines_falls_back(self):
        self.assertEqual(self._range(self._new_criteria('Empty'), 100), '0-0')

    def test_form_view_uses_the_range_column(self):
        arch = self.env['acs.lab.test'].get_view(self.env.ref('acs_laboratory.hms_test_view').id)['arch']
        self.assertIn('name="age_range"', arch)
        self.assertNotIn('name="age"', arch)
