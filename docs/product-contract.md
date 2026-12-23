# cr-st-expert 产品契约

## 基础能力

用户以自然语言提供需求或代码。AI 加载 SKILL.md 及相对路径规范资料后完成命名、注释、格式、POU、接口、类型和扫描周期审查。基础能力不要求执行脚本、结构化 JSON、其他技能或外部服务。

起草任何新增或修改的 ST 前，完整读取必读清单并为本次改动建立简短的 generation_contract，确认对象、接口、依赖声明、注释和适用的业务边界。缺少规范资料或关键接口事实时，暂停对应 ST 起草。临时稿、补丁和聊天片段都遵循同一顺序。生成后执行的审查用于核对首稿。已有工程优先尊重用户对象组织；内置 codesys_st_text_v1 仅为独立文本样例格式，不是 IDE 导入协议。

本技能定义被加载后的工作顺序。宿主是否自动加载本技能，以及能否阻止未加载时的工具调用，由宿主控制。

## 可执行起草前检查

`python -X utf8 scripts/draft_preflight.py <约定.json>` 从技能自身目录按清单完整读取 UTF-8 规范，再验证以下约定。参数为 `-` 时从标准输入读取 JSON。可执行命令的宿主须在首次起草之前得到本次 `ready` 回执。命令只写标准输出。

```json
{
  "object": {
    "kind": "FUNCTION_BLOCK",
    "identity": "FB_RunPermit",
    "interface": "输入 bRequest 和 bInterlock，输出 bPermitted",
    "library_dependencies": "暂无",
    "confirmed_by": "已确认的功能需求",
    "confirmed": true
  },
  "critical_behaviors": {
    "expected_behavior": {
      "decision": "请求和联锁同时有效时，输出运行许可",
      "confirmed_by": "已确认的启动真值表",
      "confirmed": true
    },
    "boundary_behavior": {
      "decision": "上电默认无许可；联锁撤销的当拍清除输出",
      "confirmed_by": "已确认的初始值及联锁时序",
      "confirmed": true
    }
  }
}
```

`critical_behaviors` 可增加项目相关决策，例如非法状态、BOOL 返回条件或指针有效期。对象和每项决策都必须提供确认来源和明确的布尔确认值 `true`。调用方负责核实来源和适用范围。返回 `ready` 时包含按顺序读取的完整 `rules` 和 `generation_contract`，应作为生成端输入。缺资料、无法读取或缺确认项时，返回退出码 1 和 `blocked`。入口不生成 ST，结果也不能证明模型已应用所有规则。

## 受控生成入口

`python -X utf8 scripts/controlled_draft.py <约定.json> --generator <生成器可执行文件> [参数 ...]`

Codex 也可直接用 `python -X utf8 scripts/controlled_draft.py <约定.json> --codex`，由入口调用当前可用的本地 Codex。生成会话使用只读沙盒和临时会话。

该程序在同一进程内执行起草前检查。检查返回 `blocked` 时不会启动生成器，也不会返回源码。通过后，将完整规则、已确认约定和 `preflight_status: ready` 通过 UTF-8 标准输入交给显式配置的生成器。生成器在标准输出返回一个 JSON 对象，成功格式为 `{"status":"generated","source":"<ST 正文>"}`，缺资料格式为 `{"status":"blocked"}`。进程失败、超时或回执不合格会阻断交付。调用者可用 `--timeout` 设置等待上限，生成器参数跟在 `--generator` 后。

此模式将先检查再生成的顺序交给产品入口保证。通过普通聊天自行编写、绕过该入口的 ST 不受这个进程约束。

入口接受检查器支持的完整顶层对象。首稿由同一进程核对对象种类和适用的静态规则，失败时只返回诊断，不交付源码。只有静态检查无问题才返回 `generated`。片段、独立方法和其他不支持的对象需要使用适用的审查流程。

## 可选规划接口

scripts/main.py 接收 assets/schemas/request.schema.json 描述的结构化请求，输出 recommend、clarify 或 block 及文件/段落规划；不生成完整 ST 代码。

delivery_mode 为 codesys_text 或 single_file。对象族为 FUNCTION_BLOCK、FUNCTION、PROGRAM、GVL、ENUM、STRUCT。父 FB 聚合段使用 METHOD、ACTION、PROPERTY，Property 示例包含 GET 和 SET。其他工程布局仍可由 AI 按用户要求进行人工规范审查。

## 可选静态检查

scripts/st_semantic_linter.py 检查目标源码中的通用规范和风险；scripts/protocol_validator.py 检查内置文本格式。库依赖检查只根据文件头和已知符号线索判断声明，不验证外部库接口或库安装状态。

`--strict` 要求显式提供源码根。目录无效、没有可检查源码、源码为空或无法读取时检查失败。CASE 的 ELSE 按控制结构层级识别。浮点检查覆盖能从扫描范围内解析类型的标量和结构成员直接比较，外部库成员、复杂表达式及容差工程取值仍需审查。

维护者可运行单元测试、回归、示例准入、编码和公开资产检查。用户未执行脚本时，规范审查仍能完成，结论注明脚本未执行。

## 能力边界

不实现运动、通信或其他领域逻辑，不建立工程、编译、仿真、连接设备或下载。库接口由用户资料或独立文档确认；接口未知时不编造调用，但仍可审查已知部分的规范。静态检查不能代替编译、离线功能测试或现场证据。

## 公开与维护

新增规范同步文档及适用的可选检查或测试。修改技能需明确授权，不自动向外部记忆服务写入。公开资产通过白名单与脱敏检查，Git 历史和使用记录不进入公开包。
