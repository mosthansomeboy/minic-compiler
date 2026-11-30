"""MiniC 词法分析器（按设计文档第 2 章 DFA 手工实现）。

输入：源程序字符流；输出：Token 序列与词法错误列表。
识别五类单词：关键字、标识符、整数常量、运算符、界符；
空白字符与 ``//`` 单行注释直接跳过，不产生 Token。
"""

from dataclasses import dataclass, field
from typing import List, Tuple


# ---- Token 类型编码（与设计文档表 4 一致）----
INT, IF, WHILE, PRINT = 1, 2, 3, 4
ID, NUM = 5, 6
PLUS, MINUS, MUL, DIV = 7, 8, 9, 10
ASSIGN, GT, LT, EQ, NEQ = 11, 12, 13, 14, 15
LPAREN, RPAREN, LBRACE, RBRACE, SEMI = 16, 17, 18, 19, 20
EOF = 0

# 关键字 -> Token 编码（关键字优先于标识符判定）
KEYWORDS = {
    'int': INT,
    'if': IF,
    'while': WHILE,
    'print': PRINT,
}

# Token 编码 -> 类型名（用于输出与报告展示）
KIND_NAME = {
    EOF: 'EOF',
    INT: 'INT', IF: 'IF', WHILE: 'WHILE', PRINT: 'PRINT',
    ID: 'ID', NUM: 'NUM',
    PLUS: 'PLUS', MINUS: 'MINUS', MUL: 'MUL', DIV: 'DIV',
    ASSIGN: 'ASSIGN', GT: 'GT', LT: 'LT', EQ: 'EQ', NEQ: 'NEQ',
    LPAREN: 'LPAREN', RPAREN: 'RPAREN', LBRACE: 'LBRACE',
    RBRACE: 'RBRACE', SEMI: 'SEMI',
}

# 单字符运算符 / 界符 -> Token 编码
SINGLE_CHAR = {
    '+': PLUS, '-': MINUS, '*': MUL, '/': DIV,
    '>': GT, '<': LT, '(': LPAREN, ')': RPAREN,
    '{': LBRACE, '}': RBRACE, ';': SEMI,
}


@dataclass
class Token:
    """单词符号：二元组 (类型编码, 属性值)，附带行号供错误定位。"""

    code: int
    value: str
    line: int

    @property
    def kind(self) -> str:
        """返回 Token 类型名。"""
        return KIND_NAME[self.code]

    def __repr__(self) -> str:
        return f"({self.code:>2}, {self.kind:<7}, {self.value!r}, line={self.line})"


@dataclass
class Lexer:
    """词法分析器：扫描字符流，按最长匹配原则切分 Token。"""

    source: str
    pos: int = 0
    line: int = 1
    tokens: List[Token] = field(default_factory=list)
    errors: List[Tuple[int, str]] = field(default_factory=list)

    # ---- 底层字符访问 ----
    def peek(self, offset: int = 0) -> str:
        """查看当前位置后 offset 个字符；越界返回空串。"""
        idx = self.pos + offset
        return self.source[idx] if idx < len(self.source) else ''

    def advance(self) -> str:
        """读入并前进一个字符，遇换行更新行号。"""
        ch = self.source[self.pos]
        self.pos += 1
        if ch == '\n':
            self.line += 1
        return ch

    @staticmethod
    def is_lower(ch: str) -> bool:
        """是否为小写字母（MiniC 标识符字母类限定为 a-z）。"""
        return 'a' <= ch <= 'z'

    @staticmethod
    def is_digit(ch: str) -> bool:
        """是否为十进制数字。"""
        return '0' <= ch <= '9'

    # ---- 主流程 ----
    def tokenize(self) -> List[Token]:
        """扫描整个源程序，返回 Token 列表（末尾追加 EOF）。"""
        while self.pos < len(self.source):
            ch = self.peek()

            # 空白字符：跳过，换行号由 advance 维护
            if ch in ' \t\r\n':
                self.advance()
                continue

            # 单行注释：// 起至行尾，内容丢弃
            if ch == '/' and self.peek(1) == '/':
                self._skip_comment()
                continue

            if self.is_lower(ch) or ch == '_':
                self._read_identifier()
            elif self.is_digit(ch):
                self._read_number()
            elif ch in '=!':
                self._read_double_operator(ch)
            elif ch in SINGLE_CHAR:
                self.tokens.append(Token(SINGLE_CHAR[ch], ch, self.line))
                self.advance()
            else:
                # 不属于任何单词类的字符：记录错误并跳过
                self.errors.append((self.line, f'非法字符 {ch!r}'))
                self.advance()

        self.tokens.append(Token(EOF, '', self.line))
        return self.tokens

    def _skip_comment(self) -> None:
        """跳过 ``//`` 之后直到换行前的全部注释字符。"""
        while self.pos < len(self.source) and self.peek() != '\n':
            self.pos += 1

    def _read_identifier(self) -> None:
        """收集标识符 / 关键字：[a-z_][a-z0-9_]*，再查关键字表判定类别。"""
        start = self.pos
        start_line = self.line
        while self.pos < len(self.source) and (
            self.is_lower(self.peek())
            or self.is_digit(self.peek())
            or self.peek() == '_'
        ):
            self.advance()
        text = self.source[start:self.pos]
        code = KEYWORDS.get(text, ID)
        self.tokens.append(Token(code, text, start_line))

    def _read_number(self) -> None:
        """收集十进制整数，并校验前导 0 与数字后紧跟字母两种错误。"""
        start = self.pos
        start_line = self.line
        while self.pos < len(self.source) and self.is_digit(self.peek()):
            self.advance()
        text = self.source[start:self.pos]

        # 规则：多位整数不能以 0 开头（单独的 0 合法）
        if len(text) > 1 and text[0] == '0':
            self.errors.append((start_line, f"整数 {text!r} 不能以 0 开头"))

        # 数字后直接跟字母或下划线（如 12ab）：吞掉后续串以避免连锁报错
        nxt = self.peek()
        if self.is_lower(nxt) or nxt == '_':
            bad_start = self.pos
            while self.pos < len(self.source) and (
                self.is_lower(self.peek())
                or self.is_digit(self.peek())
                or self.peek() == '_'
            ):
                self.advance()
            bad_text = self.source[bad_start:self.pos]
            self.errors.append((start_line, f'数字后不能直接跟字母：{text}{bad_text}'))

        self.tokens.append(Token(NUM, text, start_line))

    def _read_double_operator(self, ch: str) -> None:
        """处理 ``=`` / ``!``：预读下一个字符判定双字符运算符。"""
        start_line = self.line
        self.advance()
        nxt = self.peek()
        if nxt == '=':
            self.advance()
            code = EQ if ch == '=' else NEQ
            self.tokens.append(Token(code, ch + '=', start_line))
        elif ch == '=':
            self.tokens.append(Token(ASSIGN, '=', start_line))
        else:
            # MiniC 中 ! 只能与 = 组成 !=
            self.errors.append((start_line, "'!' 只能与 '=' 组成 !=，单独出现非法"))
