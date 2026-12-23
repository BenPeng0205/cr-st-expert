/// 功能    : 表示运行许可的操作模式及锁存恢复边界
/// 库依赖  : 暂无
/// 验证状态 : 仅作静态规范检查，尚未在 CODESYS IDE 中编译。
/// 未决问题 : 尚未验证目标工程对该枚举的引用与集成。
/// 不可直接复制 : 仅用于参考枚举声明与逐项注释写法。
/// 晋升条件 : 在目标工程编译并核对引用后，经评审登记为黄金样本。
{attribute 'qualified_only'}
{attribute 'strict'}
TYPE E_RunPermitMode :
(
    iDisabled := 0, // 禁用：不受理运行请求，故障锁存仍需消因复位
    iEnabled       // 使能：受理运行请求，存在锁存故障时仍禁止运行
) INT;
END_TYPE
