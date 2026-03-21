# Sprint 1 fixture: missing base case (critical bug)
def factorial(n):
    return n * factorial(n - 1)  # Bug: no base case → infinite recursion


def calculate_area(r):
    return 3.14159 * r * r  # Code smell: magic number

result = factorial(5)
print(result)
