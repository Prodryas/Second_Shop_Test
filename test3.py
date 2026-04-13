import base64
import io
import pytest
import requests
import allure
import cv2
import numpy as np
import pytesseract
from PIL import Image
import subprocess
import sys
import os
import time

# ==================== 配置 ====================
BASE_URL = "http://localhost:9321"          # 后端地址，根据实际情况修改
TESSERACT_PATH = r'D:\PythonSoftware\Tesseract-OCR\tesseract.exe'  # 你的 Tesseract 安装路径

pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

VALID_USER = {
    "accountNumber": "13555555555",
    "userPassword": "123456"
}

# ==================== 增强版 OCR 识别函数 ====================
def recognize_captcha(base64_img: str) -> str:
    """增强版 OCR 识别（放大 + 自适应阈值 + 去噪）"""
    try:
        if base64_img.startswith('data:image'):
            base64_img = base64_img.split(',')[1]
        img_data = base64.b64decode(base64_img)
        img = Image.open(io.BytesIO(img_data))
        cv_img = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        height, width = gray.shape
        gray = cv2.resize(gray, (width * 2, height * 2), interpolation=cv2.INTER_CUBIC)
        thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                       cv2.THRESH_BINARY, 11, 2)
        kernel = np.ones((1, 1), np.uint8)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
        custom_config = r'--oem 3 --psm 8 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
        code = pytesseract.image_to_string(thresh, config=custom_config).strip()
        return code
    except Exception as e:
        print(f"OCR 识别失败: {e}")
        return ""

def get_valid_captcha(max_retries=3):
    """获取验证码并识别，返回 (token, code)，带重试和调试打印"""
    for attempt in range(max_retries):
        resp = requests.get(f"{BASE_URL}/user/captcha")
        if resp.status_code != 200:
            print(f"[尝试 {attempt+1}] 获取验证码失败，HTTP {resp.status_code}")
            continue
        data = resp.json()
        token = data.get("token")
        img_base64 = data.get("captcha")
        if not token or not img_base64:
            print(f"[尝试 {attempt+1}] 响应缺少 token 或 captcha")
            continue
        code = recognize_captcha(img_base64)
        print(f"[尝试 {attempt+1}] 识别出的 code: '{code}'")
        if code:
            return token, code
    return None, None

# ==================== 测试类 ====================
@allure.feature("用户模块")
class TestUserModule:

    @allure.story("获取验证码")
    def test_get_captcha(self):
        with allure.step("发送 GET /user/captcha 请求"):
            resp = requests.get(f"{BASE_URL}/user/captcha")
        with allure.step("验证响应"):
            assert resp.status_code == 200
            data = resp.json()
            assert "captcha" in data
            assert "token" in data
            assert data["captcha"].startswith("data:image/jpeg;base64,")

    @allure.story("用户登录-成功")
    def test_login_success(self):
        """增加重试机制：最多尝试 3 次登录"""
        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            with allure.step(f"获取验证码并识别 (第 {attempt} 次尝试)"):
                token, code = get_valid_captcha()
                print(f"\n[第 {attempt} 次] token: {token}, code: {code}")
                if not token or not code:
                    if attempt == max_attempts:
                        pytest.fail("获取验证码失败，无法继续测试")
                    else:
                        print("获取验证码失败，重新尝试...")
                        time.sleep(1)
                        continue

            payload = {
                "accountNumber": VALID_USER["accountNumber"],
                "userPassword": VALID_USER["userPassword"],
                "code": code,
                "token": token
            }
            with allure.step(f"发送登录请求 (第 {attempt} 次)"):
                resp = requests.post(f"{BASE_URL}/user/login", json=payload)
            data = resp.json()
            print(f"[登录响应] status_code: {data.get('status_code')}, msg: {data.get('msg')}")

            if data.get("status_code") == 1:
                assert "shUserId" in resp.cookies
                return  # 登录成功，退出测试
            else:
                if attempt == max_attempts:
                    pytest.fail(f"登录失败，后端返回: {data.get('msg')}")
                else:
                    print("验证码错误，重新获取并重试...")
                    time.sleep(1)

    @allure.story("用户登录-异常场景")
    @pytest.mark.parametrize("scenario", [
        {"name": "错误密码", "pwd": "wrong", "expected_msg": "账号或密码错误"},
        {"name": "错误验证码", "code": "WRONG", "expected_msg": "验证码错误"},
        {"name": "缺少token", "token": None, "expected_msg": "验证码错误"},
    ])
    def test_login_failure(self, scenario):
        token = None
        code = None
        if scenario["name"] == "错误密码":
            token, code = get_valid_captcha()
            assert token is not None and code, "获取验证码失败，无法执行测试"
        elif scenario["name"] == "错误验证码":
            token, _ = get_valid_captcha()
            code = scenario["code"]
        elif scenario["name"] == "缺少token":
            token = None
            code = "1111"
        payload = {
            "accountNumber": VALID_USER["accountNumber"],
            "userPassword": scenario.get("pwd", VALID_USER["userPassword"]),
            "code": code,
            "token": token
        }
        with allure.step(f"发送登录请求：{scenario['name']}"):
            resp = requests.post(f"{BASE_URL}/user/login", json=payload)
        with allure.step("验证返回错误"):
            assert resp.status_code == 200
            data = resp.json()
            assert data["status_code"] == 0
            assert scenario["expected_msg"] in data.get("msg", "")


@allure.feature("闲置商品模块")
class TestIdleItemModule:

    @allure.story("组合搜索")
    @pytest.mark.parametrize("keyword, category, expected_name_contains, expected_label", [
        ("短裙", 1, "短裙", 1),
        ("", 1, None, 1),
        ("短裙", None, "短裙", None),
        ("不存在的商品", None, None, None),
    ])
    def test_search_idle_items(self, keyword, category, expected_name_contains, expected_label):
        params = {"keyword": keyword, "page": 1, "size": 6}
        if category is not None:
            params["category"] = category
        resp = requests.get(f"{BASE_URL}/idle/search", params=params)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status_code"] == 1
        page_data = data["data"]
        assert "list" in page_data
        assert "count" in page_data
        items = page_data["list"]
        if expected_name_contains is not None:
            if not items:
                pytest.fail(f"期望有包含 '{expected_name_contains}' 的商品，但结果为空")
            matched = any(expected_name_contains in item.get("idleName", "") for item in items)
            assert matched, f"没有商品名称包含 '{expected_name_contains}'"
        if expected_label is not None:
            if not items:
                pytest.fail(f"期望分类为 {expected_label} 的商品，但结果为空")
            for item in items:
                assert item.get("idleLabel") == expected_label

    @allure.story("分页功能")
    def test_pagination(self):
        params = {"page": 2, "size": 3}
        resp = requests.get(f"{BASE_URL}/idle/search", params=params)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status_code"] == 1
        page_data = data["data"]
        assert len(page_data["list"]) <= 3


# ==================== 自动生成 Allure 报告 ====================
if __name__ == "__main__":
    # 运行测试
    result_code = pytest.main(["-s", "-v", "--alluredir=./allure-results", __file__])

    # 尝试生成 Allure 报告
    allure_cmd = "allure"
    try:
        subprocess.run([allure_cmd, "--version"], capture_output=True, check=True)
    except (subprocess.SubprocessError, FileNotFoundError):
        print("\n[警告] 未找到 allure 命令，请确保已安装 Allure 并将其添加到系统 PATH 中。")
        print("报告生成已跳过。你可以手动运行以下命令生成报告：")
        print("  allure generate ./allure-results -o ./allure-report --clean")
        print("  allure open ./allure-report")
        sys.exit(result_code)

    print("\n[生成报告] 正在生成 Allure HTML 报告...")
    generate_cmd = [allure_cmd, "generate", "./allure-results", "-o", "./allure-report", "--clean"]
    subprocess.run(generate_cmd, check=True)

    print("[生成报告] 正在打开报告...")
    open_cmd = [allure_cmd, "open", "./allure-report"]
    subprocess.run(open_cmd, check=True)

    print(f"\n[完成] 报告已生成并保存在：{os.path.abspath('./allure-report')}")
    sys.exit(result_code)