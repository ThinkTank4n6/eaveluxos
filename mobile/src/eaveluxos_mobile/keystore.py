# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Encryption for saved secrets with a key the phone itself makes and keeps.

Android: an AES-256-GCM key in the Android Keystore. iPhone: an elliptic curve
key in the Secure Enclave (in the Keychain where there is none, as on some
simulated iPhones), with Apple's ECIES, which encrypts with AES-GCM. Neither
key can be read out or goes into a backup, so a copy of the app's files is no
use without this phone.

Both have the encrypt and decrypt that secretbox.py uses.
"""
import sys

NAME = "com.thinktankforensics.eaveluxos.secrets"


class AndroidKey:
    def __init__(self):
        from java import jclass
        self.cipher = jclass("javax.crypto.Cipher")
        self.gcm = jclass("javax.crypto.spec.GCMParameterSpec")
        store = jclass("java.security.KeyStore").getInstance("AndroidKeyStore")
        store.load(None)
        if not store.containsAlias(NAME):
            use = jclass("android.security.keystore.KeyProperties")
            spec = jclass("android.security.keystore.KeyGenParameterSpec$Builder")(
                NAME, use.PURPOSE_ENCRYPT | use.PURPOSE_DECRYPT)
            spec.setBlockModes("GCM").setEncryptionPaddings("NoPadding").setKeySize(256)
            spec.setRandomizedEncryptionRequired(False)      # secretbox.py makes a new random nonce each time
            maker = jclass("javax.crypto.KeyGenerator").getInstance("AES", "AndroidKeyStore")
            maker.init(spec.build())
            maker.generateKey()
        self.key = store.getKey(NAME, None)

    def _run(self, mode, nonce, data, name):
        c = self.cipher.getInstance("AES/GCM/NoPadding")
        c.init(mode, self.key, self.gcm(128, nonce))
        c.updateAAD(name)
        return bytes(c.doFinal(data))

    def encrypt(self, nonce: bytes, data: bytes, name: bytes) -> bytes:
        return self._run(self.cipher.ENCRYPT_MODE, nonce, data, name)

    def decrypt(self, nonce: bytes, data: bytes, name: bytes) -> bytes:
        return self._run(self.cipher.DECRYPT_MODE, nonce, data, name)


class IPhoneKey:
    NOT_FOUND = -25300          # errSecItemNotFound

    def __init__(self):
        from ctypes import POINTER, c_int32, c_long, c_ulong
        from rubicon.objc import objc_id
        from rubicon.objc.runtime import load_library
        self.lib = load_library("Security")
        out = POINTER(objc_id)
        for name, result, takes in (
                ("SecItemCopyMatching", c_int32, [objc_id, out]),
                ("SecAccessControlCreateWithFlags", objc_id, [objc_id, objc_id, c_ulong, out]),
                ("SecKeyCreateRandomKey", objc_id, [objc_id, out]),
                ("SecKeyCopyPublicKey", objc_id, [objc_id]),
                ("SecKeyCreateEncryptedData", objc_id, [objc_id, objc_id, objc_id, out]),
                ("SecKeyCreateDecryptedData", objc_id, [objc_id, objc_id, objc_id, out])):
            f = getattr(self.lib, name)
            f.restype, f.argtypes = result, takes
        self.how = self._const("kSecKeyAlgorithmECIESEncryptionCofactorVariableIVX963SHA256AESGCM")
        self.key = self._find() or self._make()
        self.public = self._made("SecKeyCopyPublicKey", self.key)

    def _const(self, name):
        from rubicon.objc import objc_const
        return str(objc_const(self.lib, name))

    def _dict(self, d):
        from rubicon.objc import ns_from_py
        return ns_from_py({self._const(k): v for k, v in d.items()})

    def _made(self, function, *args, says_why=False):
        from ctypes import byref
        from rubicon.objc import ObjCInstance, ns_from_py, objc_id
        why = objc_id()
        got = getattr(self.lib, function)(*[a if isinstance(a, int) else ns_from_py(a) for a in args], *([byref(why)] if says_why else []))
        if not got.value:
            raise OSError(f"{function}: {ObjCInstance(why)}")
        return ObjCInstance(got, _implicitly_owned=True)

    def _find(self):
        from ctypes import byref
        from rubicon.objc import ObjCInstance, objc_id
        got = objc_id()
        status = self.lib.SecItemCopyMatching(self._dict({
            "kSecClass": self._const("kSecClassKey"), "kSecAttrApplicationTag": NAME.encode(),
            "kSecAttrKeyClass": self._const("kSecAttrKeyClassPrivate"), "kSecReturnRef": True}), byref(got))
        if status == self.NOT_FOUND:
            return None
        if status:
            raise OSError(f"The iPhone's Keychain answered {status}.")
        return ObjCInstance(got, _implicitly_owned=True)

    def _make(self):
        when = self._const("kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly")      # (not in backups for another phone)
        kind = {"kSecAttrKeyType": self._const("kSecAttrKeyTypeECSECPrimeRandom"), "kSecAttrKeySizeInBits": 256}
        keep = {"kSecAttrIsPermanent": True, "kSecAttrApplicationTag": NAME.encode()}
        try:
            access = self._made("SecAccessControlCreateWithFlags", None, when, 1 << 30, says_why=True)   # private key usage
            return self._made("SecKeyCreateRandomKey", self._dict({
                **kind, "kSecAttrTokenID": self._const("kSecAttrTokenIDSecureEnclave"),
                "kSecPrivateKeyAttrs": self._dict({**keep, "kSecAttrAccessControl": access})}), says_why=True)
        except OSError:
            return self._made("SecKeyCreateRandomKey", self._dict({
                **kind, "kSecPrivateKeyAttrs": self._dict({**keep, "kSecAttrAccessible": when})}), says_why=True)

    def encrypt(self, nonce: bytes, data: bytes, name: bytes) -> bytes:
        # (ECIES makes its own new key each time; the name goes inside, where decrypt checks it)
        from rubicon.objc import py_from_ns
        return py_from_ns(self._made("SecKeyCreateEncryptedData", self.public, self.how,
                                     len(name).to_bytes(2, "big") + name + data, says_why=True))

    def decrypt(self, nonce: bytes, data: bytes, name: bytes) -> bytes:
        from rubicon.objc import py_from_ns
        plain = py_from_ns(self._made("SecKeyCreateDecryptedData", self.key, self.how, data, says_why=True))
        head = len(name).to_bytes(2, "big") + name
        if not plain.startswith(head):
            raise ValueError("another value's")
        return plain[len(head):]


def phone_key():
    """This phone's key, tried once; None on a computer. An error here stops
    the app: on a phone, secrets are never saved readable."""
    if hasattr(sys, "getandroidapilevel"):
        key = AndroidKey()
    elif sys.platform == "ios":
        key = IPhoneKey()
    else:
        return None
    if key.decrypt(b"n" * 12, key.encrypt(b"n" * 12, b"test", b"name"), b"name") != b"test":
        raise OSError("The phone's own encryption gave back something else.")
    return key
