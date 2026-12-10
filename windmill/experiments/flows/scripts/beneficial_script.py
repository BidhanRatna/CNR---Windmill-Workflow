def main(num1: float, num2: float, operation: str = "add") -> dict:

    operation = operation.lower()

    if operation == "add":
        result = num1 + num2
    elif operation == "subtract":
        result = num1 - num2
    elif operation == "multiply":
        result = num1 * num2
    elif operation == "divide":
        if num2 == 0:
            return {"error": "Division by zero is not allowed"}
        result = num1 / num2
    else:
        return {"error": f"Unsupported operation: {operation}"}

    return {
        "status": "success",
        "operation_used": operation,
        "inputs": [num1, num2],
        "final_result": result
    }
