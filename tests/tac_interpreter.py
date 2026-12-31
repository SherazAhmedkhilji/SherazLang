"""Test-only TAC runner, used to compare behaviour before and after."""
import operator

OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul,
       "/": operator.truediv, "%": operator.mod, "**": operator.pow,
       "==": operator.eq, "!=": operator.ne, "<": operator.lt,
       ">": operator.gt, "<=": operator.le, ">=": operator.ge}


def show(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def run(program, inputs=()):
    """Return everything printed, plus the error name if one occurred."""
    output, inputs, global_values = [], list(inputs), {}
    functions = {f.name: f for f in program.functions}
    steps = 0

    def execute(code, local_values):
        nonlocal steps
        labels = {i.target: n for n, i in enumerate(code)
                  if i.op == "label"}

        def store(operand):
            return (global_values if getattr(operand, "is_global", False)
                    else local_values)

        def read(operand):
            if hasattr(operand, "value"):
                return operand.value
            return store(operand)[operand]

        position = 0
        while position < len(code):
            steps += 1
            assert steps < 100_000, "program does not stop"
            item = code[position]
            position += 1
            values = [read(a) for a in item.args]
            value = None
            if item.op in OPS:
                if (item.op == "**" and item.result.type == "int"
                        and values[1] < 0):
                    raise ValueError("negative power")
                value = OPS[item.op](*values)
            elif item.op == "copy":
                value = values[0]
            elif item.op == "neg":
                value = -values[0]
            elif item.op == "not":
                value = not values[0]
            elif item.op == "convert":
                kind = item.result.type
                value = (show(values[0]) if kind == "string" else
                         {"int": int, "float": float,
                          "bool": bool}[kind](values[0]))
            elif item.op == "input":
                value = inputs.pop(0)
            elif item.op == "print":
                output.append(" ".join(map(show, values)))
            elif item.op == "call":
                function = functions[item.target]
                value = execute(function.code,
                                dict(zip(function.params, values)))
            elif item.op == "return":
                return values[0] if values else None
            elif (item.op == "jump"
                  or (item.op == "jump_if_true" and values[0])
                  or (item.op == "jump_if_false" and not values[0])):
                position = labels[item.target]
            if item.result is not None:
                store(item.result)[item.result] = value
        return None

    try:
        execute(program.main, {})
    except (ArithmeticError, ValueError) as error:
        output.append(f"error: {type(error).__name__}")
    return output
