# ENUM 模板

> 用途: 生成 `ENUM`

```iecst
/// 功能    : <功能描述>
/// 库依赖  : 暂无

{attribute 'qualified_only'}
{attribute 'strict'}
TYPE E_<名称> :
(
    iIdle       := 0,  // 空闲：等待有效启动条件
    iRunning    := 10, // 运行：执行当前动作，直到完成或中止
    iFault      := 90  // 故障：禁止正常推进，等待消因复位
);
END_TYPE
```
