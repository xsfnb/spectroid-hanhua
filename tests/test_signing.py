# -*- coding: utf-8 -*-
"""签名相关单元测试：v2 结构/签名/摘要、v1 摘要、可重复构建、--no-v2、防篡改。

用 1024 位测试密钥（只为速度，产物不入库），不依赖任何私有 APK。
"""
import os
import shutil
import sys
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import signing          # noqa: E402
import verify_apk       # noqa: E402

WORK = os.path.join(ROOT, 'tests', '_work')


def make_apk(path):
    """构造一个最小可签名的 APK（内容任意，签名流程与真实包一致）。"""
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('AndroidManifest.xml', b'\x03\x00\x08\x00manifest' * 8)
        zf.writestr('classes.dex', b'dex\n035\x00' + b'\x00' * 64)
        zf.writestr('resources.arsc', b'\x02\x00\x0c\x00' + b'\x00' * 128)
        zf.writestr('res/layout.xml', b'\x03\x00\x08\x00' + b'\x11' * 32)


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def write(path, data):
    with open(path, 'wb') as f:
        f.write(data)


class SigningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shutil.rmtree(WORK, ignore_errors=True)
        os.makedirs(WORK, exist_ok=True)
        cls.src = os.path.join(WORK, 'src.apk')
        make_apk(cls.src)
        cls.priv = signing.gen_rsa(1024)
        cls.cert, cls.serial, cls.spki = signing.build_cert_and_spki(cls.priv)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(WORK, ignore_errors=True)

    def out(self, name):
        return os.path.join(WORK, name)

    def sign(self, dst, make_v2=True):
        return signing.assemble(self.src, {}, [], self.priv, self.cert, self.serial,
                                self.spki, dst, make_v2=make_v2)

    def test_v2_is_spec_compliant(self):
        dst = self.out('v2.apk')
        self.sign(dst)
        ok, v2, v1 = verify_apk.verify(dst)
        self.assertTrue(v2['present'], 'v2 块缺失')
        self.assertTrue(v2['sig_ok'], 'v2 签名校验失败')
        self.assertTrue(v2['digest_ok'], 'v2 内容摘要不匹配')
        self.assertTrue(v2['eocd_ok'], 'EOCD 的 CD 偏移不对')
        self.assertTrue(v1['ok'], 'v1 摘要校验失败')
        self.assertTrue(ok)

    def test_v1_manifest_covers_all_entries(self):
        dst = self.out('v1.apk')
        self.sign(dst)
        _, _, v1 = verify_apk.verify(dst, allow_v1_only=True)
        self.assertEqual(v1['entries'], 4)
        self.assertEqual(v1['mismatch'], [])
        self.assertTrue(v1['sf_ok'])

    def test_build_is_deterministic(self):
        a, b = self.out('a.apk'), self.out('b.apk')
        self.sign(a)
        self.sign(b)
        self.assertEqual(read(a), read(b))

    def test_certificate_is_stable_for_same_key(self):
        cert2, serial2, _ = signing.build_cert_and_spki(self.priv)
        self.assertEqual(cert2, self.cert)
        self.assertEqual(serial2, self.serial)

    def test_no_v2_flag(self):
        dst = self.out('v1only.apk')
        self.sign(dst, make_v2=False)
        _, v2, v1 = verify_apk.verify(dst, allow_v1_only=True)
        self.assertFalse(v2['present'])
        self.assertTrue(v1['ok'])
        self.assertNotIn(b'APK Sig Block 42', read(dst))

    def test_tampered_signature_is_rejected(self):
        dst = self.out('tampered.apk')
        self.sign(dst)
        raw = bytearray(read(dst))
        eocd = raw.rfind(b'PK\x05\x06')
        cd_off = int.from_bytes(raw[eocd + 16:eocd + 20], 'little')
        size2 = int.from_bytes(raw[cd_off - 24:cd_off - 16], 'little')
        block_start = cd_off - 8 - size2
        raw[block_start + 40] ^= 0xFF      # 改坏签名块（不动 zip 结构）
        write(dst, raw)
        ok, v2, _ = verify_apk.verify(dst)
        self.assertFalse(ok)
        self.assertFalse(v2.get('sig_ok', False))


if __name__ == '__main__':
    unittest.main()
