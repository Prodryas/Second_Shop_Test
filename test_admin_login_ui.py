import pytest
import allure
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
import time

@allure.feature("管理员模块")
class TestAdminLoginUI:

    @allure.story("管理员登录UI测试")
    def test_admin_login(self):
        base_url = "http://localhost:9322"  # 根据你的 Vue 端口修改

        # 前置检查：确认前端服务可访问
        try:
            resp = requests.get(base_url, timeout=5)
            assert resp.status_code == 200
        except requests.ConnectionError:
            pytest.fail(f"无法连接到前端服务 {base_url}，请确保已运行 'npm run serve'")

        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service)
        driver.maximize_window()

        try:
            # 1. 打开普通登录页（hash 模式）
            driver.get(f"{base_url}/#/login")
            wait = WebDriverWait(driver, 15)

            # 2. 点击“管理员登录”链接
            admin_link = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.sign-in-text[href='#/login-admin']")))
            admin_link.click()
            wait.until(EC.url_contains("#/login-admin"))

            # 等待页面稳定
            time.sleep(2)

            # 调试：保存页面源码
            page_source = driver.page_source
            allure.attach(page_source, name="admin_login_page_source", attachment_type=allure.attachment_type.HTML)

            # 3. 查找用户名输入框（支持多种常见属性）
            username_input = None
            for selector in [
                "input[placeholder*='账号']",
                "input[placeholder*='用户名']",
                "input[name='username']",
                "input[type='text']",
                "input[class*='username']",
                "input[class*='account']"
            ]:
                try:
                    username_input = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                    break
                except:
                    continue
            assert username_input is not None, "未找到用户名输入框"

            # 4. 查找密码输入框
            password_input = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='password']")))

            # 5. 查找登录按钮（通过文本内容或常见类名）
            login_button = None
            # 方式1：通过文本查找
            try:
                login_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'登录')]")))
            except:
                pass
            # 方式2：通过常见 class
            if not login_button:
                try:
                    login_button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.el-button--primary")))
                except:
                    pass
            # 方式3：通过 type='submit'
            if not login_button:
                try:
                    login_button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit']")))
                except:
                    pass
            # 方式4：任何包含“登录”文字的按钮或 input
            if not login_button:
                login_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//*[contains(text(),'登录') and (name()='button' or name()='input')]")))

            assert login_button is not None, "未找到登录按钮"

            # 6. 输入账号密码并点击登录
            username_input.clear()
            username_input.send_keys("admin")
            password_input.clear()
            password_input.send_keys("123456")
            login_button.click()

            # 7. 验证登录成功（URL 变化或出现管理后台特有元素）
            try:
                wait.until(EC.url_contains("#/admin"))
            except:
                # 如果 URL 未变，检查页面是否有“欢迎”或“管理员”文字
                wait.until(EC.presence_of_element_located((By.XPATH, "//*[contains(text(),'欢迎') or contains(text(),'管理员')]")))

            allure.attach(driver.get_screenshot_as_png(), name="login_success", attachment_type=allure.attachment_type.PNG)

        except Exception as e:
            allure.attach(driver.get_screenshot_as_png(), name="error_screenshot", attachment_type=allure.attachment_type.PNG)
            raise e
        finally:
            driver.quit()