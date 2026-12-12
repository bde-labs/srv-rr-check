import subprocess
import sys
import unittest

from srv_rr_check.cli import main, parse

CLEAN = 'priority: 10\nweight: 0\nport: 443\ntarget: desk.internal.\n'
LINE = b'SRV 10 0 443 desk.internal.'


def fields(p, w, port, target):
    return f'priority: {p}\nweight: {w}\nport: {port}\ntarget: {target}\n'


def command(*args, env=None):
    return subprocess.run([sys.executable, '-B', 'srv-rr-check', *args],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)


class Tests(unittest.TestCase):
    def test_help_short(self):
        self.check_help('-h')

    def test_help_long(self):
        self.check_help('--help')

    def check_help(self, flag):
        for width in ('40', '80'):
            result = command(flag, env={'COLUMNS': width})
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, b'usage: srv-rr-check <file>\n', b''))

    def test_no_args(self): self.usage()
    def test_two_args(self): self.usage('a', 'b')
    def test_unknown_flag(self): self.usage('--unknown')
    def test_empty_arg(self): self.usage('')
    def test_dash_path(self): self.usage('-')
    def test_newline_arg(self): self.usage('a\nb')
    def test_cr_arg(self): self.usage('a\rb')

    def test_nul_arg(self):
        class Sink:
            def __init__(self): self.value = ''
            def write(self, text): self.value += text
            def flush(self): pass
        out, err = Sink(), Sink()
        old_out, old_err = sys.stdout, sys.stderr
        try:
            sys.stdout, sys.stderr = out, err
            self.assertEqual(main(['a\0b']), 2)
        finally:
            sys.stdout, sys.stderr = old_out, old_err
        self.assertEqual((out.value, err.value), ('', 'srv-rr-check: usage error\n'))

    def usage(self, *args):
        result = command(*args)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (2, b'', b'srv-rr-check: usage error\n'))

    def test_missing_path(self): self.unreadable('samples/no-such-file')
    def test_directory(self): self.unreadable('samples')

    def unreadable(self, path):
        result = command(path)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (2, b'', b'srv-rr-check: unreadable\n'))

    def module(self, name):
        for sample in ('clean.txt', 'failing.txt'):
            path = 'samples/' + sample
            expected = command(path)
            actual = subprocess.run([sys.executable, '-B', '-m', name, path],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual((actual.returncode, actual.stdout, actual.stderr),
                             (expected.returncode, expected.stdout, expected.stderr))

    def test_module_package(self): self.module('srv_rr_check')
    def test_module_cli(self): self.module('srv_rr_check.cli')

    def test_opener_read_limit_and_error(self):
        class Source:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, limit):
                self_limit.append(limit)
                raise OSError('read failed')
        class Sink:
            def __init__(self): self.value = ''
            def write(self, text): self.value += text
            def flush(self): pass
        self_limit = []
        out, err = Sink(), Sink()
        old_out, old_err = sys.stdout, sys.stderr
        try:
            sys.stdout, sys.stderr = out, err
            self.assertEqual(main(['input'], opener=lambda path, mode: Source()), 2)
        finally:
            sys.stdout, sys.stderr = old_out, old_err
        self.assertEqual(self_limit, [2049])
        self.assertEqual((out.value, err.value), ('', 'srv-rr-check: unreadable\n'))

    def test_opener_bytes(self):
        class Source:
            def __init__(self, data): self.data = data
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, limit): return self.data[:limit]
        class Sink:
            def __init__(self): self.value = ''
            def write(self, text): self.value += text
            def flush(self): pass
        for data, expected, status in ((LINE + b'\r\n', CLEAN, 0),
                                       (b'0 0 1 \0', 'error bad-encoding\n', 1),
                                       (b'\xff', 'error bad-encoding\n', 1),
                                       (b'\0' + b'a' * 2048, 'error too-large\n', 1)):
            out, err = Sink(), Sink()
            old_out, old_err = sys.stdout, sys.stderr
            try:
                sys.stdout, sys.stderr = out, err
                result = main(['input'], opener=lambda path, mode: Source(data))
            finally:
                sys.stdout, sys.stderr = old_out, old_err
            self.assertEqual((result, out.value, err.value), (status, expected, ''))

    def test_clean_sample(self):
        result = command('samples/clean.txt')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, CLEAN.encode(), b''))

    def test_failing_sample(self):
        result = command('samples/failing.txt')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b'error bad-shape\n', b''))


cases = {
    'too_large': (b'A' * 2049, 'too-large'),
    'too_large_nul': (b'\0' + b'A' * 2048, 'too-large'),
    'exact_2048_clean': (LINE.ljust(2048), CLEAN),
    'exact_2048_letter': (b'A' * 2048, 'bad-shape'),
    'nul': (b'0 0 1 a\0', 'bad-encoding'),
    'bad_utf8': (b'0 0 1 \xff', 'bad-encoding'),
    'trailing_lf': (LINE + b'\n', CLEAN),
    'trailing_crlf': (LINE + b'\r\n', CLEAN),
    'trailing_cr': (LINE + b'\r', CLEAN),
    'extra_line': (LINE + b'\n0 0 1 a\n', 'extra-line'),
    'form_feed': ('0 0 1 a\fb', 'bad-target'),
    'vertical_tab': ('0\v 0 1 a', 'bad-priority'),
    'vertical_tab_joins': ('0\v0 1 a', 'bad-shape'),
    'line_separator': ('0 0 1 a\u2028b', 'bad-target'),
    'empty': ('', 'bad-shape'), 'whitespace_only': (' \t  ', 'bad-shape'),
    'only_srv': ('SRV', 'bad-shape'),
    'tabs': ('0\t0\t1\ta.b', fields(0, 0, 1, 'a.b')),
    'spaces': ('0  0   1  a.b.', fields(0, 0, 1, 'a.b.')),
    'lower_prefix': ('srv 00010 00000 00443 Desk.Internal', fields(10, 0, 443, 'Desk.Internal')),
    'mixed_case': ('SrV 1 2 3 Ab', fields(1, 2, 3, 'Ab')),
    'leading_zeros': ('00000 00000 00000 .', fields(0, 0, 0, '.')),
    'priority_six': ('065535 0 1 a', 'bad-priority'),
    'priority_too_big': ('65536 0 1 a', 'bad-priority'),
    'priority_plus': ('+1 0 1 a', 'bad-priority'),
    'priority_minus': ('-1 0 1 a', 'bad-priority'),
    'priority_decimal': ('1.0 0 1 a', 'bad-priority'),
    'priority_word': ('no 0 1 a', 'bad-priority'),
    'priority_unicode_digit': ('\u0661 0 1 a', 'bad-priority'),
    'weight_six': ('0 000001 1 a', 'bad-weight'),
    'weight_minus': ('0 -1 1 a', 'bad-weight'),
    'port_too_big': ('0 0 65536 a', 'bad-port'),
    'port_six': ('0 0 000001 a', 'bad-port'),
    'port_word': ('0 0 http a', 'bad-port'),
    'double_quote': ('0 0 9 "h"', 'bad-shape'),
    'single_quote': ("0 0 9 'h'", 'bad-shape'),
    'quote_wins': ('+1 0 9 "h"', 'bad-shape'),
    'missing': ('0 0 1', 'bad-shape'), 'extra': ('0 0 1 a b', 'bad-shape'),
    'semicolon_token': ('0 0 1 a ; comment', 'bad-shape'),
    'owner': ('_svc._tcp.example. 60 IN SRV 0 0 1 a', 'bad-shape'),
    'generic_rdata': ('\\# 7 00000000000100', 'bad-shape'),
    'kelvin': ('\u212aRV 0 0 1 a', 'bad-shape'),
    'srv2': ('SRV2 0 0 1 a', 'bad-shape'),
    'semicolon_inside': ('0 0 1 a;note', 'bad-target'),
    'paren_inside': ('0 0 1 (a)', 'bad-target'),
    'star': ('0 0 1 *', 'bad-target'), 'star_label': ('0 0 1 *.lab', 'bad-target'),
    'empty_label': ('0 0 1 a..b', 'bad-target'),
    'leading_dot': ('0 0 1 .host', 'bad-target'), 'double_dot': ('0 0 1 ..', 'bad-target'),
    'underscore': ('0 0 1 host_name', 'bad-target'),
    'backslash': ('0 0 1 a\\046b', 'bad-target'), 'non_ascii': ('0 0 1 c\u00e9', 'bad-target'),
    'dot': ('0 0 0 .', fields(0, 0, 0, '.')),
    'relative': ('0 0 1 desk', fields(0, 0, 1, 'desk')),
    'hyphen_start': ('0 0 1 -ab', fields(0, 0, 1, '-ab')),
    'hyphen_end': ('0 0 1 ab-', fields(0, 0, 1, 'ab-')),
    'label_63': ('0 0 1 ' + 'a' * 63, fields(0, 0, 1, 'a' * 63)),
    'label_64': ('0 0 1 ' + 'a' * 64, 'bad-target'),
    'wire_255': ('0 0 1 ' + '.'.join(['a'] * 127), fields(0, 0, 1, '.'.join(['a'] * 127))),
    'wire_257': ('0 0 1 ' + '.'.join(['a'] * 128), 'bad-target'),
    'wire_four_ok': ('0 0 1 ' + '.'.join(['a' * 63] * 3 + ['a' * 61]),
                     fields(0, 0, 1, '.'.join(['a' * 63] * 3 + ['a' * 61]))),
    'wire_four_over': ('0 0 1 ' + '.'.join(['a' * 63] * 3 + ['a' * 62]), 'bad-target'),
    'port_zero_weight_zero': ('0 0 0 .', fields(0, 0, 0, '.')),
    'port_1024': ('0 0 1024 a', fields(0, 0, 1024, 'a')),
    'max': ('65535 65535 65535 a', fields(65535, 65535, 65535, 'a')),
    'first_error': ('0 nope 65536 bad_name', 'bad-weight'),
    'bom': ('\ufeff0 0 1 a', 'bad-priority'),
}


def make_test(data, expected):
    def test(self):
        encoded = data.encode('utf-8') if isinstance(data, str) else data
        if expected.startswith('bad-') or expected in ('too-large', 'extra-line'):
            self.assertEqual(parse(encoded), ('error ' + expected + '\n', 1))
        else:
            self.assertEqual(parse(encoded), (expected, 0))
    return test


for name, (data, expected) in cases.items():
    setattr(Tests, 'test_' + name, make_test(data, expected))

if __name__ == '__main__':
    unittest.main()
