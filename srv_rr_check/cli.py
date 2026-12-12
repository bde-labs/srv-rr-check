"""Validate one saved SRV RDATA line."""

import sys


def parse(data):
    if len(data) > 2048:
        return 'error too-large\n', 1
    if b'\0' in data:
        return 'error bad-encoding\n', 1
    try:
        line = data.decode('utf-8')
    except UnicodeDecodeError:
        return 'error bad-encoding\n', 1
    if line.endswith('\r\n'):
        line = line[:-2]
    elif line.endswith(('\r', '\n')):
        line = line[:-1]
    if '\r' in line or '\n' in line:
        return 'error extra-line\n', 1
    tokens = line.replace('\t', ' ').split(' ')
    tokens = [token for token in tokens if token]
    if tokens and len(tokens[0]) == 3 and all(
        'a' <= c <= 'z' or 'A' <= c <= 'Z' for c in tokens[0]
    ) and tokens[0].lower() == 'srv':
        tokens.pop(0)
    if len(tokens) != 4 or tokens[3].startswith(('"', "'")):
        return 'error bad-shape\n', 1
    numbers = []
    for name, token in zip(('priority', 'weight', 'port'), tokens[:3]):
        if not 1 <= len(token) <= 5 or not all('0' <= c <= '9' for c in token):
            return 'error bad-' + name + '\n', 1
        value = int(token)
        if value > 65535:
            return 'error bad-' + name + '\n', 1
        numbers.append(value)
    target = tokens[3]
    if target != '.':
        labels = target[:-1].split('.') if target.endswith('.') else target.split('.')
        if (sum(len(label) + 1 for label in labels) + 1 > 255 or
            any(not 1 <= len(label) <= 63 or
                any(not ('a' <= c <= 'z' or 'A' <= c <= 'Z' or
                         '0' <= c <= '9' or c == '-') for c in label)
                for label in labels)):
            return 'error bad-target\n', 1
    return ('priority: {}\nweight: {}\nport: {}\ntarget: {}\n'.format(
        *numbers, target), 0)


def main(argv=None, opener=open):
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) == 1 and argv[0] in ('-h', '--help'):
        print('usage: srv-rr-check <file>')
        return 0
    if (len(argv) != 1 or not argv[0] or argv[0].startswith('-') or
        any(c in argv[0] for c in ('\n', '\r', '\0'))):
        print('srv-rr-check: usage error', file=sys.stderr)
        return 2
    try:
        with opener(argv[0], 'rb') as source:
            data = source.read(2049)
    except OSError:
        print('srv-rr-check: unreadable', file=sys.stderr)
        return 2
    output, status = parse(data)
    sys.stdout.write(output)
    return status


if __name__ == '__main__':
    sys.exit(main())
