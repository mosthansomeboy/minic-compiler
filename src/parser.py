"""MiniC 递归下降语法分析器（自顶向下、LL(1) 类方法）。

消除左递归后的文法：

    program    -> stmt_list
    stmt_list  -> { stmt }
    stmt       -> decl_stmt | assign_stmt | if_stmt | while_stmt | print_stmt
    decl_stmt  -> INT ID ;
    assign_stmt-> ID = expr ;
    if_stmt    -> IF ( cond ) { stmt_list }
    while_stmt -> WHILE ( cond ) { stmt_list }
    print_stmt -> PRINT ( expr ) ;
    cond       -> expr relop expr
    relop      -> GT | LT | EQ | NEQ
    expr       -> term { (PLUS | MINUS) term }
    term       -> factor { (MUL | DIV) factor }
    factor     -> ID | NUM | ( expr )

分析过程中同步完成基本语义检查：变量重复定义、未定义使用。
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from lexer import (
    Token, INT, IF, WHILE, PRINT, ID, NUM,
    PLUS, MINUS, MUL, DIV, ASSIGN, GT, LT, EQ, NEQ,
    LPAREN, RPAREN, LBRACE, RBRACE, SEMI, EOF,
)


# ==================== 抽象语法树（AST）节点 ====================

@dataclass
class Node:
    """AST 基类，记录出错定位所需的行号。"""

    line: int


@dataclass
class Program(Node):
    """程序根节点：语句序列。"""

    statements: List[Node]


@dataclass
class DeclStmt(Node):
    """变量定义语句：int ID ;"""

    name: str


@dataclass
class AssignStmt(Node):
    """赋值语句：ID = expr ;"""

    name: str
    expr: Node


@dataclass
class IfStmt(Node):
    """条件语句：if ( cond ) { stmt_list }"""

    cond: Node
    body: List[Node]


@dataclass
class WhileStmt(Node):
    """循环语句：while ( cond ) { stmt_list }"""

    cond: Node
    body: List[Node]


@dataclass
class PrintStmt(Node):
    """输出语句：print ( expr ) ;"""

    expr: Node


@dataclass
class BinOp(Node):
    """二元算术运算：left op right（op 为 + - * /）。"""

    left: Node
    op: str
    right: Node


@dataclass
class RelExpr(Node):
    """关系运算：left op right（op 为 > < == !=）。"""

    left: Node
    op: str
    right: Node


@dataclass
class Var(Node):
    """变量引用。"""

    name: str


@dataclass
class IntLit(Node):
    """整数常量。"""

    value: int


# ==================== 语法分析器 ====================

# 语句首符集 FIRST(stmt)，用于 LL(1) 分派与错误恢复判断
FIRST_STMT = {INT, ID, IF, WHILE, PRINT}

# 算术 / 关系运算符编码 -> 符号文本
ARITH_OP = {PLUS: '+', MINUS: '-', MUL: '*', DIV: '/'}
REL_OP = {GT: '>', LT: '<', EQ: '==', NEQ: '!='}


@dataclass
class Parser:
    """递归下降分析器：输入 Token 流，输出 AST 与错误列表。"""

    tokens: List[Token]
    pos: int = 0
    errors: List[Tuple[int, str]] = field(default_factory=list)
    symbols: Dict[str, int] = field(default_factory=dict)

    # ---- Token 访问 ----
    def current(self) -> Token:
        return self.tokens[self.pos]

    def consume(self) -> Token:
        tok = self.current()
        if tok.code != EOF:
            self.pos += 1
        return tok

    def expect(self, code: int, what: str) -> Optional[Token]:
        """匹配期望的 Token；缺失时记录语法错误并进入恢复流程。"""
        tok = self.current()
        if tok.code == code:
            return self.consume()
        self.errors.append((tok.line, f'第 {tok.line} 行：语法错误，期望 {what}，实际为 {tok.kind} {tok.value!r}'))
        self._recover()
        return None

    def _recover(self) -> None:
        """错误恢复：跳过 Token 直到语句边界（分号 / 右花括号 / 文件结束）。"""
        while self.current().code not in (SEMI, RBRACE, EOF):
            self.consume()
        if self.current().code == SEMI:
            self.consume()

    # ---- 入口 ----
    def parse(self) -> Program:
        """解析整个程序，返回 Program 根节点。"""
        statements = self._parse_stmt_list()
        if self.current().code != EOF:
            tok = self.current()
            self.errors.append((tok.line, f'第 {tok.line} 行：语法错误，多余的 {tok.kind} {tok.value!r}'))
        return Program(line=1, statements=statements)

    def _parse_stmt_list(self) -> List[Node]:
        """解析语句序列，直到遇到 RBRACE 或 EOF。"""
        stmts: List[Node] = []
        while self.current().code in FIRST_STMT:
            stmt = self._parse_stmt()
            if stmt is not None:
                stmts.append(stmt)
        return stmts

    def _parse_stmt(self) -> Optional[Node]:
        """按当前 Token 分派到对应语句的递归子程序。"""
        tok = self.current()
        if tok.code == INT:
            return self._parse_decl()
        if tok.code == ID:
            return self._parse_assign()
        if tok.code == IF:
            return self._parse_if()
        if tok.code == WHILE:
            return self._parse_while()
        if tok.code == PRINT:
            return self._parse_print()

        self.errors.append((tok.line, f'第 {tok.line} 行：语法错误，语句开头出现 {tok.kind} {tok.value!r}'))
        self._recover()
        return None

    # ---- 各类语句 ----
    def _parse_decl(self) -> Optional[Node]:
        """decl_stmt -> INT ID ;"""
        line = self.current().line
        self.consume()  # INT
        name_tok = self.current()
        if name_tok.code != ID:
            self.errors.append((line, f'第 {line} 行：变量定义中期望标识符，实际为 {name_tok.kind}'))
            self._recover()
            return None
        self.consume()
        if self.expect(SEMI, '分号 ;') is None:
            return None

        # 语义检查：重复定义
        if name_tok.value in self.symbols:
            self.errors.append((line, f'第 {line} 行：变量 {name_tok.value!r} 重复定义'
                                      f'（首次定义于第 {self.symbols[name_tok.value]} 行）'))
        else:
            self.symbols[name_tok.value] = line
        return DeclStmt(line=line, name=name_tok.value)

    def _parse_assign(self) -> Optional[Node]:
        """assign_stmt -> ID = expr ;"""
        name_tok = self.current()
        line = name_tok.line
        self.consume()  # ID
        if self.expect(ASSIGN, "赋值号 =") is None:
            return None
        expr = self._parse_expr()
        self.expect(SEMI, '分号 ;')

        # 语义检查：赋值目标未定义
        if name_tok.value not in self.symbols:
            self.errors.append((line, f'第 {line} 行：变量 {name_tok.value!r} 未定义就被使用'))
        return AssignStmt(line=line, name=name_tok.value, expr=expr)

    def _parse_if(self) -> Node:
        """if_stmt -> IF ( cond ) { stmt_list }"""
        line = self.current().line
        self.consume()  # IF
        if self.expect(LPAREN, '左括号 (') is None:
            return None
        cond = self._parse_cond()
        self.expect(RPAREN, '右括号 )')
        self.expect(LBRACE, '左花括号 {')
        body = self._parse_stmt_list()
        self.expect(RBRACE, '右花括号 }')
        return IfStmt(line=line, cond=cond, body=body)

    def _parse_while(self) -> Node:
        """while_stmt -> WHILE ( cond ) { stmt_list }"""
        line = self.current().line
        self.consume()  # WHILE
        if self.expect(LPAREN, '左括号 (') is None:
            return None
        cond = self._parse_cond()
        self.expect(RPAREN, '右括号 )')
        self.expect(LBRACE, '左花括号 {')
        body = self._parse_stmt_list()
        self.expect(RBRACE, '右花括号 }')
        return WhileStmt(line=line, cond=cond, body=body)

    def _parse_print(self) -> Node:
        """print_stmt -> PRINT ( expr ) ;"""
        line = self.current().line
        self.consume()  # PRINT
        if self.expect(LPAREN, '左括号 (') is None:
            return None
        expr = self._parse_expr()
        self.expect(RPAREN, '右括号 )')
        self.expect(SEMI, '分号 ;')
        return PrintStmt(line=line, expr=expr)

    # ---- 表达式 ----
    def _parse_cond(self) -> Node:
        """cond -> expr relop expr。"""
        left = self._parse_expr()
        tok = self.current()
        if tok.code in REL_OP:
            self.consume()
            right = self._parse_expr()
            return RelExpr(line=tok.line, left=left, op=REL_OP[tok.code], right=right)
        self.errors.append((tok.line, f'第 {tok.line} 行：条件中期望关系运算符，实际为 {tok.kind}'))
        return left

    def _parse_expr(self) -> Node:
        """expr -> term { (PLUS | MINUS) term }（循环形式，已消除左递归）。"""
        node = self._parse_term()
        while self.current().code in (PLUS, MINUS):
            op_tok = self.consume()
            right = self._parse_term()
            node = BinOp(line=op_tok.line, left=node, op=ARITH_OP[op_tok.code], right=right)
        return node

    def _parse_term(self) -> Node:
        """term -> factor { (MUL | DIV) factor }（循环形式，已消除左递归）。"""
        node = self._parse_factor()
        while self.current().code in (MUL, DIV):
            op_tok = self.consume()
            right = self._parse_factor()
            node = BinOp(line=op_tok.line, left=node, op=ARITH_OP[op_tok.code], right=right)
        return node

    def _parse_factor(self) -> Node:
        """factor -> ID | NUM | ( expr )。"""
        tok = self.current()
        if tok.code == NUM:
            self.consume()
            return IntLit(line=tok.line, value=int(tok.value))
        if tok.code == ID:
            self.consume()
            # 语义检查：表达式中的变量引用必须已声明
            if tok.value not in self.symbols:
                self.errors.append((tok.line, f'第 {tok.line} 行：变量 {tok.value!r} 未定义就被使用'))
            return Var(line=tok.line, name=tok.value)
        if tok.code == LPAREN:
            self.consume()
            node = self._parse_expr()
            self.expect(RPAREN, '右括号 )')
            return node

        self.errors.append((tok.line, f'第 {tok.line} 行：表达式中期望标识符、常量或 ( ，实际为 {tok.kind} {tok.value!r}'))
        self._recover()
        return IntLit(line=tok.line, value=0)
