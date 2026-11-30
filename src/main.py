"""MiniC 编译程序入口：词法分析 -> 语法分析 -> （语义检查）-> 结果输出。

用法：
    python main.py <源程序文件> [--no-tokens] [--no-ast]

默认同时输出 Token 序列与抽象语法树；--no-tokens / --no-ast 用于关闭对应输出；
遇到词法 / 语法 / 语义错误时统一汇总输出。
"""

import sys
from typing import List, Tuple

from lexer import Lexer, Token, EOF
from parser import (
    Parser, Program, DeclStmt, AssignStmt, IfStmt, WhileStmt, PrintStmt,
    BinOp, RelExpr, Var, IntLit, Node,
)


# ==================== AST 缩进树渲染 ====================

def _render_node(node: Node, indent: int, lines: List[str]) -> None:
    """把单个 AST 节点追加为缩进树文本行。"""
    pad = '  ' * indent

    if isinstance(node, Program):
        lines.append(f'{pad}Program')
        for stmt in node.statements:
            _render_node(stmt, indent + 1, lines)
    elif isinstance(node, DeclStmt):
        lines.append(f'{pad}DeclStmt  {node.name}  (line {node.line})')
    elif isinstance(node, AssignStmt):
        lines.append(f'{pad}AssignStmt  {node.name}  (line {node.line})')
        _render_node(node.expr, indent + 1, lines)
    elif isinstance(node, IfStmt):
        lines.append(f'{pad}IfStmt  (line {node.line})')
        lines.append(f'{pad}  cond:')
        _render_node(node.cond, indent + 2, lines)
        lines.append(f'{pad}  body:')
        for stmt in node.body:
            _render_node(stmt, indent + 2, lines)
    elif isinstance(node, WhileStmt):
        lines.append(f'{pad}WhileStmt  (line {node.line})')
        lines.append(f'{pad}  cond:')
        _render_node(node.cond, indent + 2, lines)
        lines.append(f'{pad}  body:')
        for stmt in node.body:
            _render_node(stmt, indent + 2, lines)
    elif isinstance(node, PrintStmt):
        lines.append(f'{pad}PrintStmt  (line {node.line})')
        _render_node(node.expr, indent + 1, lines)
    elif isinstance(node, BinOp):
        lines.append(f'{pad}BinOp  {node.op}  (line {node.line})')
        _render_node(node.left, indent + 1, lines)
        _render_node(node.right, indent + 1, lines)
    elif isinstance(node, RelExpr):
        lines.append(f'{pad}RelExpr  {node.op}  (line {node.line})')
        _render_node(node.left, indent + 1, lines)
        _render_node(node.right, indent + 1, lines)
    elif isinstance(node, Var):
        lines.append(f'{pad}Var  {node.name}  (line {node.line})')
    elif isinstance(node, IntLit):
        lines.append(f'{pad}IntLit  {node.value}  (line {node.line})')
    else:
        lines.append(f'{pad}{type(node).__name__}')


def render_tree(program: Program) -> str:
    """把 Program 根节点渲染为多行缩进树文本。"""
    lines: List[str] = []
    _render_node(program, 0, lines)
    return '\n'.join(lines)


# ==================== 结果展示 ====================

def print_tokens(tokens: List[Token]) -> None:
    """打印 Token 序列：序号、类型编码、类型名、属性值、行号。"""
    print('=' * 64)
    print('一、词法分析结果（Token 序列）')
    print('=' * 64)
    header = f"{'序号':<4}{'编码':<6}{'类型':<9}{'属性值':<16}{'行号'}"
    print(header)
    print('-' * 64)
    for idx, tok in enumerate(tokens):
        if tok.code == EOF:
            continue
        print(f'{idx:<6}{tok.code:<8}{tok.kind:<11}{tok.value:<18}{tok.line}')
    print(f'共 {len(tokens) - 1} 个 Token（不含 EOF）\n')


def print_errors(title: str, errors: List[Tuple[int, str]]) -> None:
    """打印某一阶段的错误列表。"""
    print('=' * 64)
    print(title)
    print('=' * 64)
    if not errors:
        print('无错误。\n')
        return
    for line, message in errors:
        print(f'  · {message}')
    print(f'共 {len(errors)} 个错误。\n')


def analyze(source: str, show_tokens: bool, show_ast: bool) -> int:
    """执行词法分析与语法分析，返回进程退出码（0 成功，1 存在错误）。"""
    lexer = Lexer(source)
    tokens = lexer.tokenize()
    parser = Parser(tokens)
    program = parser.parse()

    if show_tokens:
        print_tokens(tokens)
    print_errors('二、词法错误报告', lexer.errors)

    if show_ast:
        print('=' * 64)
        print('三、语法分析结果（抽象语法树 AST）')
        print('=' * 64)
        print(render_tree(program) + '\n')

    print_errors('四、语法 / 语义错误报告', parser.errors)

    total = len(lexer.errors) + len(parser.errors)
    print('=' * 64)
    if total == 0:
        print('结论：源程序通过词法分析与语法分析，未发现错误。')
    else:
        print(f'结论：共发现 {total} 个错误（词法 {len(lexer.errors)} 个，语法/语义 {len(parser.errors)} 个）。')
    print('=' * 64)
    return 1 if total > 0 else 0


def main(argv: List[str]) -> int:
    """命令行入口：解析参数并读取源程序。"""
    args = [a for a in argv[1:] if not a.startswith('--')]
    flags = {a for a in argv[1:] if a.startswith('--')}

    if not args:
        print('用法: python main.py <源程序文件> [--tokens] [--ast]')
        return 2

    source_path = args[0]
    with open(source_path, encoding='utf-8') as fp:
        source = fp.read()

    print(f'MiniC 编译程序分析报告　源文件：{source_path}\n')
    print('-' * 64)
    print('源程序内容：')
    print('-' * 64)
    for line_no, text in enumerate(source.splitlines(), start=1):
        print(f'{line_no:>3} | {text}')
    print()

    show_tokens = '--no-tokens' not in flags
    show_ast = '--no-ast' not in flags
    return analyze(source, show_tokens, show_ast)


if __name__ == '__main__':
    # Windows 控制台统一使用 UTF-8 输出，避免中文与符号乱码
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main(sys.argv))
