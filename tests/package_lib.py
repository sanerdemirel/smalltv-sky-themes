"""Reads a .stheme package for the tests: its entries as [(path, payload)] in file order (the container of smalltv-mod: "STH1", a
header of two 16-bit numbers, then for each entry the size of its path, the size of its payload, the path and the payload)."""
import struct

MAX_PACKAGE = 3 * 1024 * 1024      # the firmware's limit for a whole package
MAX_ENTRIES = 256


def read_package(data):
    """The entries of a .stheme as [(path, payload)] in file order. Strict: the container must be exactly right."""
    if len(data) > MAX_PACKAGE:
        raise ValueError('the package is larger than 3 MiB')
    if len(data) < 8 or data[:4] != b'STH1':
        raise ValueError('not a .stheme package (it does not start with STH1)')
    count, reserved = struct.unpack_from('<HH', data, 4)
    if reserved != 0:
        raise ValueError('not a valid package: the reserved header field is not zero')
    if not 1 <= count <= MAX_ENTRIES:
        raise ValueError('not a valid package: %d entries (1 to %d are allowed)' % (count, MAX_ENTRIES))
    entries, pos = [], 8
    for _ in range(count):
        if pos + 6 > len(data):
            raise ValueError('not a valid package: it ends inside an entry header')
        name_size, size = struct.unpack_from('<HI', data, pos)
        pos += 6
        if pos + name_size + size > len(data):
            raise ValueError('not a valid package: it ends inside an entry')
        path = data[pos:pos + name_size].decode('ascii')
        pos += name_size
        entries.append((path, data[pos:pos + size]))
        pos += size
    if pos != len(data):
        raise ValueError('not a valid package: %d bytes after the last entry' % (len(data) - pos))
    return entries
