import os
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from araradock import memory

# Frames of 1920x1080, each copied once, with something small that stays between them, as when
# windows are previewed. Prints the KiB of heap in RAM before and after the release.
FRAMES = '''
import ctypes
from araradock import memory
libc = ctypes.CDLL(None)
libc.malloc.restype = ctypes.c_void_p
libc.malloc.argtypes = [ctypes.c_size_t]
libc.free.argtypes = [ctypes.c_void_p]

def block(size):
    at = libc.malloc(size)
    ctypes.memset(at, 1, size)
    return at

def heap():
    total, inside = 0, False
    with open('/proc/self/smaps') as lines:
        for words in map(str.split, lines):
            if not words[0].endswith(':'):
                inside = words[-1] == '[heap]'
            elif inside and words[0] == 'Rss:':
                total += int(words[1])
    return total

for _ in range(12):
    image = block(1920 * 1080 * 4)
    copy = block(1920 * 1080 * 4)
    block(3000)
    libc.free(image)
    libc.free(copy)
before = heap()
memory.release()
print(before, heap())
'''


class MemoryTests(unittest.TestCase):
    def test_a_library_that_has_the_call(self):
        call = Mock()
        load = Mock(return_value=SimpleNamespace(malloc_trim=call))
        self.assertIs(memory.find(load), call)
        load.assert_called_once_with(None)  # The library in use, whatever its file is called.
        with patch.object(memory, 'trim', call):
            memory.release()
        call.assert_called_once_with(0)

    def test_without_the_call_nothing_happens(self):
        for load in (Mock(return_value=SimpleNamespace()), Mock(side_effect=OSError('no library'))):
            self.assertIsNone(memory.find(load))
        with patch.object(memory, 'trim', None), patch.object(memory, 'GLib') as glib:
            memory.release()
            memory.release_soon()
            glib.idle_add.assert_not_called()

    def test_asked_many_times_it_runs_once(self):
        with patch.object(memory, 'trim', Mock()) as trim, patch.object(memory, 'GLib') as glib, \
                patch.object(memory, 'pending', None):
            memory.release_soon()
            memory.release_soon()
            glib.idle_add.assert_called_once()
            trim.assert_not_called()
            self.assertFalse(glib.idle_add.call_args[0][0]())  # It does not repeat.
            trim.assert_called_once_with(0)
            memory.release_soon(busy=lambda: True)
            self.assertEqual(glib.idle_add.call_count, 2)
            self.assertFalse(glib.idle_add.call_args[0][0]())
            trim.assert_called_once_with(0)
            self.assertIsNone(memory.pending)

    @unittest.skipUnless(memory.trim and os.path.exists('/proc/self/smaps'), 'needs glibc on Linux')
    def test_the_memory_comes_back(self):
        # Settings of the allocator would change what is being tested.
        env = {name: value for name, value in os.environ.items()
               if not name.startswith('MALLOC_') and name != 'GLIBC_TUNABLES'}
        output = subprocess.run([sys.executable, '-c', FRAMES], env=env, check=True,
                                stdout=subprocess.PIPE).stdout
        before, after = map(int, output.split())
        if before < 12 * 1024:
            self.skipTest('this C library does not keep freed frames')
        self.assertLess(after, before - 8 * 1024)  # Two frames of 8 MiB stay.


if __name__ == '__main__':
    unittest.main()
