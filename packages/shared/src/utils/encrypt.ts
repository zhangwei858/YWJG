/**
 * AES 加密工具（共享模块，前端备用，目前登录直接走 HTTPS 明文提交）
 * Demo 阶段不启用前端加密，仅保留工具类供后续使用。
 */
// 预留接口
export async function encryptForLogin(password: string): Promise<string> {
  return password
}
