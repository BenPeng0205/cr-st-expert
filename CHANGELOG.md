# Changelog / 更新记录

## 4.1.0

### English

- Added a drafting preflight that loads the complete rule set and blocks when required facts are missing.
- Added a controlled drafting command with a local Codex adapter and a static delivery check for supported complete objects.
- Fixed false success on missing or empty source roots, incorrect matching of nested `CASE` branches, and missed direct floating-point comparisons on known structure members.
- Expanded the rules and checks for enum comments, paragraph layout, and library dependency identities.

Automatic activation depends on the host. Static checks cover the bundled rules. Verify compilation, runtime behavior, and device safety in the target environment.

### 简体中文

- 新增起草前检查，完整读取必读规范，缺对象、接口或关键行为时阻止起草。
- 新增受控起草命令，支持调用本机 Codex，并在交付支持的完整对象前执行首稿静态检查。
- 修复源码目录不存在或为空时误报通过、嵌套 `CASE` 分支误匹配，以及已知结构成员的浮点直接比较漏报。
- 补充枚举注释、逻辑段落和库依赖身份的规范及检查。

普通会话的自动触发取决于宿主。静态检查覆盖包内规则。工程编译、程序行为和设备安全需要在目标环境单独验证。

## 4.1.0-rc.1

Public preview of the controlled drafting workflow and static checks.

受控起草流程和静态检查的公开预览。

## 4.0.0

Initial standalone distribution of the CODESYS ST rules, templates, examples, and optional checkers.

首个独立包，包含 CODESYS ST 规范、模板、示例及可选检查器。
