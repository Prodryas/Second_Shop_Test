import pytest
import requests
import allure
import subprocess
import sys
import os

# ==================== 配置 ====================
BASE_URL = "http://localhost:9321"
VALID_USER = {
    "accountNumber": "13555555555",
    "userPassword": "123456"
}


# 根据你的实际安装路径修改
allure_cmd = r"D:\PythonSoftware\allure-2.39.0\allure-2.39.0\bin\allure.bat"  # Scoop 安装路径
# 或者手动安装的路径：r"D:\Tools\allure-2.39.0\bin\allure.bat"

# 生成报告
subprocess.run([allure_cmd, "generate", "./allure-results", "-o", "./allure-report", "--clean"])
subprocess.run([allure_cmd, "open", "./allure-report"])
def get_test_captcha():
    """获取测试模式的验证码（固定为1111）"""
    resp = requests.get(f"{BASE_URL}/user/captcha", params={"test": True})
    assert resp.status_code == 200
    data = resp.json()
    return data["token"], "1111"

# ==================== 测试类 ====================
@allure.feature("用户模块")
class TestUserModule:

    @allure.story("获取验证码")
    def test_get_captcha(self):
        with allure.step("发送 GET /user/captcha?test=true 请求"):
            resp = requests.get(f"{BASE_URL}/user/captcha", params={"test": True})
        with allure.step("验证响应"):
            assert resp.status_code == 200
            data = resp.json()
            assert "captcha" in data
            assert "token" in data
            assert data["captcha"].startswith("data:image/jpeg;base64,")

    @allure.story("用户登录-成功")
    def test_login_success(self):
        token, code = get_test_captcha()
        payload = {
            "accountNumber": VALID_USER["accountNumber"],
            "userPassword": VALID_USER["userPassword"],
            "code": code,
            "token": token
        }
        resp = requests.post(f"{BASE_URL}/user/login", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status_code"] == 1
        assert "shUserId" in resp.cookies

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
            token, _ = get_test_captcha()
            code = "1111"
        elif scenario["name"] == "错误验证码":
            token, _ = get_test_captcha()
            code = scenario["code"]
        else:  # 缺少token
            code = "1111"
        payload = {
            "accountNumber": VALID_USER["accountNumber"],
            "userPassword": scenario.get("pwd", VALID_USER["userPassword"]),
            "code": code,
            "token": token
        }
        resp = requests.post(f"{BASE_URL}/user/login", json=payload)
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