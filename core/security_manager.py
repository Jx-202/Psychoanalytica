import os
import ctypes
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend

class SecurityManager:
    def __init__(self):
        self._master_key = None
        self._kek = None
        self._dek = None

    def secure_memory_wipe(self, target: bytearray):
        """利用ctypes强行覆写内存，销毁敏感字节数组"""
        if not isinstance(target, bytearray): return
        size = len(target)
        ptr = (ctypes.c_char * size).from_buffer(target)
        ctypes.memset(ptr, 0, size)

    def derive_key(self, password: str, salt: bytes) -> bytes:
        """将用户输入的字符串密码转化为高强度的32字节密钥"""
        # 将字符串转为 bytearray 以便后续擦除
        pw_bytes = bytearray(password.encode('utf-8'))
        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=600000, # 2026年算力基准：60万次迭代
            backend=default_backend()
        )
        key = kdf.derive(pw_bytes)
        
        # 立即从内存中抹除明文密码
        self.secure_memory_wipe(pw_bytes)
        return key

    def encrypt_field(self, key: bytes, plaintext: str) -> bytes:
        """加密小型字段（如化名、标签）。返回：nonce + tag + ciphertext"""
        aesgcm = AESGCM(key)
        nonce = os.urandom(12) # GCM 推荐 12 字节 nonce
        data = plaintext.encode('utf-8')
        ciphertext = aesgcm.encrypt(nonce, data, None)
        # 将 nonce 拼在密文前面，方便存储到数据库的一个字段里
        return nonce + ciphertext

    def decrypt_field(self, key: bytes, combined_data: bytes) -> str:
        """解密字段。输入：存储的 combined_bytes"""
        aesgcm = AESGCM(key)
        nonce = combined_data[:12]
        ciphertext = combined_data[12:]
        decrypted_data = aesgcm.decrypt(nonce, ciphertext, None)
        return decrypted_data.decode('utf-8')
    
    def initialize_new_vault(self, password: str):
        """首次创建保险柜时：生成随机DEK并用KEK封存"""
        salt = os.urandom(16)
        self._kek = self.derive_key(password, salt)
        
        # 生成真正的随机数据密钥
        self._dek = AESGCM.generate_key(bit_length=256)
        
        # 用 KEK 加密 DEK，准备存入数据库
        aesgcm = AESGCM(self._kek)
        nonce = os.urandom(12)
        encrypted_dek = aesgcm.encrypt(nonce, self._dek, None)
        
        return {
            "salt": salt,
            "nonce": nonce,
            "encrypted_dek": encrypted_dek
        }

    def unlock_vault(self, password: str, salt: bytes, nonce: bytes, encrypted_dek: bytes):
        """登录时：用密码还原 DEK"""
        self._kek = self.derive_key(password, salt)
        aesgcm = AESGCM(self._kek)
        try:
            self._dek = aesgcm.decrypt(nonce, encrypted_dek, None)
            return True
        except:
            return False

    def encrypt_data(self, plaintext: str) -> bytes:
        """所有业务数据均使用 DEK 加密"""
        aesgcm = AESGCM(self._dek)
        nonce = os.urandom(12)
        ciphertext = aesgcm.encrypt(nonce, plaintext.encode('utf-8'), None)
        return nonce + ciphertext

    def decrypt_data(self, combined_data: bytes) -> str:
        aesgcm = AESGCM(self._dek)
        nonce = combined_data[:12]
        ciphertext = combined_data[12:]
        return aesgcm.decrypt(nonce, ciphertext, None).decode('utf-8')
    
    def rotate_master_key(self, old_password: str, new_password: str, salt: bytes):
        """
        在不改变 DEK 的情况下，更换主密码（修改 KEK）
        实现 O(1) 复杂度的密码修改
        """
        if not self._dek:
            raise PermissionError("必须先解锁才能修改密码")
            
        # 1. 生成新的盐值和新的 KEK
        new_salt = os.urandom(16)
        new_kek = self.derive_key(new_password, new_salt)
        
        # 2. 用新的 KEK 重新封装当前的 DEK
        aesgcm = AESGCM(new_kek)
        new_nonce = os.urandom(12)
        new_encrypted_dek = aesgcm.encrypt(new_nonce, self._dek, None)
        
        # 3. 返回新的元数据，由 StorageEngine 更新到 VaultMeta 表
        return {
            "salt": new_salt,
            "nonce": new_nonce,
            "encrypted_dek": new_encrypted_dek
        }