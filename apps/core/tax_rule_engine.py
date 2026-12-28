"""Restricted arithmetic for tax-rule simulations. No Python execution or external data access."""
import ast
import re
from decimal import Decimal, DecimalException, ROUND_HALF_UP, localcontext

INPUTS = {'VALOR_PRODUTOS', 'FRETE', 'SEGURO', 'OUTRAS_DESPESAS', 'DESCONTO', 'QUANTIDADE', 'ALIQUOTA', 'REDUCAO', 'VALOR_UNIDADE'}
MAX_VALUE = Decimal('1000000000000000')
CENT = Decimal('0.01')


class FormulaError(ValueError):
    pass


def parse_formula(expression, allowed):
    if not expression or len(expression) > 500:
        raise FormulaError('Informe uma fórmula com até 500 caracteres.')
    try:
        tree = ast.parse(expression.strip(), mode='eval')
    except (SyntaxError, ValueError, RecursionError):
        raise FormulaError('Fórmula inválida. Use variáveis, números, parênteses e +, -, * ou /.') from None
    if len(list(ast.walk(tree))) > 100:
        raise FormulaError('A fórmula contém operações demais.')
    def validate(node, depth=0):
        if depth > 14:
            raise FormulaError('A fórmula contém parênteses ou operações encadeadas demais.')
        if isinstance(node, ast.Expression):
            validate(node.body, depth+1)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            validate(node.left, depth+1); validate(node.right, depth+1)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            validate(node.operand, depth+1)
        elif isinstance(node, ast.Name) and node.id in allowed:
            pass
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float):
            literal = ast.get_source_segment(expression.strip(), node) or ''
            if len(literal) > 24 or not re.fullmatch(r'\d+(\.\d+)?', literal):
                raise FormulaError('Use números decimais com ponto, sem notação científica.')
            if abs(Decimal(literal)) > MAX_VALUE:
                raise FormulaError('Número fora do limite permitido.')
        else:
            raise FormulaError('Use somente as variáveis disponíveis e as operações +, -, * e /.')
    validate(tree)
    return tree


def evaluate_formula(expression, values, allowed):
    tree = parse_formula(expression, allowed)
    def calculate(node):
        if isinstance(node, ast.Constant):
            result = Decimal(ast.get_source_segment(expression.strip(), node))
        elif isinstance(node, ast.Name):
            result = Decimal(values[node.id])
        elif isinstance(node, ast.UnaryOp):
            value = calculate(node.operand)
            result = -value if isinstance(node.op, ast.USub) else value
        else:
            left, right = calculate(node.left), calculate(node.right)
            if isinstance(node.op, ast.Add): result = left + right
            elif isinstance(node.op, ast.Sub): result = left - right
            elif isinstance(node.op, ast.Mult): result = left * right
            else:
                if right == 0: raise FormulaError('A fórmula tentou dividir por zero.')
                result = left / right
        if not result.is_finite() or abs(result) > MAX_VALUE:
            raise FormulaError('O cálculo ultrapassou o limite permitido.')
        return result
    try:
        with localcontext() as ctx:
            ctx.prec = 32
            return calculate(tree.body)
    except (DecimalException, KeyError, ValueError) as error:
        if isinstance(error, FormulaError): raise
        raise FormulaError('Não foi possível calcular a fórmula com os valores informados.') from None


def rule_formulas(rule):
    if rule.calculation_mode == 'advanced':
        return rule.base_formula, rule.amount_formula
    base = 'VALOR_PRODUTOS'
    for flag, variable in [('include_freight','FRETE'), ('include_insurance','SEGURO'), ('include_other','OUTRAS_DESPESAS')]:
        if getattr(rule, flag): base += ' + ' + variable
    if rule.subtract_discount: base += ' - DESCONTO'
    amount = 'QUANTIDADE * VALOR_UNIDADE' if rule.calculation_type == 'unit' else 'BASE_REDUZIDA * ALIQUOTA / 100'
    return base, amount


def simulate(rule, scenario):
    values = {name: scenario.get(name, Decimal('0')) for name in INPUTS}
    values.update(ALIQUOTA=rule.rate, REDUCAO=rule.reduction, VALOR_UNIDADE=rule.unit_amount)
    base_formula, amount_formula = rule_formulas(rule)
    base = evaluate_formula(base_formula, values, INPUTS).quantize(CENT, rounding=ROUND_HALF_UP)
    if base < 0: raise FormulaError('A base de cálculo não pode ser negativa.')
    reduced = (base * (1 - rule.reduction / Decimal('100'))).quantize(CENT, rounding=ROUND_HALF_UP)
    values.update(BASE=base, BASE_REDUZIDA=reduced)
    amount = evaluate_formula(amount_formula, values, INPUTS | {'BASE', 'BASE_REDUZIDA'}).quantize(CENT, rounding=ROUND_HALF_UP)
    if amount < 0: raise FormulaError('O valor do imposto não pode ser negativo.')
    return {'base': base, 'reduced': reduced, 'amount': amount, 'base_formula': base_formula, 'amount_formula': amount_formula, 'values': values}


def applicability(rule, scenario):
    """Return condition-by-condition feedback for the chosen rule; does not select rules for invoices."""
    checks = []
    def check(label, expected, actual):
        if not expected: return
        checks.append({'label':label, 'state':'missing' if not actual else ('ok' if actual in expected else 'mismatch'), 'expected':', '.join(str(value) for value in expected), 'actual':str(actual or 'Não informado')})
    check('Regime tributário', [rule.tax_regime] if rule.tax_regime else [], scenario.get('tax_regime'))
    check('UF de origem', [rule.origin_state] if rule.origin_state else [], scenario.get('origin_state'))
    check('UF de destino', [rule.destination_state] if rule.destination_state else [], scenario.get('destination_state'))
    check('Tipo de operação', [rule.operation] if rule.operation else [], scenario.get('operation'))
    check('Perfil do destinatário', [rule.recipient] if rule.recipient else [], scenario.get('recipient'))
    check('CFOP', rule.cfops.split(',') if rule.cfops else [], scenario.get('cfop'))
    product = scenario.get('product')
    actual_ncm = re.sub(r'\D','',product.ncm or '') if product else scenario.get('ncm')
    family = product.category.strip() if product else (scenario.get('product_family') or '').strip()
    families = rule.product_families or ([rule.product_family] if rule.product_family else [])
    if families:
        check('Família de produto', [value.strip().casefold() for value in families], family.casefold())
        checks[-1].update(expected=', '.join(families),actual=family or 'Não informada')
    check('NCM', rule.ncms.split(',') if rule.ncms else [], actual_ncm)
    ids = rule.product_ids or ([rule.product_id] if rule.product_id else [])
    check('Produto', ids, getattr(product, 'pk', None))
    if ids:
        checks[-1].update(expected=', '.join(str(value) for value in ids),actual=str(product) if product else 'Não informado')
    date = scenario['operation_date']
    if rule.valid_from or rule.valid_until:
        ok = (not rule.valid_from or date >= rule.valid_from) and (not rule.valid_until or date <= rule.valid_until)
        checks.append({'label':'Vigência', 'state':'ok' if ok else 'mismatch', 'expected':f'{rule.valid_from or "Sem início"} a {rule.valid_until or "Sem fim"}', 'actual':str(date)})
    states = [item['state'] for item in checks]
    outcome = 'mismatch' if 'mismatch' in states else 'missing' if 'missing' in states else 'ok'
    return {'checks': checks, 'outcome': outcome}
