# SPDX-License-Identifier: GPL-3.0-only
"""Checks for reversible resource editing and malformed-stream rejection."""
import random
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from nbt_textdb import compress,decompress,blocks
ROOT=Path(__file__).resolve().parents[1]

class TextDatabaseTests(unittest.TestCase):
    def test_bit_boundaries_and_binary_roundtrip(self):
        rng=random.Random(728)
        for length in (1,7,8,9,15,16,17,31,512,4097):
            data=rng.randbytes(length)
            for matches in (False,True):
                with self.subTest(length=length,matches=matches):
                    self.assertEqual(decompress(compress(data,matches)),data)

    def test_unicode_and_overlapping_matches(self):
        data=('Іі Її Єє Ґґ — %0 %1\t\n'*900).encode('utf-16le')
        encoded=compress(data)
        self.assertLess(len(encoded),len(data)//4)
        self.assertEqual(decompress(encoded),data)

    def test_long_distance_matches(self):
        rng=random.Random(95)
        part=rng.randbytes(2000)
        data=part+rng.randbytes(3000)+part
        self.assertEqual(decompress(compress(data)),data)

    def test_truncation_rejected(self):
        encoded=compress(b'Example with long repeating data '*100)
        for end in (4,5,10,len(encoded)-1):
            with self.subTest(end=end),self.assertRaises(ValueError):decompress(encoded[:end])

    def test_trailing_bytes_rejected(self):
        with self.assertRaises(ValueError):decompress(compress(b'hello')+b'\0')

    def test_all_original_languages_decode(self):
        data=(ROOT/'factory'/'bmw'/'text.db').read_bytes()
        decoded=blocks(data)
        self.assertEqual(len(decoded),33)
        self.assertIn('29224\tNastavení',decoded[28]['text'])
        self.assertIn('29224\tSettings',decoded[2]['text'])

    def test_built_variants(self):
        """run build_textdb.py first; checks the two variants NBT_Tool ships"""
        import zlib
        original=blocks((ROOT/'factory'/'bmw'/'text.db').read_bytes())
        for name,slot in (('text_uk_slot17_multi.db',17),('text_uk_inplace_v3.db',2)):
            path=ROOT/'build'/name
            if not path.exists(): self.skipTest('run build_textdb.py first')
            data=path.read_bytes()
            self.assertEqual(len(data),3910403)
            shipped=(ROOT.parent/'app'/name).read_bytes()
            self.assertEqual(data,shipped,name+' differs from the file in app/')
            after={b['slot']:b['text'] for b in blocks(data)}
            self.assertIn('29224\tНалаштування',after[slot])

if __name__=='__main__':unittest.main()
