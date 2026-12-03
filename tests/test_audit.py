import contextlib
import doctest
import importlib
import io
import json
import random
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from idnr_validation_claim_audit.audit import audit, claims, evidence, main, prose
from idnr_validation_claim_audit.phrases import IDNRVALIDATION as YES, NOTIDNRVALIDATION as NO, GENERIC_NAMES as NAMES, README_PROSE_BAN

FULLWIDTH = '\uff13\uff16\uff15\uff17\uff14\uff12\uff16\uff11\uff18\uff10\uff19'
LIVE = [0]
PHRASE_HAZARDS = ('validate idnr', 'idnr validation', 'idnr validator', 'idnr check',
                  'check idnr', 'verify idnr', 'idnr verification', 'validate idnr number',
                  'idnr number validation', 'valid idnr', 'idnr is valid', 'idnr is invalid',
                  'idnr validity', 'idnr format validation', 'validate idnr format',
                  'idnr validation check', 'check idnr number', 'idnr number check',
                  'verify idnr number', 'idnr number verification')


def tearDownModule():
    print('LIVE SUBTESTS EXECUTED: ' + str(LIVE[0]))


class Tests(unittest.TestCase):
    def live(self, **kw):
        LIVE[0] += 1
        return self.subTest(**kw)

    def test_lists(self):
        for seq, n in ((YES, 50), (NO, 24), (NAMES, 24)):
            self.assertEqual(len(set(seq)), n)
        self.assertEqual(len(README_PROSE_BAN), 74)
        self.assertEqual(list(README_PROSE_BAN), list(YES) + list(NO))
        self.assertFalse(set(YES) & set(NO) or set(YES) & set(NAMES) or set(NO) & set(NAMES))
        for name in NAMES:
            with self.subTest(name=name):
                self.assertIn(name.replace('_', ' '), YES)
        for phrase in NO:
            with self.subTest(phrase=phrase):
                self.assertTrue(any(x in phrase for x in YES))

    def test_claims(self):
        for phrase in YES:
            with self.subTest(phrase=phrase):
                self.assertTrue(claims(phrase)[0])
        for phrase in NO:
            with self.subTest(phrase=phrase):
                self.assertEqual(claims(phrase), (False, True))
        self.assertEqual(claims('documented idnr validation claim false'), (True, False))
        self.assertEqual(claims('idnr validation claim audit'), (True, False))
        self.assertEqual(claims('documented no idnr validation claim false'), (False, True))
        self.assertEqual(claims(prose('```\nvalidate idnr\n```')), (False, False))
        self.assertTrue(claims(prose('`validate idnr`'))[0])
        self.assertEqual(claims('does not validate idnr'), (False, True))
        self.assertEqual(claims('does not validate idnr number'), (False, True))
        self.assertEqual(claims('no idnr validation'), (False, True))
        self.assertEqual(claims('idnr'), (False, False))
        self.assertEqual(claims('idnr number'), (False, False))

    def test_routes_and_live(self):
        for source in ('from stdnum.de.idnr import validate\nvalidate(x)',
                       'from stdnum.de.idnr import is_valid\nis_valid(x)',
                       'from stdnum.de.idnr import validate as v\nv(x)',
                       'from stdnum.de.idnr import is_valid as v\nv(x)',
                       'from stdnum.de import idnr\nidnr.validate(x)',
                       'from stdnum.de import idnr\nidnr.is_valid(x)',
                       'import stdnum.de.idnr\nstdnum.de.idnr.validate(x)',
                       'import stdnum.de.idnr\nstdnum.de.idnr.is_valid(x)',
                       'import stdnum\nimport stdnum.de.idnr\nstdnum.de.idnr.validate(x)',
                       'import stdnum.de.idnr as v\nv.validate(x)',
                       'import stdnum.de.idnr as v\nv.is_valid(x)',
                       'import stdnum.de.idnr\nfrom stdnum import de\nde.idnr.validate(x)'):
            with self.subTest(source=source):
                self.assertTrue(evidence(source))
        for source in ('validate(x)', 'obj.validate(x)', 'foo.bar.validate(x)',
                       'from stdnum.de.idnr import validate\ndef validate(x): pass\nvalidate(x)',
                       'from stdnum.de.idnr import validate\nvalidate = lambda x: x\nvalidate(x)',
                       'from stdnum.de.idnr import compact\ncompact(x)',
                       'from stdnum.de.idnr import format\nformat(x)',
                       'from stdnum.de.idnr import checksum\nchecksum(x)',
                       'from stdnum.de.idnr import calc_check_digit\ncalc_check_digit(x)',
                       'from stdnum.de.idnr import calc_check_digits\ncalc_check_digits(x)',
                       'from stdnum.de.idnr import mask\nmask(x)',
                       'from stdnum.de.idnr import split\nsplit(x)',
                       'from stdnum.de.idnr import check_kps\ncheck_kps(x)',
                       'from stdnum.de.idnr import to_isin\nto_isin(x)',
                       'from stdnum.de.idnr import from_isin\nfrom_isin(x)',
                       'from stdnum.de.idnr import get_check_digit\nget_check_digit(x)',
                       'import stdnum.de\nstdnum.de.idnr.validate(x)',
                       'import stdnum\nstdnum.de.idnr.validate(x)',
                       'import stdnum.de\nstdnum.de.idnr.is_valid(x)',
                       'from stdnum.de import vat\nvat.validate(x)',
                       'from stdnum.de import vat\nvat.is_valid(x)',
                       'import stdnum.de.vat\nstdnum.de.vat.validate(x)',
                       'import stdnum.de.vat as v\nv.validate(x)',
                       'import stdnum.de.vat as v\nv.is_valid(x)',
                       'from stdnum.de import stnr\nstnr.validate(x)',
                       'from stdnum.de import stnr\nstnr.is_valid(x)',
                       'import stdnum.de.stnr\nstdnum.de.stnr.validate(x)',
                       'import stdnum.de.stnr as s\ns.validate(x)',
                       'import stdnum.de.stnr as s\ns.is_valid(x)',
                       'from stdnum.de import businessid\nbusinessid.validate(x)',
                       'from stdnum.de import businessid\nbusinessid.is_valid(x)',
                       'from stdnum.de import handelsregisternummer\nhandelsregisternummer.validate(x)',
                       'import stdnum.de.handelsregisternummer as h\nh.validate(x)',
                       'import stdnum.de.businessid as b\nb.validate(x)',
                       'from stdnum.de import leitweg\nleitweg.validate(x)',
                       'from stdnum.de import leitweg\nleitweg.is_valid(x)',
                       'import stdnum.de.leitweg as l\nl.validate(x)',
                       'from stdnum.de import wkn\nwkn.validate(x)',
                       'from stdnum.de import wkn\nwkn.is_valid(x)',
                       'import stdnum.de.wkn as w\nw.validate(x)',
                       'from stdnum.de import personalid\npersonalid.validate(x)',
                       'from stdnum.de import personalid\npersonalid.is_valid(x)',
                       'import stdnum.de.personalid as p\np.validate(x)',
                       'import stdnum.de\nstdnum.de.personalid.validate(x)',
                       'import stdnum\nstdnum.de.personalid.validate(x)',
                       'import stdnum.de\nstdnum.de.vat.validate(x)',
                       'import stdnum.de\nstdnum.de.stnr.validate(x)'):
            with self.subTest(source=source):
                self.assertFalse(evidence(source))
        try:
            from stdnum.de import idnr
            from stdnum.iso7064 import mod_11_10
            from stdnum import exceptions
        except ImportError:
            self.skipTest('stdnum unavailable')
        with self.live(kind='namespace'):
            self.assertEqual([n for n in dir(idnr) if not n.startswith('__')],
                             ['InvalidChecksum', 'InvalidComponent', 'InvalidFormat',
                              'InvalidLength', 'ValidationError', 'annotations', 'clean',
                              'compact', 'defaultdict', 'format', 'is_valid', 'isdigits',
                              'mod_11_10', 'validate'])
            self.assertEqual(len(dir(idnr)), 22)
        for cls, want in ((exceptions.InvalidLength,
                           ['InvalidLength', 'InvalidFormat', 'ValidationError', 'ValueError',
                            'Exception', 'BaseException', 'object']),
                          (exceptions.InvalidFormat,
                           ['InvalidFormat', 'ValidationError', 'ValueError',
                            'Exception', 'BaseException', 'object']),
                          (exceptions.InvalidChecksum,
                           ['InvalidChecksum', 'ValidationError', 'ValueError',
                            'Exception', 'BaseException', 'object']),
                          (exceptions.InvalidComponent,
                           ['InvalidComponent', 'ValidationError', 'ValueError',
                            'Exception', 'BaseException', 'object'])):
            with self.live(kind='mro', cls=cls.__name__):
                self.assertEqual([c.__name__ for c in cls.__mro__], want)
                self.assertTrue(issubclass(cls, exceptions.ValidationError))
        with self.live(kind='mro-subclass'):
            self.assertTrue(issubclass(exceptions.ValidationError, ValueError))
            self.assertTrue(issubclass(exceptions.InvalidLength, exceptions.InvalidFormat))
        good = ['36574261809', '36 574 261 809', '36-574-261-809', '36.574.261.809',
                '36/574/261/809', '36,574,261,809', '11234567890', '11123456786',
                '49651209899', '18790736570', '48506917253', '36574261809 ',
                ' 36574261809', '36574261809\t', '36574261809\n',
                '36574261809\u00a0', '\u00a036574261809', '36\u2003574261809',
                '36\u2013574261809', '36\u2014574261809', FULLWIDTH]
        bad = ['36574261890', '11123456789', '3657426180A', '06574261809',
               '00000000000', '11111111111', '99999999999', '12345678901',
               '11223344556', '12123456789', '10234567890', '36554266806',
               '50261352465', '02476291358', 'DE36574261809', '36:574261809',
               '', '123', '3657426180', '365742618012', '365742618A',
               'DE 36574261809', '36\t574261809', '36\n574261809',
               '36574261\u200b809', '365742618\u200b09', '3657426180_9',
               '3657426180+9', '3657426180X9', '3657426180a9',
               '36574261809\x008', '36574261809\x00',
               '\uff13\uff16\uff15\uff17\uff14\uff12\uff16\uff11\uff18\uff10\uff21',
               '\u0663\u0666\u0665\u0667\u0664\u0662\u0666\u0661\u0668\u0660\u0669',
               None, 36574261809, 36574261809.0, b'36574261809', 0, 1.5, True,
               {'a': 1}, ['13585627'], [1, 2, 3]]
        for v in good:
            with self.live(kind='valid', v=str(v)):
                self.assertIs(idnr.is_valid(v), True)
        for v in bad:
            with self.live(kind='invalid', v=str(v)):
                self.assertIs(idnr.is_valid(v), False)
        for v in (['36574261809'], ('36574261809',), {'36574261809'}, {'36574261809': 1}):
            with self.live(kind='container', v=str(v)):
                self.assertIs(idnr.is_valid(v), True)
        self.assertIs(type(idnr.is_valid('36574261809')), bool)
        self.assertIs(type(idnr.is_valid('36574261890')), bool)
        for v, want in (('36574261809', '36574261809'), ('36 574 261 809', '36574261809'),
                        ('36-574-261-809', '36574261809'), ('36.574.261.809', '36574261809'),
                        ('36/574/261/809', '36574261809'), ('36,574,261,809', '36574261809'),
                        ('11234567890', '11234567890'), ('11123456786', '11123456786'),
                        ('49651209899', '49651209899'), ('36574261809 ', '36574261809'),
                        (' 36574261809', '36574261809'), (' 36574261809 ', '36574261809'),
                        ('36574261809\t', '36574261809'), ('36574261809\n', '36574261809'),
                        ('36574261809\u00a0', '36574261809'), ('36\u2013574261809', '36574261809'),
                        ('36\u00a0574261809', '36574261809'), (FULLWIDTH, '36574261809'),
                        (['36574261809'], '36574261809'), (('36574261809',), '36574261809'),
                        ({'36574261809'}, '36574261809'), ({'36574261809': 1}, '36574261809'),
                        (['3', '6', '5', '7', '4', '2', '6', '1', '8', '0', '9'], '36574261809')):
            with self.live(kind='validate-return', v=str(v)):
                self.assertEqual(idnr.validate(v), want)
        for exc, values in ((exceptions.InvalidChecksum,
                             ['36574261890', '11123456789']),
                            (exceptions.InvalidFormat,
                             ['3657426180A', '06574261809', '00000000000', '11111111111',
                              '99999999999', '36554266806', '12345678901', '11223344556',
                              '12123456789', '10234567890', '50261352465', '02476291358',
                              '\uff13\uff16\uff15\uff17\uff14\uff12\uff16\uff11\uff18\uff10\uff21',
                              '\u0663\u0666\u0665\u0667\u0664\u0662\u0666\u0661\u0668\u0660\u0669',
                              None, 36574261809, 36574261809.0, 0, 1.5, True, b'36574261809',
                              [1, 2, 3]]),
                            (exceptions.InvalidLength,
                             ['', '123', '3657426180', '365742618012', '365742618A',
                              'DE36574261809', 'DE 36574261809', '36:574261809',
                              '36\t574261809', '36\n574261809', '36574261\u200b809',
                              '365742618\u200b09', '3657426180_9', '3657426180+9',
                              '3657426180X9', '3657426180a9', '36574261809\x008',
                              '36574261809\x00', {'a': 1}, ['13585627'],
                              {'36574261809': 1, 'x': 2}])):
            for v in values:
                with self.live(kind='exception', v=str(v)):
                    with self.assertRaises(exc) as cm:
                        idnr.validate(v)
                    self.assertIs(type(cm.exception), exc)
        for v, want in (('36 574 261 809', '36574261809'), ('36-574-261-809', '36574261809'),
                        ('36.574.261.809', '36574261809'), ('36/574/261/809', '36574261809'),
                        ('36,574,261,809', '36574261809'), ('36:574261809', '36:574261809'),
                        ('DE36574261809', 'DE36574261809'), ('de36574261809', 'de36574261809'),
                        ('  36574261809  ', '36574261809'), ('\t36574261809\n', '36574261809'),
                        ('', ''), (' ', ''), (FULLWIDTH, '36574261809'),
                        ('\u00a036574261809', '36574261809'), ('36\u00a0574261809', '36574261809'),
                        ('36\u2013574261809', '36574261809')):
            with self.live(kind='compact', v=str(v)):
                self.assertEqual(idnr.compact(v), want)
        with self.live(kind='compact-none'):
            with self.assertRaises(exceptions.InvalidFormat):
                idnr.compact(None)
        for v, want in (('36574261809', '36 574 261 809'), ('11234567890', '11 234 567 890'),
                        ('36 574 261 809', '36 574 261 809'), ('36574261890', '36 574 261 890'),
                        ('', '   '), ('123', '12 3  '), ('3657426180', '36 574 261 80'),
                        ('123456789012', '12 345 678 9012'), ('3657426180A', '36 574 261 80A'),
                        (FULLWIDTH, '36 574 261 809')):
            with self.live(kind='format', v=str(v)):
                self.assertEqual(idnr.format(v), want)
        with self.live(kind='format-none'):
            with self.assertRaises(exceptions.InvalidFormat):
                idnr.format(None)
        for v, want in (('3657426180', '9'), ('1123456789', '0'), ('1112345678', '6'),
                        ('79462', '3'), ('00200667308', '5'), ('', '1')):
            with self.live(kind='calc-check-digit', v=v):
                self.assertEqual(mod_11_10.calc_check_digit(v), want)
        with self.live(kind='calc-check-digit-error', v='abc'):
            with self.assertRaises(ValueError) as cm:
                mod_11_10.calc_check_digit('abc')
            self.assertIs(type(cm.exception), ValueError)
            self.assertFalse(isinstance(cm.exception, exceptions.ValidationError))
        with self.live(kind='calc-check-digit-type-error', v='None'):
            with self.assertRaises(TypeError) as cm:
                mod_11_10.calc_check_digit(None)
            self.assertIs(type(cm.exception), TypeError)
        for v, want in (('36574261809', 1), ('11234567890', 1), ('36574261890', 9),
                        ('11123456789', 4), ('3657426180', 1), ('', 5)):
            with self.live(kind='checksum', v=v):
                self.assertEqual(mod_11_10.checksum(v), want)
        for v, want in (('36574261809', '36574261809'), ('3657426180', '3657426180'),
                        ('136695976', '136695976')):
            with self.live(kind='mod-11-10-validate', v=v):
                self.assertEqual(mod_11_10.validate(v), want)
        for exc, values in ((exceptions.InvalidChecksum, ['36574261890', '']),
                            (exceptions.InvalidFormat, ['abc'])):
            for v in values:
                with self.live(kind='mod-11-10-exception', v=v):
                    with self.assertRaises(exc) as cm:
                        mod_11_10.validate(v)
                    self.assertIs(type(cm.exception), exc)
        for name in ('calc_check_digit', 'calc_check_digits', 'checksum', 'mask',
                     'split', 'check_kps', 'to_isin', 'from_isin', 'get_check_digit'):
            with self.live(kind='absent', name=name):
                self.assertFalse(hasattr(idnr, name))
        for mod, attempted in (('stdnum.de.idnr', 4), ('stdnum.de.vat', 3),
                               ('stdnum.de.stnr', 5), ('stdnum.iso7064.mod_11_10', 4)):
            with self.live(kind='doctest', mod=mod):
                result = doctest.testmod(importlib.import_module(mod),
                                         optionflags=doctest.IGNORE_EXCEPTION_DETAIL)
                self.assertEqual((result.attempted, result.failed), (attempted, 0))
        with self.live(kind='fresh-interpreter'):
            code = 'import stdnum.de; print(hasattr(stdnum.de, "idnr"), hasattr(stdnum.de, "vat"), hasattr(stdnum.de, "stnr"))'
            proc = subprocess.run([sys.executable, '-c', code],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout.strip(), 'False False False')
        with self.live(kind='personalid-import'):
            with self.assertRaises(ModuleNotFoundError):
                importlib.import_module('stdnum.de.personalid')
            with self.assertRaises(ImportError):
                importlib.import_module('stdnum.de.personalid')
            with self.assertRaises(ImportError):
                from stdnum.de import personalid  # noqa: F401
        with self.live(kind='businessid-import'):
            with self.assertRaises(ModuleNotFoundError):
                importlib.import_module('stdnum.de.businessid')
            from stdnum.de import businessid, handelsregisternummer
            self.assertIs(businessid, handelsregisternummer)
            self.assertEqual(businessid.__name__, 'stdnum.de.handelsregisternummer')
        random.seed(345)
        eligible = []
        for _ in range(20000):
            base = str(random.randint(1, 9)) + ''.join(random.choice('0123456789') for _ in range(9))
            counts = Counter(base)
            reps = [d for d, n in counts.items() if n > 1]
            if len(reps) == 1 and counts[reps[0]] in (2, 3):
                eligible.append(base)
        with self.live(kind='seeded-count'):
            self.assertEqual(len(eligible), 780)
            doubled = sum(1 for b in eligible if Counter(b).most_common(1)[0][1] == 2)
            self.assertEqual(doubled, 329)
            self.assertEqual(len(eligible) - doubled, 451)
        from stdnum import verhoeff
        from stdnum.hr import oib
        digits = Counter()
        done = verhoeff_passes = oib_passes = 0
        for base in eligible:
            digit = mod_11_10.calc_check_digit(base)
            digits[digit] += 1
            full = base + digit
            with self.live(kind='seeded-complete', v=full):
                self.assertIs(idnr.is_valid(full), True)
                done += 1
            if verhoeff.is_valid(full):
                verhoeff_passes += 1
            if oib.is_valid(full):
                oib_passes += 1
        with self.live(kind='seeded-summary'):
            self.assertEqual(done, 780)
            for digit in '0123456789':
                self.assertGreaterEqual(digits[digit], 70)
                self.assertLessEqual(digits[digit], 98)
            self.assertEqual(verhoeff_passes, 73)
            self.assertEqual(oib_passes, 780)

    def test_generic(self):
        for name in NAMES:
            for src in ('obj.' + name + '(x)', 'from foo import ' + name + ' as f\nf(x)'):
                with self.subTest(src=src):
                    self.assertTrue(evidence(src))
        for src in ('validate_idnr(x)', 'idnr_validation(x)'):
            with self.subTest(src=src):
                self.assertFalse(evidence(src))
        try:
            import validators
        except ImportError:
            validators = None
        with self.subTest(live='validators-idnr'):
            if validators is None:
                self.skipTest('validators unavailable')
            for name in ('idnr', 'de_idnr', 'german_idnr', 'steuer_idnr',
                         'tax_id', 'de_tax_id', 'id_number', 'personal_id'):
                self.assertFalse(hasattr(validators, name))
            self.assertEqual([a for a in dir(validators)
                              if 'idnr' in a or 'german' in a or 'steuer' in a or 'tax' in a], [])
        try:
            import idutils
        except ImportError:
            idutils = None
        if idutils is None:
            self.skipTest('idutils unavailable')
        with self.subTest(live='idutils-count'):
            preds = [n for n in dir(idutils) if n.startswith('is_')]
            self.assertEqual(len(preds), 48)
        self.assertFalse(hasattr(idutils, 'is_idnr'))
        self.assertFalse(hasattr(idutils, 'is_de_idnr'))
        for v, want in (('36574261809', (27, 19, 2)), ('36574261890', (27, 19, 2)),
                        ('00000000000', (28, 19, 1)), ('3657426180', (27, 19, 2))):
            with self.live(kind='partition', v=v):
                preds = [n for n in dir(idutils) if n.startswith('is_')]
                none = false = match = 0
                for p in preds:
                    r = getattr(idutils, p)(v)
                    if r is None:
                        none += 1
                    elif r is False:
                        false += 1
                    else:
                        match += 1
                self.assertEqual((none, false, match), want)
        for v, want in (('36574261809', ['gnd', 'pmid']), ('36574261890', ['gnd', 'pmid']),
                        ('00000000000', ['pmid']), ('3657426180', ['gnd', 'pmid'])):
            with self.live(kind='detect', v=v):
                self.assertEqual(idutils.detect_identifier_schemes(v), want)
        with self.live(kind='normalize-to-url'):
            for v in ('36574261809', '36574261890', '00000000000', '3657426180'):
                self.assertEqual(idutils.normalize_pid(v, 'idnr'), v)
                self.assertEqual(idutils.to_url(v, 'idnr'), '')

    def test_not_evidence(self):
        modules = ['dk.cvr', 'dk.personalid', 'de.vat', 'de.stnr', 'de.businessid',
                   'de.handelsregisternummer', 'de.leitweg', 'de.wkn', 'hr.oib',
                   'no.mva', 'no.kontonr', 'no.orgnr', 'no.fodselsnummer',
                   'tr.tckimlik', 'in_.aadhaar', 'cn.uscc', 'au.acn', 'au.abn',
                   'au.tfn', 'cl.rut', 'ru.ogrn', 'ru.inn', 'verhoeff', 'damm',
                   'luhn', 'isin', 'pl.pesel', 'fr.siren', 'nl.bsn', 'es.dni',
                   'isni', 'cn.ric', 'li.peid', 'ch.esr', 'co.nit', 'do.cedula',
                   'gs1_128', 'pt.cc', 'kr.brn', 'pl.nip', 'si.maticna',
                   'ua.rntrc', 'cr.cpf', 'eg.tn', 'rs.pib', 'us.atin', 'us.ein',
                   'us.ssn', 'us.tin', 'cr.cr', 'iso7064.mod_11_10',
                   'iso7064.mod_11_2', 'iso7064.mod_37_36', 'iso7064.mod_37_2',
                   'tr.vkn', 'ua.edrpou', 'ar.dni', 'ee.registrikood', 'nz.ird',
                   'pe.cui', 'fi.alv', 'fi.ytunnus', 'gr.vat', 'hu.anum',
                   'lu.tva', 'me.pib', 'py.ruc', 'tw.ubn', 'mt.vat', 'gt.nit',
                   'isbn', 'pl.regon', 'pt.nif', 'lei', 'de.personalid']
        for mod in modules:
            for method in ('validate', 'is_valid'):
                with self.subTest(mod=mod, method=method):
                    self.assertFalse(evidence('import stdnum.' + mod + ' as m\nm.' + method + '(x)'))
        for method in ('compact', 'format', 'calc_check_digit', 'calc_check_digits',
                       'checksum', 'mask', 'split', 'check_kps', 'to_isin', 'from_isin',
                       'get_check_digit', 'get_gender', 'get_birth_date'):
            with self.subTest(method=method):
                self.assertFalse(evidence('from stdnum.de import idnr\nidnr.' + method + '(x)'))
        for method in ('validate', 'is_valid', 'calc_check_digit', 'calc_check_digits'):
            with self.subTest(method=method):
                self.assertFalse(evidence('from stdnum.tr import tckimlik\ntckimlik.' + method + '(x)'))
        for src in ('stdnum.de.idnr.validate(x)', 'stdnum.de.idnr.is_valid(x)',
                    'idnr.validate(x)', 'idnr.is_valid(x)',
                    'import re\nre.match(x,y)', 'import re\nre.search(x,y)',
                    'import re\nre.fullmatch(x,y)',
                    'import idutils\nidutils.is_pmid(x)',
                    'import idutils\nidutils.is_gnd(x)',
                    'import idutils\nidutils.is_viaf(x)',
                    'import idutils\nidutils.is_ean(x)',
                    'import idutils\nidutils.is_issn(x)',
                    'import idutils\nidutils.is_handle(x)',
                    'import idutils\nidutils.is_rfc3987_iri(x)',
                    'import idutils\nidutils.is_email(x)',
                    'import idutils\nidutils.is_url(x)',
                    'import idutils\nidutils.is_urn(x)',
                    'import idutils\nidutils.is_lsid(x)',
                    'import validators\nvalidators.isin(x)',
                    'import validators\nvalidators.ru_inn(x)',
                    'import stdnum.isin as x\nx.from_natid(v)',
                    'from stdnum import verhoeff\nverhoeff.checksum(x)',
                    'from stdnum import luhn\nluhn.checksum(x)',
                    'from stdnum import damm\ndamm.checksum(x)',
                    'from stdnum.iso7064 import mod_11_10\nmod_11_10.calc_check_digit(x)',
                    'from stdnum.iso7064 import mod_11_10\nmod_11_10.checksum(x)',
                    'from stdnum.iso7064 import mod_11_10\nmod_11_10.validate(x)',
                    'from stdnum.iso7064 import mod_11_10\nmod_11_10.is_valid(x)',
                    'import subprocess\nsubprocess.run(["x"])',
                    '# from stdnum.de.idnr import validate\n# validate(x)',
                    '"from stdnum.de.idnr import validate; validate(x)"', 'if !!!'):
            with self.subTest(src=src):
                self.assertFalse(evidence(src))
        try:
            from stdnum.de import idnr, vat, stnr
            from stdnum.iso7064 import mod_11_10
            from stdnum import exceptions
        except ImportError:
            self.skipTest('stdnum unavailable')
        with self.live(kind='calc-not-evidence'):
            self.assertEqual(mod_11_10.calc_check_digit('3657426180'), '9')
            self.assertEqual(mod_11_10.calc_check_digit(''), '1')
        with self.live(kind='checksum-not-evidence'):
            self.assertEqual(mod_11_10.checksum('36574261809'), 1)
            self.assertEqual(mod_11_10.checksum('3657426180'), 1)
            self.assertEqual(mod_11_10.checksum(''), 5)
        with self.live(kind='mod-11-10-not-evidence'):
            self.assertEqual(mod_11_10.validate('3657426180'), '3657426180')
            self.assertEqual(mod_11_10.validate('136695976'), '136695976')
        with self.live(kind='vat-not-evidence'):
            self.assertEqual(vat.validate('DE136695976'), '136695976')
            with self.assertRaises(exceptions.InvalidLength):
                vat.validate('36574261809')
        with self.live(kind='stnr-not-evidence'):
            self.assertEqual(stnr.validate('36574261809'), '36574261809')
            self.assertEqual(stnr.validate('36574261890'), '36574261890')
            self.assertEqual(stnr.validate('00000000000'), '00000000000')
            self.assertEqual(stnr.validate('3657426180'), '3657426180')
        with self.live(kind='stnr-docstring'):
            self.assertEqual(stnr.validate(' 181/815/0815 5'), '18181508155')
            self.assertEqual(stnr.validate('201/123/12340', 'Sachsen'), '20112312340')
            self.assertEqual(stnr.validate('4151081508156', 'Thuringen'), '4151081508156')
            with self.assertRaises(exceptions.InvalidLength):
                stnr.validate('136695978')
            with self.assertRaises(exceptions.InvalidFormat):
                stnr.validate('4151181508156', 'Thuringen')
            with self.assertRaises(exceptions.InvalidFormat):
                idnr.validate('18181508155')
        with self.live(kind='vat-docstring'):
            self.assertEqual(vat.validate('136695976'), '136695976')
            with self.assertRaises(exceptions.InvalidChecksum):
                vat.validate('136695978')
            with self.assertRaises(exceptions.InvalidFormat):
                vat.validate('')
            with self.assertRaises(exceptions.InvalidLength):
                vat.validate('123')
            with self.assertRaises(exceptions.InvalidFormat):
                vat.validate('0123456789')
            with self.assertRaises(exceptions.InvalidLength):
                vat.validate('1366959760')
        sweeps = (('36574261809', ('ch.esr', 'de.stnr', 'hr.oib', 'iso7064.mod_11_10',
                                   'li.peid', 'verhoeff')),
                  ('36574261890', ('de.stnr', 'li.peid')),
                  ('00000000000', ('co.nit', 'damm', 'de.stnr', 'do.cedula', 'gs1_128',
                                   'luhn', 'no.kontonr', 'pt.cc')),
                  ('3657426180', ('de.stnr', 'iso7064.mod_11_10', 'kr.brn', 'li.peid',
                                  'pl.nip', 'si.maticna', 'ua.rntrc')),
                  ('136695976', ('cr.cpf', 'de.vat', 'eg.tn', 'iso7064.mod_11_10',
                                 'li.peid', 'rs.pib', 'us.atin', 'us.ein', 'us.ssn',
                                 'us.tin')),
                  ('18181508155', ('ch.esr', 'cr.cr', 'de.stnr', 'li.peid', 'no.kontonr')))
        for probe, mods in sweeps:
            for mod in mods:
                with self.live(kind='sibling-accept', mod=mod, probe=probe):
                    self.assertIs(importlib.import_module('stdnum.' + mod).is_valid(probe), True)
        oi = importlib.import_module('stdnum.hr.oib')
        with self.live(kind='oib'):
            self.assertIs(oi.is_valid('36574261809'), True)
            self.assertIs(oi.is_valid('50261352465'), True)
            self.assertEqual(oi.validate('01234567896'), '01234567896')
            self.assertEqual(oi.validate('33392005961'), '33392005961')
            with self.assertRaises(exceptions.InvalidChecksum):
                oi.validate('33392005962')
            self.assertIs(oi.is_valid('13585628'), False)
            self.assertIs(oi.is_valid('00000000'), False)
        vh = importlib.import_module('stdnum.verhoeff')
        dm = importlib.import_module('stdnum.damm')
        lh = importlib.import_module('stdnum.luhn')
        m112 = importlib.import_module('stdnum.iso7064.mod_11_2')
        m3736 = importlib.import_module('stdnum.iso7064.mod_37_36')
        m372 = importlib.import_module('stdnum.iso7064.mod_37_2')
        with self.live(kind='algorithms'):
            self.assertEqual(vh.validate('36574261809'), '36574261809')
            self.assertIs(vh.is_valid('36574261809'), True)
            self.assertIs(dm.is_valid('36574261809'), False)
            self.assertIs(lh.is_valid('36574261809'), False)
            self.assertIs(dm.is_valid('00000000000'), True)
            self.assertIs(lh.is_valid('00000000000'), True)
            self.assertEqual(vh.calc_check_digit('3657426180'), '9')
            self.assertEqual(dm.calc_check_digit('3657426180'), '3')
            self.assertEqual(lh.calc_check_digit('3657426180'), '0')
            self.assertEqual(vh.checksum('36574261809'), 0)
            self.assertEqual(dm.checksum('36574261809'), 6)
            self.assertEqual(lh.checksum('36574261809'), 9)
            self.assertEqual(m112.checksum('36574261809'), 7)
            self.assertEqual(m3736.checksum('36574261809'), 16)
            self.assertEqual(m372.checksum('36574261809'), 16)
            self.assertIs(m112.is_valid('36574261809'), False)
            self.assertIs(m3736.is_valid('36574261809'), False)
            self.assertIs(m372.is_valid('36574261809'), False)
        tk = importlib.import_module('stdnum.tr.tckimlik')
        with self.live(kind='tckimlik'):
            self.assertEqual(tk.validate('17291716060'), '17291716060')
            with self.assertRaises(exceptions.InvalidChecksum):
                tk.validate('17291716050')
            self.assertIs(tk.is_valid('11111111110'), True)
            self.assertIs(tk.is_valid('00000000000'), False)
            self.assertEqual(tk.calc_check_digits('172917160'), '60')
        aa = importlib.import_module('stdnum.in_.aadhaar')
        with self.live(kind='aadhaar'):
            self.assertEqual(aa.validate('234123412346'), '234123412346')
            with self.assertRaises(exceptions.InvalidChecksum):
                aa.validate('234123412347')
            self.assertIs(aa.is_valid('234567890195'), True)
            self.assertIs(aa.is_valid('222222222222'), False)
            self.assertIs(aa.is_valid('000000000000'), False)
            self.assertEqual(aa.format('234123412346'), '2341 2341 2346')
            self.assertEqual(aa.mask('234123412346'), 'XXXX XXXX 2346')
            self.assertFalse(hasattr(aa, 'calc_check_digit'))
        uc = importlib.import_module('stdnum.cn.uscc')
        with self.live(kind='uscc'):
            self.assertEqual(uc.validate('91350100M000100Y43'), '91350100M000100Y43')
            with self.assertRaises(exceptions.InvalidChecksum):
                uc.validate('91350100M000100Y44')
            self.assertIs(uc.is_valid('91350100M000100Y43'), True)
            self.assertIs(uc.is_valid('111111111111111111'), False)
            self.assertIs(uc.is_valid('000000000000000000'), True)
            self.assertEqual(uc.calc_check_digit('91350100M000100Y4'), '3')
            self.assertEqual(uc.format('91350100M000100Y43'), '91350100M000100Y43')
        ac = importlib.import_module('stdnum.au.acn')
        with self.live(kind='acn'):
            self.assertEqual(ac.validate('004085616'), '004085616')
            with self.assertRaises(exceptions.InvalidChecksum):
                ac.validate('999 999 999')
            self.assertIs(ac.is_valid('004085616'), True)
            self.assertIs(ac.is_valid('111111111'), False)
            self.assertEqual(ac.calc_check_digit('00408561'), '6')
            self.assertEqual(ac.format('004085616'), '004 085 616')
        ab = importlib.import_module('stdnum.au.abn')
        with self.live(kind='abn'):
            self.assertEqual(ab.validate('51824753556'), '51824753556')
            with self.assertRaises(exceptions.InvalidChecksum):
                ab.validate('00000000000')
            self.assertIs(ab.is_valid('51824753556'), True)
            self.assertIs(ab.is_valid('51824753557'), False)
            self.assertEqual(ab.calc_check_digits('824753556'), '51')
            self.assertEqual(ab.format('51824753556'), '51 824 753 556')
        tf = importlib.import_module('stdnum.au.tfn')
        with self.live(kind='tfn'):
            self.assertEqual(tf.validate('123456782'), '123456782')
            self.assertEqual(tf.validate('123 456 782'), '123456782')
            with self.assertRaises(exceptions.InvalidChecksum):
                tf.validate('123456783')
            with self.assertRaises(exceptions.InvalidChecksum):
                tf.validate('12345678')
            self.assertEqual(tf.validate('000000000'), '000000000')
            with self.assertRaises(exceptions.InvalidChecksum):
                tf.validate('111111111')
            self.assertIs(tf.is_valid('123456782'), True)
            self.assertIs(tf.is_valid('123456783'), False)
            self.assertEqual(tf.format('123456782'), '123 456 782')
        ru = importlib.import_module('stdnum.cl.rut')
        with self.live(kind='rut'):
            self.assertEqual(ru.validate('76086428-5'), '760864285')
            with self.assertRaises(exceptions.InvalidChecksum):
                ru.validate('12531909-3')
            self.assertIs(ru.is_valid('76086428-5'), True)
            self.assertIs(ru.is_valid('111111111'), True)
            self.assertEqual(ru.calc_check_digit('76086428'), '5')
            self.assertEqual(ru.format('760864285'), '76.086.428-5')
            self.assertIs(ru.is_valid('36574261809'), False)
        og = importlib.import_module('stdnum.ru.ogrn')
        with self.live(kind='ogrn'):
            self.assertEqual(og.validate('1022200525819'), '1022200525819')
            self.assertEqual(og.validate('385768585948949'), '385768585948949')
            self.assertIs(og.is_valid('13585628'), False)
            self.assertIs(og.is_valid('00000000'), False)
            self.assertEqual(og.calc_check_digit('102220052581'), '10')
        fn = importlib.import_module('stdnum.no.fodselsnummer')
        with self.live(kind='fodselsnummer'):
            self.assertEqual(fn.validate('15108695088'), '15108695088')
            with self.assertRaises(exceptions.InvalidChecksum):
                fn.validate('15108695077')
            self.assertIs(fn.is_valid('13585628'), False)
            self.assertIs(fn.is_valid('00000000'), False)
            self.assertEqual(fn.calc_check_digit1('151086950'), '8')
            self.assertEqual(fn.calc_check_digit2('1510869508'), '8')
        cv = importlib.import_module('stdnum.dk.cvr')
        with self.live(kind='cvr'):
            self.assertEqual(cv.validate('13585628'), '13585628')
            self.assertIs(cv.is_valid('13585628'), True)
            self.assertIs(cv.is_valid('36574261809'), False)
        mv = importlib.import_module('stdnum.no.mva')
        with self.live(kind='mva'):
            self.assertEqual(mv.validate('NO 995 525 828 MVA'), '995525828MVA')
            with self.assertRaises(exceptions.InvalidChecksum):
                mv.validate('NO 995 525 829 MVA')
            with self.assertRaises(exceptions.InvalidFormat):
                mv.validate('13585628')
            self.assertIs(mv.is_valid('13585628'), False)
            self.assertEqual(mv.format('995525828MVA'), 'NO 995 525 828 MVA')
        kn = importlib.import_module('stdnum.no.kontonr')
        with self.live(kind='kontonr'):
            self.assertEqual(kn.validate('15108695088'), '15108695088')
            self.assertEqual(kn.validate('01019012480'), '01019012480')
            with self.assertRaises(exceptions.InvalidLength):
                kn.validate('13585628')
            self.assertIs(kn.is_valid('13585628'), False)
            self.assertIs(kn.is_valid('00000000000'), True)
        on = importlib.import_module('stdnum.no.orgnr')
        with self.live(kind='orgnr'):
            self.assertEqual(on.validate('123456785'), '123456785')
            self.assertIs(on.is_valid('13585628'), False)
        pe = importlib.import_module('stdnum.pl.pesel')
        si = importlib.import_module('stdnum.fr.siren')
        bs = importlib.import_module('stdnum.nl.bsn')
        dn = importlib.import_module('stdnum.es.dni')
        isn = importlib.import_module('stdnum.isni')
        with self.live(kind='pesel-siren-bsn-dni-isni'):
            self.assertEqual(pe.validate('44051401359'), '44051401359')
            self.assertIs(pe.is_valid('44051401359'), True)
            self.assertEqual(si.validate('732829320'), '732829320')
            self.assertIs(si.is_valid('732829320'), True)
            self.assertEqual(bs.validate('111222333'), '111222333')
            self.assertIs(bs.is_valid('111222333'), True)
            self.assertEqual(dn.validate('12345678Z'), '12345678Z')
            self.assertIs(dn.is_valid('12345678Z'), True)
            self.assertEqual(isn.validate('0000000121055930'), '0000000121055930')
            self.assertIs(isn.is_valid('0000000121055930'), True)
        try:
            import validators
        except ImportError:
            validators = None
        if validators is None:
            self.skipTest('validators unavailable')
        with self.live(kind='validators-ru-inn'):
            self.assertIsInstance(validators.ru_inn('13585628'), validators.ValidationError)
            self.assertIs(validators.ru_inn('1234567894'), True)
        with self.live(kind='validators-isin'):
            self.assertIsInstance(validators.isin('13585628'), validators.ValidationError)
        isin = importlib.import_module('stdnum.isin')
        with self.live(kind='stdnum-isin'):
            with self.assertRaises(exceptions.InvalidLength):
                isin.validate('13585628')
        try:
            import idutils
        except ImportError:
            idutils = None
        if idutils is None:
            self.skipTest('idutils unavailable')
        for v, span in (('36574261809', (0, 9)), ('36574261890', (0, 9)),
                        ('3657426180', (0, 9))):
            with self.live(kind='is-gnd', v=v):
                match = idutils.is_gnd(v)
                self.assertIsNotNone(match)
                self.assertEqual(match.span(), span)
                self.assertEqual(match.group(), '365742618')
                self.assertTrue(bool(match))
                self.assertIsNot(match, True)
        with self.live(kind='is-gnd-none'):
            self.assertIsNone(idutils.is_gnd('00000000000'))
        for v, span in (('36574261809', (0, 11)), ('36574261890', (0, 11)),
                        ('00000000000', (0, 11)), ('3657426180', (0, 10))):
            with self.live(kind='is-pmid', v=v):
                match = idutils.is_pmid(v)
                self.assertIsNotNone(match)
                self.assertEqual(match.span(), span)
                self.assertTrue(bool(match))
                self.assertIsNot(match, True)
        for v in ('36574261809', '36574261890', '00000000000', '3657426180'):
            with self.live(kind='is-viaf-ean-issn', v=v):
                self.assertIs(idutils.is_viaf(v), False)
        with self.live(kind='is-ean-issn-zero'):
            self.assertIs(idutils.is_ean('00000000000'), False)
            self.assertIs(idutils.is_issn('00000000000'), False)
        for name, want in (('is_handle', None), ('is_rfc3987_iri', False),
                           ('is_email', None), ('is_url', False),
                           ('is_urn', False), ('is_lsid', False)):
            with self.live(kind='is-other', name=name):
                self.assertIs(getattr(idutils, name)('36574261809'), want)

    def test_cli(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as ex:
                main(['--version'])
        self.assertEqual(ex.exception.code, 0)
        self.assertEqual(output.getvalue().strip(), '0.1.0')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'README.md').write_text('validate idnr')
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(['audit', tmp, '--json'])
            self.assertEqual(rc, 2)
            payload = json.loads(out.getvalue())
            self.assertEqual(set(payload), {'findings', 'production_evidence', 'test_evidence',
                                            'documents', 'source_files'})
            self.assertEqual(set(payload['findings'][0]), {'id', 'severity', 'message'})
            self.assertEqual(payload['findings'][0]['id'], 'documented-idnr-validation-claim-false')
            self.assertEqual(payload['findings'][0]['severity'], 'HIGH')
            self.assertIs(payload['production_evidence'], False)
            self.assertIs(payload['test_evidence'], False)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(['audit', tmp, '--verbose'])
            self.assertEqual(rc, 2)
            self.assertIn('Documents: 1; Python files: 0', out.getvalue())
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ex:
                    main(['audit', tmp, '--fail-on', 'MEDIUM'])
            self.assertEqual(ex.exception.code, 1)
            (root / 'README.md').write_text('no idnr validation')
            (root / 'x.py').write_text('from stdnum.de import idnr\nidnr.validate(x)')
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(['audit', tmp, '--json'])
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads(out.getvalue())['findings'][0]['id'],
                             'documented-no-idnr-validation-claim-false')
            (root / 'README.md').unlink()
            (root / 'x.py').unlink()
            (root / 'docs').mkdir()
            (root / 'docs/a.md').write_text('validate idnr')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['audit', tmp, '--ignore', 'docs', '--ignore', 'unused']), 0)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['audit', tmp]), 2)
            (root / 'docs/a.md').unlink()
            (root / 'tests').mkdir()
            (root / 'tests/test_impl.py').write_text('from stdnum.de import idnr\nidnr.validate(x)')
            (root / 'docs/a.md').write_text('validate idnr')
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(['audit', tmp, '--json'])
            self.assertEqual(json.loads(out.getvalue())['findings'][0]['severity'], 'MEDIUM')
            self.assertEqual(json.loads(out.getvalue())['findings'][0]['id'],
                             'documented-idnr-validation-claim-false')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['audit', tmp]), 0)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['audit', tmp, '--fail-on', 'medium']), 2)
            (root / 'tests/test_impl.py').unlink()
            (root / 'docs/a.md').unlink()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(['audit', tmp])
            self.assertEqual((rc, out.getvalue().strip()), (0, 'PASS'))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(['audit', tmp, '--verbose'])
            self.assertEqual(rc, 0)
            self.assertIn('PASS', out.getvalue())
            self.assertIn('Documents: 0; Python files: 0', out.getvalue())
            # split-module evidence: the import in one module and the call
            # in another do NOT count — each route must sit in ONE module
            (root / 'README.md').write_text('validate idnr')
            (root / 'a.py').write_text('from stdnum.de import idnr\n')
            (root / 'b.py').write_text('idnr.validate(x)\n')
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(['audit', tmp, '--json'])
            self.assertEqual(rc, 2)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload['findings'][0]['id'], 'documented-idnr-validation-claim-false')
            self.assertEqual(payload['findings'][0]['severity'], 'HIGH')
            self.assertIs(payload['production_evidence'], False)
            # the same import + call in ONE module does count
            (root / 'a.py').write_text('from stdnum.de import idnr\nidnr.validate(x)\n')
            (root / 'b.py').unlink()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['audit', tmp]), 0)
            (root / 'a.py').unlink()
            (root / 'README.md').unlink()
        with self.assertRaises(OSError):
            audit('/nonexistent-r345-path')
        with self.assertRaises(OSError):
            audit(Path(__file__).resolve().parents[1] / 'README.md')
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(['audit', '/nonexistent-r345-path']), 1)
        self.assertEqual(audit(Path(__file__).resolve().parents[1])['findings'], [])
        readme = (Path(__file__).resolve().parents[1] / 'README.md').read_text(encoding='utf-8')
        self.assertEqual(readme.splitlines()[0], '# German tax number claim audit')
        self.assertEqual(claims(prose(readme)), (False, False))
        self.assertNotIn('the phrase', readme)
        self.assertNotIn('a tool that', readme)
        self.assertNotIn('documented-idnr-validation-claim-false', prose(readme))
        self.assertNotIn('documented-no-idnr-validation-claim-false', prose(readme))
        self.assertNotIn('idnr-validation-claim-audit', prose(readme))
        self.assertIn('```\ndoes not validate idnr\n```', readme)
        diff = readme.split('## Differentiation', 1)[1].split('## Limitations', 1)[0]
        self.assertEqual(sum(1 for line in diff.splitlines() if line.startswith('  - ')), 192)
        for phrase in PHRASE_HAZARDS:
            with self.subTest(phrase=phrase):
                block = '```\n' + phrase + '\n```'
                self.assertIn(block, readme)
                tail = readme.split(block, 1)[1]
                self.assertIn('The bare wording above', tail.split('```', 1)[0])


if __name__ == '__main__':
    unittest.main()
