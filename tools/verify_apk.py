#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 APK 签名 —— v2(APK Signature Scheme v2) 与 v1(JAR) 摘要。

纯标准库，可在 CI 里跑：

    python tools/verify_apk.py 输出.apk
    python tools/verify_apk.py 输出.apk --allow-v1-only

v2 校验内容（对照 AOSP apksig）：
  * APK Signing Block 结构：uint64 size / uint64 pair 长度 / uint32 ID / value
  * 摘要记录里的算法 ID 与签名算法一致（0x0103 = RSASSA-PKCS1-v1_5 + SHA-256）
  * RSA 签名覆盖 signed data
  * 内容摘要：Signing Block 起点之前的全部字节 + Central Directory + EOCD，
    EOCD 的 CD 偏移字段改写为 Block 起点；按 1 MB 分块（0xa5 / 0x5a 前缀）

v1 只校验 MANIFEST.MF 各条目摘要与 CERT.SF 的 Digest-Manifest，
不展开校验 PKCS#7 签名（有 v2 时平台也只认 v2）。
"""
import argparse
import base64
import hashlib
import os
import re
import struct
import sys
import zipfile

MAGIC = b'APK Sig Block 42'
V2_ID = 0x7109871a
ALG_RSA_PKCS1_SHA256 = 0x0103
CHUNK = 1 << 20


# ------------------------------------------------------------------ DER
def _der(b, i=0):
    tag = b[i]
    i += 1
    length = b[i]
    i += 1
    if length & 0x80:
        n = length & 0x7f
        length = int.from_bytes(b[i:i + n], 'big')
        i += n
    return tag, b[i:i + length], i + length


def _spki_pubkey(spki):
    _, seq, _ = _der(spki)
    _, _, off = _der(seq)                 # AlgorithmIdentifier
    _, bits, _ = _der(seq, off)           # BIT STRING
    _, rsa, _ = _der(bits[1:])            # PKCS#1 RSAPublicKey
    _, nbytes, off = _der(rsa)
    _, ebytes, _ = _der(rsa, off)
    return int.from_bytes(nbytes, 'big'), int.from_bytes(ebytes, 'big')


def _rsa_pkcs1_verify(n, e, sig, msg, digest_info):
    size = (n.bit_length() + 7) // 8
    em = pow(int.from_bytes(sig, 'big'), e, n).to_bytes(size, 'big')
    tail = b'\x00' + digest_info + hashlib.sha256(msg).digest()
    return em.startswith(b'\x00\x01') and em.endswith(tail)


# ------------------------------------------------------------------ v2
def _u32(b, p):
    return struct.unpack_from('<I', b, p)[0]


def _lp(b, p):
    n = _u32(b, p)
    if p + 4 + n > len(b):
        raise ValueError('length-prefixed field overruns buffer')
    return b[p + 4:p + 4 + n], p + 4 + n


def _pair(b, p):
    size = _u32(b, p)
    alg = _u32(b, p + 4)
    data, end = _lp(b, p + 8)
    if size != 8 + len(data):
        raise ValueError('ID-value pair size mismatch')
    return alg, data, end


def content_digest(*segments):
    """APK v2 的内容摘要（1 MB 分块，0xa5 / 0x5a 前缀）。"""
    chunks = []
    for seg in segments:
        for i in range(0, len(seg), CHUNK):
            chunks.append(seg[i:i + CHUNK])
    md = hashlib.sha256(b'\x5a' + struct.pack('<I', len(chunks)))
    for chunk in chunks:
        md.update(hashlib.sha256(b'\xa5' + struct.pack('<I', len(chunk)) + chunk).digest())
    return md.digest()


def verify_v2(raw):
    """返回 dict；没有 v2 块时返回 {'present': False}。"""
    eocd = raw.rfind(b'PK\x05\x06')
    if eocd < 0:
        raise ValueError('not a ZIP/APK (no EOCD)')
    cd_size, cd_off = struct.unpack_from('<II', raw, eocd + 12)
    if raw[cd_off - 16:cd_off] != MAGIC:
        return {'present': False}
    size2 = struct.unpack_from('<Q', raw, cd_off - 24)[0]
    start = cd_off - 8 - size2
    if start < 0 or struct.unpack_from('<Q', raw, start)[0] != size2:
        return {'present': True, 'ok': False, 'error': 'APK Signing Block 的 size 字段不一致'}

    pos, end = start + 8, cd_off - 24
    v2 = None
    while pos < end:
        pair_size = struct.unpack_from('<Q', raw, pos)[0]
        pid = _u32(raw, pos + 8)
        if pid == V2_ID:
            v2 = raw[pos + 12:pos + 8 + pair_size]
        pos += 8 + pair_size
    if pos != end:
        return {'present': True, 'ok': False, 'error': 'ID-value pair 未对齐到块尾'}
    if v2 is None:
        return {'present': True, 'ok': False, 'error': '块内没有 v2 签名(ID 0x7109871a)'}

    try:
        signers, _ = _lp(v2, 0)
        signer, p = _lp(signers, 0)
        if p != len(signers):
            raise ValueError('signer 序列末尾有多余字节')
        signed, q = _lp(signer, 0)
        sigs, q = _lp(signer, q)
        spki, q = _lp(signer, q)
        if q != len(signer):
            raise ValueError('signer 内有多余字节')
        alg_sig, sig, _ = _pair(sigs, 0)
        digests, s = _lp(signed, 0)
        certs, s = _lp(signed, s)
        alg_dig, digest, _ = _pair(digests, 0)
    except ValueError as exc:
        return {'present': True, 'ok': False, 'error': 'v2 结构解析失败: %s' % exc}

    n, e = _spki_pubkey(spki)
    digest_info = bytes.fromhex('3031300d060960864801650304020105000420')
    sig_ok = alg_sig == ALG_RSA_PKCS1_SHA256 and _rsa_pkcs1_verify(n, e, sig, signed, digest_info)

    eocd_digest = bytearray(raw[eocd:])
    struct.pack_into('<I', eocd_digest, 16, start)
    calc = content_digest(raw[:start], raw[cd_off:cd_off + cd_size], bytes(eocd_digest))
    digest_ok = alg_dig == ALG_RSA_PKCS1_SHA256 and calc == digest

    real_cd_off = struct.unpack_from('<I', raw, eocd + 16)[0]
    return {
        'present': True,
        'ok': bool(sig_ok and digest_ok and real_cd_off == cd_off),
        'sig_alg': alg_sig,
        'sig_ok': sig_ok,
        'digest_ok': digest_ok,
        'eocd_ok': real_cd_off == cd_off,
        'cert_bytes': len(certs),
        'block_offset': start,
    }


# ------------------------------------------------------------------ v1
def verify_v1(zf):
    names = zf.namelist()
    if 'META-INF/MANIFEST.MF' not in names:
        return {'present': False}
    manifest = zf.read('META-INF/MANIFEST.MF')
    bad, checked = [], 0
    for section in [s for s in manifest.split(b'\r\n\r\n') if s.strip()]:
        m = re.search(br'Name: (.+)', section)
        if not m:
            continue
        name = m.group(1).strip().decode()
        want = re.search(br'SHA1-Digest: (.+)', section).group(1).strip().decode()
        if name not in names:
            bad.append(name)
            continue
        got = base64.b64encode(hashlib.sha1(zf.read(name)).digest()).decode()
        checked += 1
        if got != want:
            bad.append(name)
    sf_ok = None
    if 'META-INF/CERT.SF' in names:
        sf = zf.read('META-INF/CERT.SF')
        m = re.search(br'SHA1-Digest-Manifest: (.+)', sf)
        if m:
            sf_ok = base64.b64decode(m.group(1).strip()) == hashlib.sha1(manifest).digest()
    return {'present': True, 'entries': checked, 'mismatch': bad, 'sf_ok': sf_ok,
            'ok': not bad and sf_ok is not False}


def verify(path, allow_v1_only=False):
    with open(path, 'rb') as f:
        raw = f.read()
    zf = zipfile.ZipFile(path)
    v2 = verify_v2(raw)
    v1 = verify_v1(zf)
    ok = bool(v1.get('ok')) or bool(v2.get('ok'))
    if v2.get('present'):
        ok = bool(v2.get('ok'))
    elif not allow_v1_only:
        ok = False
    return ok, v2, v1


def main(argv=None):
    ap = argparse.ArgumentParser(description='校验 APK 的 v1/v2 签名')
    ap.add_argument('apk')
    ap.add_argument('--allow-v1-only', action='store_true', help='没有 v2 块时接受纯 v1 签名')
    args = ap.parse_args(argv)

    ok, v2, v1 = verify(args.apk, args.allow_v1_only)
    print('APK: %s (%d 字节)' % (args.apk, os.path.getsize(args.apk)))
    if v2.get('present'):
        if 'error' in v2:
            print('  v2: FAIL  %s' % v2['error'])
        else:
            print('  v2: %s  sig=0x%04x(%s) digest(%s) eocd(%s)' % (
                'PASS' if v2['ok'] else 'FAIL', v2['sig_alg'],
                'ok' if v2['sig_ok'] else 'bad',
                'ok' if v2['digest_ok'] else 'bad',
                'ok' if v2['eocd_ok'] else 'bad'))
    else:
        print('  v2: 不存在%s' % ('' if args.allow_v1_only else '（默认视为失败）'))
    if v1.get('present'):
        print('  v1: %s  %d 个条目%s%s' % (
            'PASS' if v1['ok'] else 'FAIL', v1['entries'],
            '' if v1['mismatch'] else '',
            ('  摘要不符: %s' % ', '.join(v1['mismatch'][:5])) if v1['mismatch'] else ''))
    else:
        print('  v1: 不存在')
    print('结果: %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
