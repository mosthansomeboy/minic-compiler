# MiniC 词法分析与语法分析程序

编译原理课程实验：类 C 精简子集 MiniC 的词法分析器、递归下降语法分析器与基本语义检查。

## 运行环境

- Python 3.10+（开发环境 Python 3.13 / Windows）
- 仅使用 Python 标准库，无需安装第三方依赖

## 目录结构

```
MiniC编译器/
├── src/
│   ├── lexer.py      # 词法分析器（DFA 手工实现，Token 切分与词法错误）
│   ├── parser.py     # 递归下降语法分析器（AST 生成 + 符号表语义检查）
│   └── main.py       # 程序入口：输出 Token 序列、AST 树与错误报告
├── examples/
│   ├── sample.minic  # 合法样例
│   └── errors.minic  # 词法 / 语法 / 语义错误样例
└── report/
    ├── 编译原理实验报告-MiniC词法与语法分析.docx
    ├── sample_output.txt      # 合法样例运行日志
    ├── errors_output.txt      # 错误样例运行日志
    └── *.png                  # 日志渲染截图（报告插图）
```

## 运行方式

在项目根目录（`MiniC编译器/`）下执行：

```powershell
python src/main.py examples/sample.minic
python src/main.py examples/errors.minic
```

可选参数：

- `--no-tokens`：不输出 Token 序列
- `--no-ast`：不输出抽象语法树

程序退出码：0 表示分析通过、无错误；1 表示存在词法 / 语法 / 语义错误。

## MiniC 语言要点

- 类型：仅 `int`；常量：十进制非负整数
- 语句：变量定义 `int ID;`、赋值 `ID = expr;`、`if`、`while`、`print(expr);`
- 表达式：`+ - * /`，优先级与括号规则同 C 语言
- 注释：`//` 单行注释；标识符：小写字母 / 下划线开头
- 关键字：`int`、`if`、`while`、`print`
