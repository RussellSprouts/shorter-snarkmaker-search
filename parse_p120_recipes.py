
"""
segments ::= segment (','? segment)*
segment ::=
  | wait
  | expr mod_clause?
  | identifier let_args?
min_follow ::= '(' [0-9]+ ')'
number ::= -?[0-9]+ | -?0x[0-9a-fA-F]+
wait ::= ('wait'|'w') expr
advance_debris ::= 'advance_debris' expr
swim ::= 'swim' expr
expr ::= times_expr ([+-] times_expr)*
times_expr ::= atom (([*/]|mod) atom)*
identifier ::= [a-zA-Z_][a-zA-Z0-9_]*
variable ::= '$'[a-zA-Z0-9_]*
mod_clause ::= '(' 'mod' [0-9]+ ')'
atom ::=
  | '(' expr ')'
  | number
  | variable
comment ::= '#' .* '\n'
let_clause ::= 'let' identifier let_args? '=' segments 'in'
let_variable_clause ::= 'let' variable '=' expr 'in'
let_args ::= '(' (let_arg (',' let_arg)*)? ')'
let_arg ::= l-?[0-9]+ | d-?[0-9]+ | 'l' '(' expr ')' | 'd' '(' expr ')'
print ::= 'print' expr
if ::= 'if' expr 'then' segments ('else' segments)? 'end'
import_star ::= 'import' '*' 'as' ident from_clause
import ::= 'import' '{' import_name '}' from_clause
import_name ::= ident (as ident)?
from_clause ::= 'from' string_literal
"""

from dataclasses import dataclass
import re
import sys
from collections import ChainMap, namedtuple
import math
import pathlib

token_types = {
    'let': re.compile(r'let(rec)?\b'),
    'in': re.compile(r'in\b'),
    'equals': re.compile(r'='),
    'not_equals': re.compile(r'!='),
    'inequality': re.compile(r'[<>]=?'),
    'logical_and': re.compile(r'&&'),
    'logical_or': re.compile(r'\|\|'),
    'whitespace': re.compile(r'\s+'),
    'comment': re.compile(r'#.*(\n|$)'),
    'minimum_follow': re.compile(r'\(\s*([0-9]+)\s*\)'),
    'mod_clause': re.compile(r'\(\s*mod\s+([0-9]+)\s*\)'),
    'set': re.compile(r'set\b'),
    'wait': re.compile(r'(wait|w)\b'),
    'advance_debris': re.compile(r'(advance_debris)\b'),
    'swim': re.compile(r'(swim)\b'),
    'print': re.compile(r'print\b'),
    'if': re.compile(r'if\b'),
    'then': re.compile(r'then\b'),
    'elif': re.compile(r'elif\b'),
    'else': re.compile(r'else\b'),
    'end': re.compile(r'end\b'),
    'mode': re.compile(r'mode\s+(oggca|sc)'),
    'times_operator': re.compile(r'[*/]|mod'),
    'import': re.compile(r'import\b'),
    'lane': re.compile(r'l(-?[0-9]+)\b'),
    'depth': re.compile(r'd(-?[0-9]+)\b'),
    'lane_particle': re.compile(r'l\b'),
    'depth_particle': re.compile(r'd\b'),
    'identifier': re.compile(r'[a-zA-Z_][a-zA-Z0-9_]*\b'),
    'variable': re.compile(r'\$[a-zA-Z0-9_]*\b'),
    'number': re.compile(r'[0-9]+\b|0x[0-9a-fA-F]+\b'),
    'add_operator': re.compile(r'[+-]'),
    'lparen': re.compile(r'\('),
    'rparen': re.compile(r'\)'),
    'lbracket': re.compile(r'\{'),
    'rbracket': re.compile(r'\}'),
    'comma': re.compile(r','),
    'dot': re.compile(r'\.'),
    'string_literal': re.compile(r'"([^\\"]|\\.)*"|\'([^\\\']|\\.)*\''),
}

@dataclass
class Token:
    i: int
    type: str
    text: str
    match: re.Match

def tokenize(input):
    tokens = []
    i = 0
    while i < len(input):
        for name, regex in token_types.items():
            m = regex.match(input, i)
            if m:
                if name not in ('whitespace', 'comment'):
                    tokens.append(Token(i, name, m[0], m))
                i += len(m[0])
                break
        else:
            raise Exception(f"Unexpected token starting at '{input[i:i+10]}...'")

    return tokens

@dataclass
class Segment:
    pass

@dataclass
class DelaySegment(Segment):
    delay: Expr
    mod: int

@dataclass
class MinimumSegment(Segment):
    minimum: Expr

@dataclass
class WaitSegment(Segment):
    wait: Expr

@dataclass
class SetSegment(Segment):
    set: Expr = None
    mod: int = None
    depth: Expr = None

@dataclass
class ModeSegment(Segment):
    mode: str

@dataclass
class AdvanceDebrisSegment(Segment):
    advance_debris: Expr

@dataclass
class SwimSegment(Segment):
    swim: Expr

@dataclass
class MacroCallSegment(Segment):
    name: str
    lane: Expr|None
    depth: Expr|None
    arguments: list[Expr]

@dataclass
class LetMacroSegment(Segment):
    name: str
    lane: Expr|None
    depth: Expr|None
    arguments: list[str]
    body: list[Segment]
    scope: list[Segment]
    recursive: bool

@dataclass
class EvaluatedMacro:
    name: str
    lane: int|None
    depth: int|None
    arguments: list[str]
    body: list[Segment]
    scope: ChainMap

@dataclass
class LetVariableSegment(Segment):
    name: str
    value: Expr
    scope: list[Segment]

@dataclass
class PrintSegment(Segment):
    value: Expr

@dataclass
class IfSegment(Segment):
    conditions: list[tuple[Expr, list[Segment]]]

@dataclass
class ImportSegment(Segment):
    ast: list[Segment]
    namespace: str
    names: str
    scope: list[Segment]

@dataclass
class Expr:
    value: int = None
    op: str = None
    a: Expr = None
    b: Expr = None
    variable: str = None

    def __repr__(self):
        if self.value is not None:
            return repr(self.value)
        if self.variable:
            return self.variable
        return f'({self.a} {self.op} {self.b})'
    
    def eval(self, scope, state):
        if self.value is not None:
            return self.value
        elif self.variable is not None:
            return scope[self.variable](state)
        a = self.a.eval(scope, state)
        b = self.b.eval(scope, state)

        if self.op == '+':
            return a + b
        elif self.op == '-':
            return a - b
        elif self.op == '*':
            return a * b
        elif self.op == '/':
            return a // b
        elif self.op == 'mod':
            return a % b
        elif self.op == '=':
            return int(a == b)
        elif self.op == '!=':
            return int(a != b)
        elif self.op == '>':
            return int(a > b)
        elif self.op == '<':
            return int(a < b)
        elif self.op == '>=':
            return int(a >= b)
        elif self.op == '<=':
            return int(a <= b)
        elif self.op == '&&':
            return int(a and b)
        elif self.op == '||':
            return int(a or b)


def parse_ast(input, basepath):
    tokens = tokenize(input)
    def next(n):
        r = tokens[0:n]
        del tokens[0:n]
        return r

    def syntax_error(token, message):
        line_number = 1 + input.count('\n', 0, token.i)
        last_newline = input.rfind('\n', 0, token.i)
        column_number = token.i if last_newline == -1 else token.i - last_newline - 1

        raise SyntaxError(f'SyntaxError at {token.text} (line {line_number}, column {column_number}):\n{message}')

    def parse_atom():
        a = next(1)
        match a:
            case (Token(type='lparen'),):
                val = parse_expression()
                (rparen,) = next(1)
                if rparen.type != 'rparen':
                    syntax_error(tokens[0], 'Expected end paren')
                return val
            case (Token(type='number', text=text),):
                if text.startswith('0x'):
                    return Expr(value=int(text, 16))
                return Expr(value=int(text))
            case (Token(type='variable', text=text),):
                while tokens and tokens[0].type == 'dot':
                    dot, field = next(2)
                    if field.type != 'identifier':
                        syntax_error(name, f'Expected identifier after `.`')
                    text += f'.{field.text}'
                return Expr(variable=text)
        syntax_error(a[0], 'Expected expression atom')

    def operator(ops, child):
        def parser():
            val = child()
            while tokens and tokens[0].type in ops:
                op_tok = tokens.pop(0)
                val = Expr(
                    op=op_tok.text,
                    a=val,
                    b=child()
                )
            return val
        return parser

    parse_times_expression = operator(
        ops=['times_operator'],
        child=parse_atom
    )
    parse_add_expression = operator(
        ops=['add_operator'],
        child=parse_times_expression
    )
    parse_relational_expression = operator(
        ops=['inequality'],
        child=parse_add_expression
    )
    parse_equality_expression = operator(
        ops=['equals', 'not_equals'],
        child=parse_relational_expression
    )
    parse_logical_and_expression = operator(
        ops=['logical_and'],
        child=parse_equality_expression
    )
    parse_logical_or_expression = operator(
        ops=['logical_or'],
        child=parse_logical_and_expression
    )
    parse_expression = parse_logical_or_expression

    def parse_let_arg():
        match next(1):
            case (Token(type='depth', match=m),):
                return 'depth', Expr(value = int(m[1]))
            case (Token(type='lane', match=m),):
                return 'lane', Expr(value = int(m[1]))
            case (Token(type='depth_particle'),):
                if tokens[0].type != 'lparen':
                    syntax_error(tokens[0], 'Expected a depth expression d(...)')
                return 'depth', parse_expression()
            case (Token(type='lane_particle'),):
                if tokens[0].type != 'lparen':
                    syntax_error(tokens[0], 'Expected a lane expression l(...)')
                return 'lane', parse_expression()
            case _ as t:
                tokens.insert(0, t[0])
                return 'argument',  parse_expression()

    def parse_let_args():
        lane = None
        depth = None
        arguments = []
        while tokens and tokens[0].type != 'rparen':
            ld, expr = parse_let_arg()
            if ld == 'lane':
                lane = expr
            elif ld == 'depth':
                depth = expr
            elif ld == 'argument':
                arguments.append(expr)
            if tokens and tokens[0].type == 'comma':
                next(1)
        (rparen,) = next(1)
        if rparen.type != 'rparen':
            syntax_error(tokens[0], 'Expected end paren')

        return lane, depth, arguments

    def parse_let(recursive):
        name = next(1)
        match name:
            case (Token(type='identifier', text=text),):
                lane = None
                depth = None
                arguments = []
                if tokens[0].type == 'lparen':
                    next(1)
                    lane, depth, arguments = parse_let_args()

                argument_names = []
                for arg in arguments:
                    if arg.variable is None:
                        syntax_error(name[0], 'Let definition has invalid parameter definition. Expected a depth "d-1", lane "l3", or argument "$a".')
                    argument_names.append(arg.variable)

                (equals,) = next(1)
                if equals.type != 'equals':
                    syntax_error(equals, "Expected equals after let, got '{name.text}' '{equals.text}'")

                segments = parse_segments()
                if not tokens:
                    raise SyntaxError(f"Expected `in` to end `let {text}`.")
                (in_tok,) = next(1)
                if in_tok.type != 'in':
                    syntax_error(in_tok, f'Expected `in` after let (in `let {text}`)')
                return LetMacroSegment(
                    name=text,
                    lane=lane,
                    depth=depth,
                    arguments=argument_names,
                    body=segments,
                    scope=parse_segments(),
                    recursive=recursive
                )
            case (Token(type='variable', text=text),):
                (equals,) = next(1)
                if equals.type != 'equals':
                    syntax_error(equals, "Expected equals after let name, got '{name.text}' '{equals.text}'")
 
                expr = parse_expression()
                (in_tok,) = next(1)
                if in_tok.type != 'in':
                    syntax_error(in_tok, f'Expected `in` after let')
                return LetVariableSegment(name=text, value=expr, scope=parse_segments())
            case _:
                raise SyntaxError(f'Expected macro/variable name after let')

    def parse_macro_call(name):
        while tokens and tokens[0].type == 'dot':
            dot, field = next(2)
            if field.type != 'identifier':
                syntax_error(name, f'Expected identifier after `.`, got {field}')
            name += f'.{field.text}'
        if tokens and tokens[0].type == 'minimum_follow':
            (arg,) = next(1)
            return MacroCallSegment(name, lane=None, depth=None, arguments=[Expr(value=int(arg.match[1]))])
        elif tokens and tokens[0].type == 'lparen':
            next(1)
            lane, depth, arguments = parse_let_args()
            return MacroCallSegment(name, lane, depth, arguments)
        return MacroCallSegment(name, lane=None, depth=None, arguments=[])

    def parse_set():
        match tokens[0].type:
            case 'depth' | 'depth_particle':
                _, depth = parse_let_arg()
                return SetSegment(depth=depth)
            case _:
                expr = parse_expression()
                (mod,) = next(1)
                if mod.type != 'mod_clause':
                    syntax_error(mod, f'Expected mod clause')
                return SetSegment(set=expr,mod=int(mod.match[1]))

    def parse_condition():
        condition = parse_expression()
        (then_tok,) = next(1)
        if then_tok.type != 'then':
            syntax_error(then_tok, f'Expected `then` after if condition.')
        then = parse_segments()
        return condition, then

    def parse_if():
        conditions = [
            # parse first if ... then ... clause
            parse_condition()
        ]
        while tokens and tokens[0].type != 'end':
            match next(1):
                case (Token(type='elif'),):
                    conditions.append(parse_condition())
                case (Token(type='else'),):
                    conditions.append((Expr(value=1), parse_segments()))
        (end,) = next(1)
        if end.type != 'end':
            syntax_error(end, f'Expected `end` after if block.')
        return IfSegment(conditions)

    def parse_import_name():
        (name,) = next(1)
        if name.text != '*' and name.type != 'identifier':
            syntax_error(name, f'Expected a name or `*` for named import')

        alias = name
        if tokens and tokens[0].text == 'as':
            _, alias = next(2)
            if alias.type != 'identifier':
                syntax_error(alias, f'Expected an identifier as a local alias')
        
        if name.text == '*' and alias.text == '*':
            syntax_error(name, f'import {{*}} requires `as` namespace name.')

        return (name.text, alias.text)

    def parse_import():
        def unescape(text):
            return re.sub(r'\\(.)', r'\1', text[1:-1])

        file = None
        names = {}
        namespace = None
        match next(1):
            case (Token(type='string_literal', text=text),):
                # side effect import
                file = unescape(text)
            case (Token(type='times_operator', text=text),) if text == '*':
                (as_tok, namespace_name, from_tok, file_tok) = next(4)
                if as_tok.text != 'as':
                    syntax_error(as_tok, f'Expected `as` after import *')
                if namespace_name.type != 'identifier':
                    syntax_error(namespace_name, f'Expected identifier after `import * as`')
                if from_tok.text != 'from':
                    syntax_error(from_tok, f'Expected `from` after `import * as {namespace_name.text}`')
                if file_tok.type != 'string_literal':
                    syntax_error(file_tok, f'Expected string literal for import.')
                file = unescape(file_tok.text)
                namespace = namespace_name.text
            case (Token(type='lbracket'),):
                while tokens and tokens[0].type != 'rbracket':
                    named_import, alias = parse_import_name()
                    if named_import == '*':
                        namespace = alias
                    else:
                        names[named_import] = alias
                    if tokens and tokens[0].type == 'comma':
                        next(1)
                (rbracket, from_tok, file_tok) = next(3)
                if rbracket.text != '}':
                    syntax_error(rbracket, 'Missing right `}` in import.')
                if from_tok.text != 'from':
                    syntax_error(from_tok, f'Expected `from` after `import {{...}}`')
                if file_tok.type != 'string_literal':
                    syntax_error(file_tok, f'Expected string literal for import.')
                file = unescape(file_tok.text)
            case e:
                syntax_error(e, f'Unexpected import syntax')
        (in_tok,) = next(1)
        if in_tok.text != 'in':
            syntax_error(in_tok, f"Imports need `in` afterward")
        file = (basepath / file).resolve()
        with open(file) as f:
            file_contents = f.read()
        ast = parse_ast(file_contents, file.parent)
        return ImportSegment(
            ast=ast,
            namespace=namespace,
            names=names,
            scope=parse_segments()
        )

    def parse_segment():
        match next(1):
            case (Token(type='let', text=text),):
                return parse_let(text == 'letrec')
            case (Token(type='wait'),):
                expr = parse_expression()
                return WaitSegment(wait=expr)
            case (Token(type='identifier', text=text),):
                return parse_macro_call(text)
            case (Token(type='minimum_follow', match=m),):
                return MinimumSegment(minimum=int(m[1]))
            case (Token(type='advance_debris'),):
                expr = parse_expression()
                return AdvanceDebrisSegment(advance_debris=expr)
            case (Token(type='swim'),):
                expr = parse_expression()
                return SwimSegment(swim=expr)
            case (Token(type='set'),):
                return parse_set()
            case (Token(type='mode', match=m),):
                return ModeSegment(mode=m[1])
            case (Token(type='print'),):
                expr = parse_expression()
                return PrintSegment(value=expr)
            case (Token(type='if'),):
                return parse_if()
            case (Token(type='import'),):
                return parse_import()
            case ():
                return ()
            case _ as t:
                tokens.insert(0, t[0])
                expr = parse_expression()
                mod = None
                if tokens and tokens[0].type == 'mod_clause':
                    mod_tok = next(1)[0]
                    mod = int(mod_tok.match[1])
                return DelaySegment(delay=expr,mod=mod)

    def parse_segments():
        segments = []
        s = parse_segment()
        match s:
            case Segment():
                segments.append(s)
            case _:
                segments.extend(s)
        while tokens:
            match tokens[0:1]:
                case (Token(type='comma'),):
                    # remove optional commas
                    tokens.pop(0)
                case (Token(type=a),) if a in ('in', 'else', 'elif', 'end'):
                    return segments
            if tokens:
                s = parse_segment()
                match s:
                    case Segment():
                        segments.append(s)
                    case _:
                        segments.extend(s)
        return segments

    result = parse_segments()

    if tokens:
        syntax_error(tokens[0], "Unexpected extra token after full parse")

    return result

@dataclass
class Parse:
    delays: list[int]
    start_mode: str
    advance_debris: int

def parse_p120_recipe(input, macros, basepath=pathlib.Path('.')):

    State = namedtuple('State', ['mode', 'start_mode', 'advance_debris', 'set_start_mode', 'after_minimum_follow', 'i', 'delays', 'next_delay', 'set_mod', 'glider_interval', 'next_glider', 'target', 'top_level_defs'])
    SwimResult = namedtuple('SwimResult', ['first_possible_time', 'target', 'next_glider', 'full_state'])

    state = State(
        mode='oggca',
        start_mode='oggca',
        advance_debris=0,
        set_start_mode=False,
        after_minimum_follow=False,
        i=0,
        delays=(),
        next_delay=0,
        set_mod=240,
        glider_interval=120,
        next_glider=0,
        target=None,
        top_level_defs=()
    )
    global_scope_bag = {
        '$currentTime': lambda state: state.i + state.next_delay,
        '$_state_after_minimum_follow': lambda state: int(state.after_minimum_follow),
        '$_state_next_glider': lambda state: state.next_glider,
        '$_state_i': lambda state: state.i,
        '$_state_next_delay': lambda state: state.next_delay,
        '$_state_set_mod': lambda state: state.set_mod,
        '$_state_glider_interval': lambda state: state.glider_interval,
        '$_state_next_glider': lambda state: state.next_glider,
    }
    global_scope = ChainMap(
        global_scope_bag,
        {name: EvaluatedMacro(
            name=name,
            lane=None,
            depth=None,
            body=parse_ast(value, pathlib.Path('.')),
            scope=ChainMap(),
            arguments=[]
            ) for name, value in macros.items()
        }
    )

    ast = parse_ast(input, basepath)

    def evaluate(segment, state, scope, is_top_level):
        match segment:
            case ModeSegment(mode=m):
                state = state._replace(mode=m)
            case SetSegment(set, mod, depth):
                if set:
                    state = state._replace(
                        set_mod=mod,
                        i=set.eval(scope, state) + state.next_delay
                    )
                else:
                    state = state._replace(
                        next_glider=depth.eval(scope, state) * -4
                    )
            case MinimumSegment(minimum=minimum):
                state = state._replace(
                    after_minimum_follow=True,
                    next_delay=state.next_delay + minimum
                )
            case DelaySegment(delay, mod):
                if state.target is not None:
                    d = delay.eval(scope, state)
                    target = state.target + d
                    state = state._replace(
                        target=None
                    )
                    first_possible_time = state.i + state.next_delay

                    while target < first_possible_time:
                        swim_results = []
                        for macro_name, _ in scope.items():
                            if not macro_name.startswith('swim_'):
                                continue
                            new_state = evaluate(MacroCallSegment(macro_name, None, None, []), state, scope, is_top_level=False)
                            swim_results.append(SwimResult(
                                first_possible_time=new_state.i + new_state.next_delay,
                                target=target+(new_state.next_glider - state.next_glider),
                                next_glider=new_state.next_glider,
                                full_state=new_state
                            ))
                        if not swim_results:
                            raise ValueError(f"Requested macro with depth but there are no swim_ recipes defined to get to that depth.")
                        
                        solutions = list(filter(lambda r: r.target > r.first_possible_time, swim_results))
                        if solutions:
                            solutions.sort(key=lambda r: r.first_possible_time)
                            best = solutions[0]
                        else:
                            # otherwise take the one that brings us closest.
                            swim_results.sort(key=lambda r: r.first_possible_time - r.target)
                            best = swim_results[0]

                        first_possible_time = best.first_possible_time
                        target = best.target
                        state = best.full_state

                    wait = ((target - first_possible_time) // 8) * 8
                    state = state._replace(
                        next_delay=state.next_delay + wait,
                    )

                if state.mode == 'oggca' and state.after_minimum_follow and mod is None:
                    mod = 8
                elif state.mode == 'sc' and state.after_minimum_follow and mod is None:
                    mod = 2

                state = state._replace(after_minimum_follow=False)

                if mod is not None:
                    if mod > state.set_mod:
                        raise ValueError(f'Trying to send a glider mod {mod}, but there was no "set ... (mod {mod})"')
                    parity = (state.i + state.next_delay) % mod
                    state = state._replace(
                        next_delay=state.next_delay + (delay.eval(scope, state) - parity) % mod
                    )
                else:
                    state = state._replace(
                        next_delay=state.next_delay + delay.eval(scope, state)
                    )
                if not state.set_start_mode:
                    state = state._replace(
                        start_mode=state.mode,
                        set_start_mode=True
                    )

                state = state._replace(
                    delays=state.delays + (state.next_delay,),
                    i=state.i + state.next_delay,
                    next_delay=0
                )
            case WaitSegment(wait):
                wait_time = wait.eval(scope, state)
                if wait_time < 0:
                    raise ValueError(f"wait time {wait_time} is less than 0, (from {repr(wait)})")
                state = state._replace(
                    next_delay=state.next_delay + wait.eval(scope, state)
                )
            case AdvanceDebrisSegment(advance_debris=ad):
                state = state._replace(
                    advance_debris=ad.eval(scope, state)
                )
            case SwimSegment(swim):
                n = swim.eval(scope, state)
                state = state._replace(
                    i=state.i + (state.glider_interval * n) % 8,
                    next_glider=state.next_glider + state.glider_interval * n
                )
            case PrintSegment(value):
                print('DEBUG PRINT:', value.eval(scope, state), file=sys.stderr)
            case IfSegment(conditions):
                for condition, then in conditions:
                    if condition.eval(scope, state) != 0:
                        for s in then:
                            state = evaluate(s, state, scope, is_top_level=False)
                        break
            case LetMacroSegment(name, lane, depth, arguments, body, scope=visible_scope, recursive=recursive):
                qualified_name = name
                if lane:
                    lane = lane.eval(scope, state)
                    qualified_name = f'{name}({lane})'
                if depth:
                    depth = depth.eval(scope, state)
                evaluated = EvaluatedMacro(
                        name=name,
                        lane=lane,
                        depth=depth,
                        arguments=arguments,
                        body=body,
                        scope=scope
                    )
                new_scope = scope.new_child({
                    qualified_name: evaluated
                })
                if is_top_level:
                    state = state._replace(
                        top_level_defs=state.top_level_defs + ((name, evaluated),)
                    )
                if recursive:
                    evaluated.scope = new_scope
                for s in visible_scope:
                    state = evaluate(s, state, new_scope, is_top_level=is_top_level)
            case LetVariableSegment(name, value, scope=visible_scope):
                v = value.eval(scope, state)
                new_scope = scope.new_child({
                    name: lambda _: v
                })
                for s in visible_scope:
                    state = evaluate(s, state, new_scope, is_top_level=is_top_level)
                if is_top_level:
                    state = state._replace(
                        top_level_defs=state.top_level_defs + ((name, lambda _: v),)
                    )
            case ImportSegment(ast, namespace, names, scope=visible_scope):
                current_top_level_defs = state.top_level_defs
                state = state._replace(
                    top_level_defs=()
                )
                for s in ast:
                    state = evaluate(s, state, global_scope, is_top_level=True)
                new_scope_lookup = {}
                new_top_level_defs = []
                if namespace:
                    for imported_name, imported_value in state.top_level_defs:
                        if imported_name.startswith('$'):
                            qn = f'${namespace}.{imported_name[1:]}'
                        else:
                            qn = f'{namespace}.{imported_name}'
                        new_scope_lookup[qn] = imported_value
                        new_top_level_defs.append((qn, imported_value))
                elif names:
                    for imported_name, imported_value in state.top_level_defs:
                        if imported_name in names:
                            new_scope_lookup[names[imported_name]] = imported_value
                            new_top_level_defs.append((names[imported_name], imported_value))
                new_scope = scope.new_child(new_scope_lookup)
                state = state._replace(
                    top_level_defs=current_top_level_defs + tuple(new_top_level_defs)
                )
                for s in visible_scope:
                    state = evaluate(s, state, new_scope, is_top_level=is_top_level)
            case MacroCallSegment(name, lane, depth, arguments):
                qualified_name = name
                if lane:
                    lane = lane.eval(scope, state)
                    qualified_name = f'{name}({lane})'
                if depth:
                    depth = depth.eval(scope, state)
                name = f'{name}({lane})'
                if qualified_name not in scope:
                    raise ValueError(f'Unknown macro {qualified_name}')
                macro = scope[qualified_name]

                depth_adjust = None
                if depth is not None:
                    # requesting an output at a specific depth,
                    # so we automatically swim or delay to match it.
                    if macro.depth is None:
                        macro.depth = 0
                    depth_adjust = depth + scope.get('$_depth', 0) - macro.depth
                    state = state._replace(
                        target=state.next_glider + depth_adjust * 4
                    )

                if len(macro.arguments) != len(arguments):
                    raise Exception(f'Calling macro "{qualified_name}" requires {len(macro.arguments)} arguments ({", ".join(macro.arguments)}), but received {len(arguments)} arguments.')

                new_scope_dict = {
                    '$_depth': depth_adjust
                }
                for var, value in zip(macro.arguments, arguments):
                    evaluated = value.eval(scope, state)
                    new_scope_dict[var] = lambda state, evaluated=evaluated: evaluated
                new_scope = macro.scope.new_child(new_scope_dict)
                for s in macro.body:
                    state = evaluate(s, state, new_scope, is_top_level=False)

        return state
    for s in ast:
        state = evaluate(s, state, global_scope, is_top_level=True)

    return Parse(delays=state.delays, start_mode=state.start_mode, advance_debris=state.advance_debris)

if __name__ == '__main__':
    path = pathlib.Path(sys.argv[1])
    print(parse_p120_recipe(path, {}, path.parent))