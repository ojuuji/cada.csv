import csv
import os
import sys
import string


ALPHABET = '-_' + string.digits + string.ascii_lowercase + string.ascii_uppercase


def encode_ts(n):
    if n == 0:
        return ALPHABET[0]
    result = []
    while n:
        result.append(ALPHABET[n & 0x3F])  # n % 64
        n >>= 6                            # n //= 64
    return ''.join(reversed(result))


def decode_ts(s):
    result = 0
    for char in s:
        result = (result << 6) | ALPHABET.index(char)  # * 64 + index
    return result


if __name__ == '__main__':
    reader = csv.reader(sys.stdin)
    writer = csv.writer(sys.stdout, lineterminator='\n')

    for row in reader:
        path = f'{sys.argv[1]}/{row[2]}'
        ts = os.stat(path).st_mtime_ns // 100
        ts_encoded = encode_ts(ts)
        # assert decode_ts(ts_encoded) == ts
        row.append(ts_encoded)
        writer.writerow(row)
