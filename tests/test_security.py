from core.security_manager import SecurityManager
import os

def test_encryption_cycle():
    sm = SecurityManager()
    
    # 模拟用户设置的密码和系统生成的盐值（盐值以后会存在数据库里）
    user_password = "MyVerySecretPassword2026"
    system_salt = os.urandom(16)
    
    print("--- 开始安全模块测试 ---")
    
    # 1. 测试密钥派生
    key = sm.derive_key(user_password, system_salt)
    print(f"[成功] 密钥已派生，长度: {len(key)} 字节")
    
    # 2. 测试加密
    original_name = "来访者-小王-2024"
    encrypted_blob = sm.encrypt_field(key, original_name)
    print(f"[成功] 字段已加密，加密后长度: {len(encrypted_blob)} 字节")
    
    # 3. 测试解密
    try:
        decrypted_name = sm.decrypt_field(key, encrypted_blob)
        print(f"[成功] 字段已解密: {decrypted_name}")
        
        if decrypted_name == original_name:
            print(">>> 验证通过：解密结果与原始数据完全一致！")
        else:
            print(">>> 验证失败：内容不匹配。")
            
    except Exception as e:
        print(f"[错误] 解密过程中出现异常: {e}")

if __name__ == "__main__":
    test_encryption_cycle()