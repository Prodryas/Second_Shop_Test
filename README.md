# 优品易换二手交易平台 - 自动化测试文档

## 1. 概述

本自动化测试项目针对**优品易换二手交易平台**（基于 Spring Boot + Vue.js）的核心功能进行接口测试和 UI 测试，覆盖用户登录、验证码处理、商品搜索、分页、管理员登录等关键业务流程。采用 Pytest + Requests + Allure 作为接口测试框架，Selenium + Pytest + Allure 作为 UI 测试框架，实现了测试脚本编写、执行、报告生成的全流程自动化。

---

## 2. 测试范围

| 模块       | 测试类型       | 测试点                                                       |
| ---------- | -------------- | ------------------------------------------------------------ |
| 用户模块   | 接口测试       | 获取验证码、用户登录（成功/失败场景）、验证码错误、缺少token |
| 闲置商品   | 接口测试       | 关键字模糊搜索、分类精确筛选、组合搜索、分页功能             |
| 管理员模块 | UI 自动化测试 | 管理员登录页面访问、输入账号密码、点击登录、跳转验证         |

---

## 3. 测试环境

| 环境项           | 版本/配置                                                    |
| ---------------- | ------------------------------------------------------------ |
| 操作系统         | Windows 11                                                   |
| 后端服务         | Spring Boot 2.5.4，运行于 `http://localhost:9321`            |
| 前端服务         | Vue 2 + Element UI，运行于 `http://localhost:9322`（或 `9322`） |
| 数据库           | MySQL 8.0，预置测试数据（用户、商品、分类等）                |
| Python 版本      | 3.12                                                        |
| 测试框架         | pytest 9.0.2，allure-pytest 2.15.3，requests 2.31.0         |
| UI 自动化驱动    | Selenium 4.15 + ChromeDriver（由 webdriver-manager 自动管理） |
| 报告工具         | Allure 2.39.0                                                |
| 版本控制         | Git                                                          |

---

## 4. 测试数据准备

### 4.1 数据库测试用户

| 账号（手机号） | 密码    | 角色     |
| -------------- | ------- | -------- |
| 13555555555    | 123456  | 普通用户 |
| admin          | 123456  | 管理员   |

### 4.2 商品数据示例

- 短裙（idle_label=1，服饰首饰）
- 白T一件（idle_label=1）
- 闲置桌椅套装（idle_label=2，家电家具）
- 二手游戏碟片（idle_label=3，电子产品）
- 一本书（idle_label=4，图书音像）

---

## 5. 自动化测试框架设计

### 5.1 接口自动化（Pytest + Requests + Allure）

**目录结构**  
```
test/
├── test_second_hand_api.py      # 接口测试脚本
├── test_admin_login_ui.py       # UI 测试脚本
├── allure-results/              # 测试结果原始数据
└── allure-report/               # 生成的 HTML 报告
```

**关键设计**  
- 使用 `@allure.feature`、`@allure.story` 对测试用例进行分层归类。
- 封装 `get_test_captcha()` 函数，通过 `?test=true` 参数获取固定验证码 `1111`（后端已适配测试模式），避免 OCR 识别。
- 参数化测试（`@pytest.mark.parametrize`）覆盖多种异常场景。

### 5.2 UI 自动化（Selenium + Pytest + Allure）

- 使用 WebDriver Manager 自动管理 ChromeDriver 版本。
- 采用显式等待（`WebDriverWait`）提高稳定性。
- 关键步骤截图并附加到 Allure 报告，便于失败分析。

---

## 6. 测试用例设计

### 6.1 接口测试用例

#### 6.1.1 获取验证码（test_get_captcha）

| 步骤 | 操作                             | 预期结果                                   |
| ---- | -------------------------------- | ------------------------------------------ |
| 1    | GET `/user/captcha?test=true`    | 状态码 200，返回 `captcha` 和 `token` 字段 |
| 2    | 验证 `captcha` 以 `data:image` 开头 | 符合 Base64 图片格式                       |

#### 6.1.2 用户登录成功（test_login_success）

| 步骤 | 操作                                         | 预期结果                             |
| ---- | -------------------------------------------- | ------------------------------------ |
| 1    | 获取测试验证码（token + code=1111）          | 成功获取 token                       |
| 2    | POST `/user/login` 携带正确账号密码及验证码 | status_code=1，响应中包含用户信息    |
| 3    | 检查 Cookie 中是否包含 `shUserId`            | 存在，表示登录态已建立               |

#### 6.1.3 用户登录异常场景（test_login_failure）

| 场景         | 输入数据                                     | 预期错误信息           |
| ------------ | -------------------------------------------- | ---------------------- |
| 错误密码     | 密码 `wrong`，验证码正确                     | “账号或密码错误”       |
| 错误验证码   | 验证码 `WRONG`，其他正确                     | “验证码错误”           |
| 缺少 token   | token 为 `None`，验证码 `1111`               | “验证码错误”           |

#### 6.1.4 商品组合搜索（test_search_idle_items）

| 关键字 | 分类 ID | 预期结果                                 |
| ------ | ------- | ---------------------------------------- |
| 短裙   | 1       | 返回结果中商品名称包含“短裙”且分类为 1   |
| (空)   | 1       | 仅返回分类为 1 的商品，不校验关键字       |
| 短裙   | (空)    | 返回所有名称含“短裙”的商品，不限分类     |
| 不存在 | (空)    | 返回空列表，total=0                      |

#### 6.1.5 分页功能（test_pagination）

- 请求 `page=2&size=3`，验证返回的记录数 ≤ 3。

### 6.2 UI 自动化测试用例（管理员登录）

| 步骤 | 操作                                                         | 预期结果                                   |
| ---- | ------------------------------------------------------------ | ------------------------------------------ |
| 1    | 打开 `http://localhost:9322/#/login-admin`                   | 页面加载成功，显示管理员登录表单           |
| 2    | 输入账号 `admin`，密码 `123456`                              | 输入框接受文本                             |
| 3    | 点击“登录”按钮                                               | 请求发送，页面跳转至后台管理页面           |
| 4    | 验证 URL 包含 `#/admin` 或页面出现“欢迎”/“管理员”字样        | 登录成功                                   |
| 5    | （异常场景）输入错误密码，验证错误提示                       | 提示“账号或密码错误”                       |

---

## 7. 运行测试与生成报告

### 7.1 运行接口测试

```bash
cd test
pytest test_second_hand_api.py --alluredir=./allure-results -v -s
```

### 7.2 运行 UI 测试

```bash
pytest test_admin_login_ui.py --alluredir=./allure-results -v -s
```

### 7.3 生成 Allure 报告

```bash
allure generate ./allure-results -o ./allure-report --clean
allure open ./allure-report
```

### 7.4 一键执行脚本（可选）

创建 `run_tests.bat`（Windows）：

```batch
@echo off
pytest test_second_hand_api.py test_admin_login_ui.py --alluredir=./allure-results -v -s
allure generate ./allure-results -o ./allure-report --clean
allure open ./allure-report
pause
```

---

## 8. 测试报告示例

Allure 报告包含以下维度：

- **概览**：测试总数、通过率、耗时、历史趋势
- **分类**：按 `feature`（用户模块、闲置商品模块）分组
- **测试用例详情**：每个用例的步骤、请求/响应数据、截图（UI 测试）、附加信息（token、cookie）
- **失败分析**：错误信息、日志、失败截图

---

## 9. 持续集成（CI）建议

- 将测试脚本集成到 GitHub Actions / Jenkins 流水线。
- 在代码合并前自动运行接口测试，防止回归缺陷。
- 定时执行 UI 测试，监控核心流程可用性。

---

## 10. 注意事项

- 后端需支持 `test=true` 参数以返回固定验证码 `1111`（仅测试环境开启）。
- 测试前确保后端和前端服务已启动，数据库中有预置数据。
- 若需在无图形界面环境运行 UI 测试，可配置 Chrome 无头模式。
- Allure 报告依赖 Java 运行环境，请确保已安装 JDK 8+ 并配置 `JAVA_HOME`。

---

## 11. 附录

### 11.1 核心依赖（requirements.txt）

```
pytest==9.0.2
requests==2.31.0
allure-pytest==2.15.3
selenium==4.15.2
webdriver-manager==4.0.1
```

### 11.2 相关资源

- [Allure 官方文档](https://docs.qameta.io/allure/)
- [Selenium 文档](https://www.selenium.dev/documentation/)
- [Pytest 文档](https://docs.pytest.org/)

---

*文档版本：1.0*  
*最后更新：2026-04-14*
